"""Offline evidence assessment for supplied observations and shopper reports.

No retailer requests. Reports are leads, not independently verified purchases.
"""
from datetime import datetime, timedelta, timezone


def assess(record, reports, *, now=None):
    now = now or datetime.now(timezone.utc)
    identity = tuple(record.get(k) for k in ("retailer", "store_id", "item_id"))
    def recent(value):
        try:
            ts = datetime.fromisoformat(value)
            return ts.tzinfo is not None and timedelta(0) <= now-ts <= timedelta(days=7)
        except (ValueError, TypeError):
            return False
    local = set()
    other = set()
    for report in reports:
        if report.get("retailer") != identity[0] or report.get("item_id") != identity[2]:
            continue
        if type(report.get("price_cents")) is not int or report["price_cents"] != 1:
            continue
        if not recent(report.get("observed_at")):
            continue
        source = report.get("source_id")
        if not isinstance(source, str) or not source.strip():
            continue
        if report.get("store_id") == identity[1]:
            local.add(source.strip().casefold())
        elif report.get("store_id"):
            other.add(source.strip().casefold())
    other -= local
    fresh = False
    try:
        ts = datetime.fromisoformat(record.get("observed_at"))
        fresh = ts.tzinfo is not None and timedelta(0) <= now-ts <= timedelta(hours=48)
    except (ValueError, TypeError):
        pass
    observed = fresh and record.get("stale") is False and record.get("price_evidence") == "observed"
    price = record.get("price_cents")
    exact = observed and type(price) is int and price == 1
    reasons = []
    if exact:
        reasons.append("recent one-cent price observation")
    if local:
        reasons.append("recent same-store penny reports")
    if other:
        reasons.append("recent other-store penny reports")
    # No invented probability or retailer-specific hidden-state inference.
    if exact:
        status = "observed_penny"
    elif len(local) >= 2:
        status = "multiple_local_reports"
    elif local:
        status = "local_report"
    elif other:
        status = "other_store_lead"
    else:
        status = "no_penny_evidence"
    return {"status": status, "local_source_count": len(local),
            "other_store_source_count": len(other), "reasons": reasons,
            "register_price_verified": False}
