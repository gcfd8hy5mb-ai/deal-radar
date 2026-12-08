"""Local-only export of normalized observations; never publishes data."""
from datetime import datetime, timezone
from decimal import Decimal
import json


def observation(product, snapshot, *, category=None, coverage_status="unknown"):
    """Use recorded values only; category is a caller-supplied observed label."""
    def money(value):
        return None if value is None else str(Decimal(str(value)).quantize(Decimal("0.01")))

    ts = snapshot.ts
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    clearance = money(snapshot.clearance_value)
    price = money(snapshot.price_value)
    return {
        "retailer": "Home Depot",
        "store_id": snapshot.store_id,
        "product_id": snapshot.item_id,
        "title": product.title,
        "brand": product.brand,
        "upc": product.upc,
        "category": category,
        "observed_at": ts.astimezone(timezone.utc).isoformat(),
        "price": price,
        "clearance_price": clearance,
        "original_price": money(snapshot.price_original),
        "inventory_quantity": snapshot.inventory_qty,
        "in_stock": snapshot.in_stock,
        "coverage_status": coverage_status,
        "source": "scanner_observation",
        "currency": "USD",
        "observed_penny_price": (clearance if clearance is not None else price) == "0.01",
    }


def export_json(records):
    """Return JSON to the caller; no filesystem or network side effects."""
    return json.dumps({
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "observations": list(records),
    }, allow_nan=False)
