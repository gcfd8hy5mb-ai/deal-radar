"""Read-only local export for the Deal Radar client; never uploads data."""
from datetime import datetime, timezone, timedelta
from decimal import Decimal
import json
import os
from pathlib import Path
import tempfile

from sqlalchemy import select, func, and_
from hd.db.models import Product, StoreSnapshot, Store, ItemPriceStat, WalkCoverage
from hd.deal_classification import classify


def utc(value):
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def cents(value):
    if value is None or not value.is_finite() or value < 0:
        return None
    return int(value * 100)


def normalize(product, snap, store, history, coverage, now, freshness_hours):
    regular = cents(snap.price_value)
    clearance = cents(snap.clearance_value)
    # Zero is not evidence of a valid retail price.
    effective = clearance if clearance is not None and clearance > 0 else regular
    effective = effective if effective is not None and effective > 0 else None
    original = cents(snap.price_original)
    discount = (100 * (original - effective) // original
                if original and effective is not None and original >= effective else None)
    observed = utc(snap.ts)
    stale = observed < now - timedelta(hours=freshness_hours) or observed > now
    record = {
        "retailer": "home_depot", "store_id": snap.store_id,
        "store_name": store.name if store else None,
        "item_id": product.item_id, "title": product.title, "brand": product.brand,
        "upc": product.upc, "model_number": product.model_number,
        "product_url": product.canonical_url, "image_url": product.image_url,
        "catalog_region": coverage.label if coverage else None,
        "coverage_status": coverage.status if coverage else "unknown",
        "observed_at": observed.isoformat(), "stale": stale,
        "price_cents": effective, "regular_price_cents": regular,
        "clearance_price_cents": clearance, "original_price_cents": original,
        "discount_percent": discount, "currency": "USD",
        "price_evidence": "observed" if effective is not None else "unknown",
        "penny_observed": effective == 1 and not stale,
        "clearance_observed": clearance is not None and clearance > 0,
        "inventory_qty": snap.inventory_qty, "in_stock": snap.in_stock,
        "history": {"low_cents": cents(history.low_price),
                    "high_cents": cents(history.high_price),
                    "observation_days": history.obs_days} if history else None,
    }
    record["classification"] = classify(record)
    return record


async def build_export(session, store_ids, *, freshness_hours=48, now=None):
    """Latest observation per store/item, including stale and unknown prices."""
    now = utc(now or datetime.now(timezone.utc))
    if not store_ids:
        raise ValueError("At least one store must be selected")
    latest = select(
        StoreSnapshot.id.label("snapshot_id"),
        func.row_number().over(
            partition_by=(StoreSnapshot.store_id, StoreSnapshot.item_id),
            order_by=(StoreSnapshot.ts.desc(), StoreSnapshot.id.desc()),
        ).label("rn"),
    ).where(StoreSnapshot.store_id.in_(store_ids)).subquery()
    query = (select(Product, StoreSnapshot, Store, ItemPriceStat)
             .join(StoreSnapshot, Product.item_id == StoreSnapshot.item_id)
             .join(latest, and_(latest.c.snapshot_id == StoreSnapshot.id, latest.c.rn == 1))
             .outerjoin(Store, Store.store_id == StoreSnapshot.store_id)
             .outerjoin(ItemPriceStat, and_(ItemPriceStat.store_id == StoreSnapshot.store_id,
                                          ItemPriceStat.item_id == StoreSnapshot.item_id))
             .order_by(StoreSnapshot.store_id, Product.item_id))
    rows = (await session.execute(query)).all()
    # Match coverage to the actual observation window, not a later scan.
    coverage_rows = (await session.execute(
        select(WalkCoverage).where(WalkCoverage.store_id.in_(store_ids),
                                  WalkCoverage.ended.is_not(None))
        .order_by(WalkCoverage.id.desc())
    )).scalars().all()
    by_region = {}
    for cov in coverage_rows:
        by_region.setdefault((cov.store_id, cov.nav_param), []).append(cov)
    records = []
    for product, snap, store, history in rows:
        coverage = next((c for c in by_region.get((snap.store_id, snap.nav_param), [])
                         if snap.nav_param and utc(c.started) <= utc(snap.ts) <= utc(c.ended)), None)
        records.append(normalize(product, snap, store, history, coverage, now, freshness_hours))
    return {"schema_version": 1, "generated_at": now.isoformat(),
            "source": "local_observations", "complete_catalog": False,
            "record_count": len(records), "records": records}


def write_export(payload, destination):
    """Atomic owner-only JSON file; caller must choose a private destination."""
    destination = Path(destination)
    if destination.suffix.lower() != ".json":
        raise ValueError("Export destination must end in .json")
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix=".deal-export-", dir=destination.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, allow_nan=False)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, destination)
    finally:
        Path(temp).unlink(missing_ok=True)
