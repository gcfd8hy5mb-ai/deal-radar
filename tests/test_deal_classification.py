import pytest
from hd.deal_classification import classify


def record(**updates):
    return {"price_cents": 1000, "discount_percent": 75,
            "price_evidence": "observed", "stale": False,
            "clearance_observed": True, **updates}


@pytest.mark.parametrize("discount,tier", [
    (95, "discount_95"), (94, "discount_90"), (90, "discount_90"),
    (89, "discount_75"), (75, "discount_75"), (74, "discount_50"),
    (50, "discount_50"), (49, "clearance"), (None, "clearance"),
])
def test_discount_boundaries(discount, tier):
    assert classify(record(discount_percent=discount))["tier"] == tier


def test_penny_requires_current_observed_price():
    assert classify(record(price_cents=1))["tier"] == "observed_penny"
    assert classify(record(price_cents=1, stale=True))["tier"] == "stale"
    assert classify(record(price_cents=1, price_evidence="unknown"))["tier"] == "unknown_price"


@pytest.mark.parametrize("price", [None, 0, -1])
def test_unknown_or_invalid_price(price):
    assert classify(record(price_cents=price))["tier"] == "unknown_price"


def test_price_filters_and_inventory():
    flags = classify(record(price_cents=499, in_stock=False))["flags"]
    assert "under_500_cents" in flags
    assert "under_100_cents" not in flags
    assert "reported_out_of_stock" in flags
    assert "under_500_cents" not in classify(record(price_cents=500))["flags"]


def test_review_is_not_penny_prediction():
    result = classify(record(price_cents=200, discount_percent=96))
    assert "deep_clearance_review" in result["flags"]
    assert result["tier"] == "discount_95"
