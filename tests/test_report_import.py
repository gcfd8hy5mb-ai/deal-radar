from datetime import datetime, timezone, timedelta
import pytest
from hd.report_import import aggregate, enrich

NOW = datetime(2026, 12, 8, 20, tzinfo=timezone.utc)


def report(**changes):
    return {"retailer": "fixture", "store_id": "001", "item_id": "009",
            "source_id": "source-a", "currency": "USD", "price_cents": 1,
            "observed_at": NOW.isoformat(), **changes}


def payload(**changes):
    return {"schema_version": 1, "source": "local_observations", "records": [
        {"retailer": "fixture", "store_id": "001", "item_id": "009",
         "price_cents": 499, "price_evidence": "observed", "stale": False,
         "observed_at": NOW.isoformat(), **changes}
    ]}


def test_deduplicate_source_and_drop_expired():
    records = aggregate([report(), report(source_id="SOURCE-A"),
                         report(observed_at=(NOW-timedelta(days=1)).isoformat()),
                         report(source_id="expired", observed_at=(NOW-timedelta(days=8)).isoformat())],
                        now=NOW)
    assert len(records) == 1
    assert records[0]["observed_at"] == NOW.isoformat()


def test_local_and_other_store_evidence():
    result = enrich(payload(), [report(), report(source_id="source-b"),
                               report(store_id="002", source_id="source-c")], now=NOW)
    record = result["records"][0]
    assert record["price_cents"] == 499
    evidence = record["penny_evidence"]
    assert evidence["status"] == "multiple_local_reports"
    assert evidence["local_source_count"] == 2
    assert evidence["other_store_source_count"] == 1
    assert evidence["register_price_verified"] is False
    assert result["report_summary"]["independence_verified"] is False


def test_other_store_is_only_lead():
    result = enrich(payload(), [report(store_id="002")], now=NOW)
    assert result["records"][0]["penny_evidence"]["status"] == "other_store_lead"
    assert result["report_summary"]["unmatched_reports"] == 1


def test_retailer_and_sku_isolation():
    result = enrich(payload(), [report(retailer="other"), report(item_id="9")], now=NOW)
    assert result["records"][0]["penny_evidence"]["status"] == "no_penny_evidence"


def test_exact_observed_penny_separate_from_reports():
    result = enrich(payload(price_cents=1), [], now=NOW)
    assert result["records"][0]["penny_evidence"]["status"] == "observed_penny"
    assert result["records"][0]["penny_evidence"]["register_price_verified"] is False


@pytest.mark.parametrize("changes", [
    {"price_cents": 0}, {"price_cents": True}, {"price_cents": 5},
    {"currency": "EUR"}, {"source_id": ""}, {"store_id": ""},
    {"observed_at": "2026-12-08T19:00:00"},
    {"observed_at": "2026-12-09T00:00:00+00:00"},
])
def test_invalid_reports(changes):
    with pytest.raises(ValueError):
        aggregate([report(**changes)], now=NOW)


def test_demo_rejected():
    with pytest.raises(ValueError):
        enrich({"schema_version": 1, "source": "synthetic_demo", "records": []}, [], now=NOW)
