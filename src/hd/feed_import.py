"""Offline, provider-neutral importer. No network requests or uploads.

Inputs must be lawfully obtained files. Source labels describe the supplier
asserted by the operator; they do not establish authorization or accuracy.
"""
import argparse
import csv
from datetime import datetime, timezone, timedelta
from decimal import Decimal, InvalidOperation
import json
import re
from pathlib import Path

from hd.deal_classification import classify
from hd.deal_export import write_export

MAX_ROWS = 50000
MAX_BYTES = 20 * 1024 * 1024


def required(row, key):
    value = row.get(key)
    if not isinstance(value, str) or not value.strip() or len(value) > 500:
        raise ValueError(f"Missing or invalid {key}")
    return value.strip()


def money(value):
    if value is None or value == "":
        return None
    try:
        amount = Decimal(str(value))
        if not amount.is_finite() or amount <= 0 or amount > 9999999:
            raise ValueError("Invalid price")
        pennies = amount * 100
        if pennies != pennies.to_integral_value():
            raise ValueError("Price must have exact cent precision")
        return int(pennies)
    except InvalidOperation as exc:
        raise ValueError("Invalid price") from exc


def timestamp(value):
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        raise ValueError("Observation must include timezone")
    return dt.astimezone(timezone.utc)


def stock(value):
    if value in (None, ""):
        return None
    if value is True or value == "true":
        return True
    if value is False or value == "false":
        return False
    raise ValueError("in_stock must be true, false or blank")


def normalize(row, provider, now):
    observed = timestamp(required(row, "observed_at"))
    if observed > now:
        raise ValueError("Future observation")
    if row.get("currency") != "USD":
        raise ValueError("Only USD is supported")
    price = money(row.get("price"))
    original = money(row.get("original_price"))
    stale = now - observed > timedelta(hours=48)
    clearance = stock(row.get("clearance")) is True
    result = {
        "retailer": required(row, "retailer").lower(),
        "store_id": required(row, "store_id"),
        "item_id": required(row, "item_id"),
        "title": required(row, "title"),
        "observed_at": observed.isoformat(),
        "currency": "USD", "price_cents": price,
        "original_price_cents": original,
        "discount_percent": ((original-price)*100//original
                             if original and price and original >= price else None),
        "stale": stale,
        "price_evidence": "observed" if price is not None else "unknown",
        "clearance_observed": clearance,
        "penny_observed": price == 1 and not stale,
        "in_stock": stock(row.get("in_stock")),
        "source_provider": provider,
        "coverage_status": "unknown",
    }
    for field in ("brand", "upc", "model_number", "store_name", "catalog_region", "aisle", "bay", "promotion_type"):
        value = row.get(field)
        result[field] = value.strip() if isinstance(value, str) and value.strip() else None
    if result["promotion_type"]:
        result["promotion_type"] = result["promotion_type"].lower().replace("-", "_").replace(" ", "_")
    image = row.get("image_data")
    if isinstance(image, str) and len(image) <= 350000 and re.fullmatch(r"data:image/(?:jpeg|png|webp);base64,[A-Za-z0-9+/]+={0,2}", image):
        result["image_data"] = image
    result["classification"] = classify(result)
    return result


def read_rows(path):
    path = Path(path)
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("Input exceeds 20 MB")
    with path.open(encoding="utf-8-sig", newline="") as handle:
        if path.suffix.lower() == ".csv":
            rows = list(csv.DictReader(handle))
        elif path.suffix.lower() == ".json":
            rows = json.load(handle)
        else:
            raise ValueError("Expected CSV or JSON")
    if not isinstance(rows, list) or len(rows) > MAX_ROWS:
        raise ValueError("Expected at most 50000 observations")
    return rows


def build_feed(rows, provider, *, now=None):
    now = now or datetime.now(timezone.utc)
    if not isinstance(provider, str) or not provider.strip() or len(provider) > 200:
        raise ValueError("Provider label required")
    groups = {}
    for i, row in enumerate(rows, 1):
        if i > MAX_ROWS or not isinstance(row, dict):
            raise ValueError("Invalid observation list")
        try:
            r = normalize(row, provider.strip(), now)
        except (ValueError, TypeError) as exc:
            raise ValueError(f"Row {i}: {exc}") from exc
        k = (r["retailer"], r["store_id"], r["item_id"])
        entries = groups.setdefault(k, {})
        ts = r["observed_at"]
        if ts in entries and entries[ts] != r:
            raise ValueError(f"Row {i}: conflicting same-time observations")
        entries[ts] = r
    records = []
    for k in sorted(groups):
        ordered = sorted(groups[k].values(), key=lambda r: r["observed_at"])
        latest = dict(ordered[-1])
        prices = [r["price_cents"] for r in ordered if r["price_cents"] is not None]
        previous = ordered[-2]["price_cents"] if len(ordered) > 1 else None
        latest["previous_price_cents"] = previous
        latest["price_change_cents"] = (latest["price_cents"] - previous
                                        if previous is not None and latest["price_cents"] is not None else None)
        latest["history"] = {"low_cents": min(prices) if prices else None,
                             "high_cents": max(prices) if prices else None,
                             "observation_days": len({r["observed_at"][:10] for r in ordered}),
                             "observations": len(ordered)}
        records.append(latest)
    return {"schema_version": 1, "source": "local_observations",
            "generated_at": now.isoformat(), "complete_catalog": False,
            "record_count": len(records), "records": records}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--provider", required=True)
    parser.add_argument("--output", type=Path, default=Path("private-exports/feed.json"))
    args = parser.parse_args()
    if args.input.resolve() == args.output.resolve():
        parser.error("Input and output must differ")
    try:
        payload = build_feed(read_rows(args.input), args.provider)
        write_export(payload, args.output)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(f"Exported {payload['record_count']} store/product observations locally.")


if __name__ == "__main__":
    main()
