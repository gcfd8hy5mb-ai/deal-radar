from datetime import datetime, timezone, timedelta
import pytest
from hd.feed_import import build_feed, money, read_rows

NOW = datetime(2026, 12, 8, 20, tzinfo=timezone.utc)


def row(**updates):
    return {
        "retailer": "fixture", "store_id": "0001", "item_id": "0012",
        "title": "Synthetic test item", "currency": "USD",
        "observed_at": NOW.isoformat(), "price": "9.99",
        "original_price": "20.00", "clearance": "true",
        **updates,
    }


def test_history_and_duplicate_observations():
    older = row(observed_at=(NOW-timedelta(days=1)).isoformat(), price="15.00")
    current = row()
    result = build_feed([current, older, current], "synthetic test", now=NOW)
    assert result["record_count"] == 1
    r = result["records"][0]
    assert r["item_id"] == "0012"
    assert r["source_provider"] == "synthetic test"
    assert r["price_change_cents"] == -501
    assert r["history"]["low_cents"] == 999
    assert r["history"]["observations"] == 2
    assert r["discount_percent"] == 50
    assert result["complete_catalog"] is False


def test_store_and_retailer_isolation():
    data = build_feed([row(), row(store_id="0002"), row(retailer="other")], "fixture", now=NOW)
    assert data["record_count"] == 3


def test_penny_evidence_and_staleness():
    r = build_feed([row(price="0.01")], "fixture", now=NOW)["records"][0]
    assert r["classification"]["tier"] == "observed_penny"
    r = build_feed([row(price="0.01", observed_at=(NOW-timedelta(days=3)).isoformat())],
                   "fixture", now=NOW)["records"][0]
    assert r["penny_observed"] is False
    assert r["classification"]["tier"] == "stale"


@pytest.mark.parametrize("price", ["0", "-1", "0.001", "NaN", "Infinity", "bad"])
def test_invalid_money(price):
    with pytest.raises(ValueError):
        money(price)


def test_missing_price_and_conflict():
    r = build_feed([row(price="")], "fixture", now=NOW)["records"][0]
    assert r["price_cents"] is None
    assert r["price_evidence"] == "unknown"
    with pytest.raises(ValueError, match="conflicting"):
        build_feed([row(), row(price="1.00")], "fixture", now=NOW)


@pytest.mark.parametrize("change", [
    {"observed_at": "2026-12-08T19:00:00"},
    {"observed_at": "2026-12-09T00:00:00+00:00"},
    {"currency": "EUR"},
    {"store_id": ""},
    {"in_stock": "maybe"},
])
def test_invalid_rows(change):
    with pytest.raises(ValueError):
        build_feed([row(**change)], "fixture", now=NOW)


def test_csv_preserves_leading_zeroes(tmp_path):
    file = tmp_path / "sample.csv"
    file.write_text("retailer,store_id,item_id,title,currency,observed_at,price\nfixture,0001,0012,Test,USD,2026-12-08T20:00:00+00:00,2.00\n")
    result = build_feed(read_rows(file), "fixture", now=NOW)
    assert result["records"][0]["store_id"] == "0001"


def test_hunt_metadata_roundtrip():
    photo = "data:image/png;base64,iVBORw0KGgo="
    record = build_feed([row(aisle="12", bay="04", catalog_region="Tools",
                             promotion_type=" Weekly-Sale ", image_data=photo)],
                        "fixture", now=NOW)["records"][0]
    assert record["aisle"] == "12"
    assert record["bay"] == "04"
    assert record["catalog_region"] == "Tools"
    assert record["promotion_type"] == "weekly_sale"
    assert record["image_data"] == photo


@pytest.mark.parametrize("value", ["sale", "Weekly Sale", "Special-Buy", "coupon"])
def test_ordinary_promotion_preserved(value):
    record = build_feed([row(promotion_type=value, price="0.01")],
                        "fixture", now=NOW)["records"][0]
    assert record["promotion_type"] == value.lower().replace(" ", "_").replace("-", "_")


@pytest.mark.parametrize("image", [
    "https://example.invalid/photo.jpg", "data:image/svg+xml;base64,AAAA",
    "data:image/png;base64,<script>", "data:image/png;base64," + "A" * 350001,
    None, 123,
])
def test_untrusted_or_oversized_photo_omitted(image):
    record = build_feed([row(image_data=image)], "fixture", now=NOW)["records"][0]
    assert "image_data" not in record


def test_latest_observation_preserves_current_location():
    older = row(observed_at=(NOW-timedelta(days=1)).isoformat(), aisle="2", bay="1")
    latest = row(aisle="12", bay="4")
    record = build_feed([latest, older], "fixture", now=NOW)["records"][0]
    assert (record["aisle"], record["bay"]) == ("12", "4")
    assert record["history"]["observations"] == 2
