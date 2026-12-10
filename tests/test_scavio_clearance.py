from datetime import datetime, timezone
import pytest
from hd.scavio_clearance import normalize_page

NOW = datetime(2026, 12, 9, 20, tzinfo=timezone.utc)

def product(**updates):
    return {"item_id":"123456789", "title":"Synthetic fixture",
            "brand":"Fixture", "price":"100.00", "clearance_price":"19.99",
            "store_quantity":2, **updates}

def page(*products, **updates):
    return {"data":{"store_id":"0001","store_name":"Fixture",
                    "retrieved_at":NOW.isoformat(), "products":list(products),
                    **updates}}

def test_qualifying_product():
    r = normalize_page(page(product()), "0001", now=NOW)["records"][0]
    assert r["price_cents"] == 1999
    assert r["discount_percent"] == 80
    assert r["store_id"] == "0001"
    assert r["clearance_observed"] is True
    assert r["in_stock"] is True

@pytest.mark.parametrize("changes", [
    {"clearance_price":"20.01"}, {"store_quantity":0},
    {"store_quantity":None}, {"store_quantity":True},
    {"clearance_price":None}, {"clearance_price":"100.00"},
])
def test_nonqualifying_product(changes):
    assert normalize_page(page(product(**changes)), "0001", now=NOW)["record_count"] == 0

def test_wrong_store():
    with pytest.raises(ValueError):
        normalize_page(page(product()), "0002", now=NOW)

def test_unconfirmed_identity():
    with pytest.raises(ValueError):
        normalize_page(page(product(item_id=None)), "0001", now=NOW)

def test_empty_filtered_page():
    assert normalize_page(page(), "0001", now=NOW)["record_count"] == 0

def test_oversized_page():
    with pytest.raises(ValueError):
        normalize_page(page(*[product() for _ in range(25)]), "0001", now=NOW)

def test_future_observation():
    with pytest.raises(ValueError):
        normalize_page(page(product(), retrieved_at="2027-01-01T00:00:00Z"), "0001", now=NOW)
