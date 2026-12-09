"""Import permitted local shopper reports; no fetching or uploading.

source_id is an operator-assigned source label, not proof of independence.
Do not supply shopper names, contact information, receipts or credentials.
"""
import argparse
from collections import defaultdict
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path

from hd.feed_import import required, timestamp, read_rows, MAX_BYTES, MAX_ROWS
from hd.deal_export import write_export
from hd.penny_evidence import assess


def aggregate(reports, *, now=None):
    now = now or datetime.now(timezone.utc)
    unique = {}
    for i, row in enumerate(reports, 1):
        if i > MAX_ROWS or not isinstance(row, dict):
            raise ValueError("Invalid report list")
        try:
            retailer = required(row, "retailer").lower()
            store = required(row, "store_id")
            item = required(row, "item_id")
            source = required(row, "source_id").casefold()
            ts = timestamp(required(row, "observed_at"))
            if ts > now:
                raise ValueError("Future report")
            if row.get("currency") != "USD":
                raise ValueError("Only USD reports supported")
            if type(row.get("price_cents")) not in (int, str) or str(row["price_cents"]) != "1":
                raise ValueError("Only explicitly reported one-cent prices accepted")
        except (ValueError, TypeError) as exc:
            raise ValueError(f"Report {i}: {exc}") from exc
        if now-ts > timedelta(days=7):
            continue
        key = (retailer, store, item, source)
        prior = unique.get(key)
        if prior is None or ts > prior[0]:
            unique[key] = (ts, {
                "retailer": retailer, "store_id": store, "item_id": item,
                "source_id": source, "price_cents": 1,
                "observed_at": ts.isoformat(),
            })
    return [unique[k][1] for k in sorted(unique)]


def enrich(payload, reports, *, now=None):
    now = now or datetime.now(timezone.utc)
    if not isinstance(payload, dict) or payload.get("schema_version") != 1 or payload.get("source") != "local_observations":
        raise ValueError("Expected a local observations export, not demo data")
    rows = payload.get("records")
    if not isinstance(rows, list) or len(rows) > MAX_ROWS:
        raise ValueError("Invalid observation list")
    clean = aggregate(reports, now=now)
    by_item = defaultdict(list)
    for r in clean:
        by_item[(r["retailer"], r["item_id"])].append(r)
    records = []
    seen = set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Invalid observation record")
        retailer = required(row, "retailer").lower()
        store, item = required(row, "store_id"), required(row, "item_id")
        identity = (retailer, store, item)
        if identity in seen:
            raise ValueError("Duplicate observation identity")
        seen.add(identity)
        record = dict(row, retailer=retailer, store_id=store, item_id=item)
        record["penny_evidence"] = assess(record, by_item[(retailer, item)], now=now)
        records.append(record)
    # Unmatched reports remain separate; never fabricate inventory or a price.
    unmatched = [r for r in clean if (r["retailer"], r["store_id"], r["item_id"]) not in seen]
    return {**payload, "records": records, "record_count": len(records),
            "report_summary": {"accepted_source_store_item_reports": len(clean),
                               "unmatched_reports": len(unmatched),
                               "evaluated_at": now.isoformat(),
                               "independence_verified": False},
            "generated_at": now.isoformat()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("observations", type=Path)
    parser.add_argument("reports", type=Path)
    parser.add_argument("--output", type=Path, default=Path("private-exports/enriched.json"))
    args = parser.parse_args()
    if args.output.resolve() in (args.observations.resolve(), args.reports.resolve()):
        parser.error("Output must be separate from inputs")
    try:
        if args.observations.stat().st_size > MAX_BYTES:
            raise ValueError("Observation file exceeds 20 MB")
        payload = json.loads(args.observations.read_text(encoding="utf-8"))
        result = enrich(payload, read_rows(args.reports))
        write_export(result, args.output)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(f"Processed {result['record_count']} observations locally.")


if __name__ == "__main__":
    main()
