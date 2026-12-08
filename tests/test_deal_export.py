from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json

import pytest

from hd.db.models import Product, Store, StoreSnapshot, WalkCoverage
from hd.deal_export import build_export, write_export

NOW = datetime(2026, 12, 8, tzinfo=timezone.utc)


@pytest.mark.asyncio
async def test_latest_per_store_and_price_evidence(db_session):
    db_session.add_all([
        Product(item_id="fixture1", title="Fixture appliance", brand="Fixture"),
        Product(item_id="fixture2", title="Fixture furniture", brand="Fixture"),
        Store(store_id="A", name="Fixture store"),
        StoreSnapshot(store_id="A", item_id="fixture1", ts=NOW-timedelta(days=3),
                      price_value=Decimal("25.00")),
        StoreSnapshot(store_id="A", item_id="fixture1", ts=NOW,
                      price_value=Decimal("25.00"), clearance_value=Decimal("0.01"),
                      price_original=Decimal("100.00"), raw_json={"secret": "not exported"},
                      nav_param="fixture-region"),
        StoreSnapshot(store_id="B", item_id="fixture1", ts=NOW,
                      price_value=Decimal("99.00")),
        StoreSnapshot(store_id="A", item_id="fixture2", ts=NOW-timedelta(days=3),
                      price_value=None, clearance_value=None),
        WalkCoverage(run_id=1, store_id="A", tier="IN_STORE", label="Appliances",
                     started=NOW-timedelta(minutes=1), ended=NOW+timedelta(minutes=1),
                     nav_param="fixture-region", status="truncated"),
    ])
    await db_session.commit()
    result = await build_export(db_session, ["A"], now=NOW)
    assert result["record_count"] == 2
    first, second = result["records"]
    assert first["price_cents"] == 1
    assert first["penny_observed"] is True
    assert first["catalog_region"] == "Appliances"
    assert first["coverage_status"] == "truncated"
    assert first["discount_percent"] == 99
    assert second["price_cents"] is None
    assert second["stale"] is True
    assert second["penny_observed"] is False
    assert second["price_evidence"] == "unknown"
    assert "secret" not in json.dumps(result)
    assert result["complete_catalog"] is False


@pytest.mark.asyncio
async def test_empty_store_export(db_session):
    result = await build_export(db_session, ["A"], now=NOW)
    assert result["records"] == []
    assert result["record_count"] == 0
    with pytest.raises(ValueError):
        await build_export(db_session, [], now=NOW)


def test_write_export(tmp_path):
    target = tmp_path / "private" / "deals.json"
    write_export({"records": []}, target)
    assert json.loads(target.read_text()) == {"records": []}
    assert target.stat().st_mode & 0o077 == 0
    with pytest.raises(ValueError):
        write_export({}, tmp_path / "database.db")
