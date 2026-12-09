"""Read Waltrack marketplace price history; never infer local store prices."""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from hd.feed_import import money, timestamp, MAX_BYTES
from hd.deal_export import write_export


def normalize_history(payload, *, now=None):
    now = now or datetime.now(timezone.utc)
    if not isinstance(payload, dict) or payload.get("marketplace") != "com" or payload.get("currency") != "USD":
        raise ValueError("Expected US Walmart marketplace history")
    item = payload.get("item_id")
    if not isinstance(item, str) or not item.isascii() or not item.isdigit() or len(item) > 30:
        raise ValueError("Invalid Walmart item ID")
    rows = payload.get("history")
    if not isinstance(rows, list) or len(rows) > 5000:
        raise ValueError("Invalid history")
    points = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Invalid history point")
        ts = timestamp(row.get("checked_at"))
        if ts > now:
            raise ValueError("Future observation")
        p = money(row.get("price"))
        seller = row.get("seller")
        seller = seller.strip()[:200] if isinstance(seller, str) else None
        point = {"checked_at": ts.isoformat(), "price_cents": p, "seller": seller,
                 "in_stock": row.get("in_stock") if type(row.get("in_stock")) is bool else None}
        if ts in points and points[ts] != point:
            raise ValueError("Conflicting observation at same timestamp")
        points[ts] = point
    history = [points[t] for t in sorted(points)]
    prices = [p["price_cents"] for p in history if p["price_cents"] is not None]
    return {"schema_version": 1, "source": "waltrack_marketplace_history",
            "retailer": "walmart", "item_id": item, "currency": "USD",
            "store_id": None, "local_clearance_verified": False,
            "history_limited": payload.get("history_limited") is True,
            "history": history, "lowest_cents": min(prices) if prices else None,
            "highest_cents": max(prices) if prices else None,
            "latest": history[-1] if history else None,
            "generated_at": now.isoformat()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--output", type=Path, default=Path("private-exports/waltrack-history.json"))
    args = parser.parse_args()
    try:
        if args.input.resolve() == args.output.resolve():
            raise ValueError("Input and output must differ")
        if args.input.stat().st_size > MAX_BYTES:
            raise ValueError("Input too large")
        result = normalize_history(json.loads(args.input.read_text(encoding="utf-8")))
        write_export(result, args.output)
    except (ValueError, TypeError, OSError) as exc:
        parser.error(str(exc))
    print("Saved marketplace history locally; no store-specific price verified.")


if __name__ == "__main__":
    main()
