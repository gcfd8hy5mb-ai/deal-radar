from datetime import datetime, timezone
import pytest
from hd.waltrack_history import normalize_history

NOW = datetime(2026, 12, 9, tzinfo=timezone.utc)


def fixture(**changes):
    return {"item_id": "123456", "marketplace": "com", "currency": "USD",
            "history_limited": True, "history": [
                {"price": 9.99, "checked_at": "2026-12-08T12:00:00Z", "seller": "example", "in_stock": True},
                {"price": 49.99, "checked_at": "2026-12-01T12:00:00Z", "seller": "example", "in_stock": True},
                {"price": 0.01, "checked_at": "2026-12-07T12:00:00Z", "seller": "other", "in_stock": False},
            ], **changes}


def test_history_sorted_and_separate():
    result = normalize_history(fixture(), now=NOW)
    assert result["latest"]["price_cents"] == 999
    assert result["lowest_cents"] == 1
    assert result["highest_cents"] == 4999
    assert result["store_id"] is None
    assert result["local_clearance_verified"] is False
    assert result["source"] == "waltrack_marketplace_history"
    assert result["history_limited"] is True


def test_empty_history():
    result = normalize_history(fixture(history=[]), now=NOW)
    assert result["latest"] is None
    assert result["lowest_cents"] is None


def test_no_offer_is_not_zero():
    data = fixture(history=[{"price": None, "checked_at": "2026-12-08T12:00:00Z"}])
    assert normalize_history(data, now=NOW)["latest"]["price_cents"] is None


@pytest.mark.parametrize("changes", [
    {"marketplace": "ca"}, {"currency": "CAD"}, {"item_id": "abc"},
    {"history": [{"price": -1, "checked_at": "2026-12-08T12:00:00Z"}]},
    {"history": [{"price": 1, "checked_at": "2027-01-01T00:00:00Z"}]},
    {"history": [{"price": 1, "checked_at": "2026-12-08T12:00:00"}]},
])
def test_invalid_input(changes):
    with pytest.raises(ValueError):
        normalize_history(fixture(**changes), now=NOW)


def test_duplicates():
    data = fixture()
    data["history"].append(dict(data["history"][0]))
    assert len(normalize_history(data, now=NOW)["history"]) == 3
    data["history"][-1]["price"] = 7
    with pytest.raises(ValueError):
        normalize_history(data, now=NOW)
