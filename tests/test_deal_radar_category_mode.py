"""Offline regression checks for all-brand category-only browsing."""
from types import SimpleNamespace

import pytest
import typer

from hd.cli import _need_brand_tokens
from hd.config import Settings
from hd.pipeline import browse as browse_pipeline


def settings(**kwargs):
    values = {
        "_env_file": None,
        "brands": "",
        "brand_tokens": "",
        "shelf_category_walks": "",
        "browse_request_budget": 0,
        "browse_walk_admission_ceiling": 0,
    }
    values.update(kwargs)
    return Settings(**values)


def test_category_only_mode_is_accepted_without_brand_tokens():
    _need_brand_tokens(settings(category_only_enabled=True))


def test_empty_scope_is_rejected_when_category_only_is_disabled():
    with pytest.raises(typer.Exit):
        _need_brand_tokens(settings(category_only_enabled=False))


def test_brand_mode_remains_supported():
    _need_brand_tokens(settings(brand_tokens="Fixture brand:fixture"))


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("tier", "expected_filter", "expected_count"),
    [
        ("shelf", "IN_STORE", 2),
        ("network", "ALL", 2),
    ],
)
async def test_category_only_tier_discovers_categories_and_captures_all_brands(
    monkeypatch, tier, expected_filter, expected_count
):
    cfg = settings(
        browse_shelf_fraction=0.5,
        browse_network_categories_per_run=2,
    )
    client = SimpleNamespace(is_throttled=False, request_count=0)
    summary = browse_pipeline.BrowseSummary()
    cursors = {}
    seen = set()
    captured = []
    categories = [
        {"label": "Appliances", "token": "appl", "count": 10},
        {"label": "Bath", "token": "bath", "count": 12},
        {"label": "Furniture", "token": "furn", "count": 14},
        {"label": "Garden", "token": "gard", "count": 16},
    ]
    facet_calls = []

    async def fake_fetch_facets(client_arg, settings_arg, nav_param, store_id,
                                storefilter, page_size=None):
        facet_calls.append((nav_param, store_id, storefilter, page_size))
        return 52, {"Category": categories}, {"fixture": True}

    async def fake_resolve_walks(client_arg, settings_arg, nav_param, label,
                                 store_id, storefilter, **kwargs):
        return [browse_pipeline.Walk(nav_param, label, kwargs.get("total") or 10)]

    async def fake_capture(client_arg, settings_arg, summary_arg, run_id, walk,
                           store_id, storefilter, seen_arg, brands):
        assert walk.all_brands is True
        assert brands == []
        captured.append((walk.label, storefilter))
        summary_arg.walks += 1

    monkeypatch.setattr(browse_pipeline, "fetch_facets", fake_fetch_facets)
    monkeypatch.setattr(browse_pipeline, "resolve_walks", fake_resolve_walks)
    monkeypatch.setattr(browse_pipeline, "_capture_walk", fake_capture)

    await browse_pipeline._run_category_only_tier(
        client, cfg, summary, 1, "fixture-store", seen, cursors, tier
    )

    assert facet_calls == [(cfg.root_nav_param, "fixture-store", expected_filter, 1)]
    assert len(captured) == expected_count
    assert all(storefilter == expected_filter for _, storefilter in captured)
    assert summary.walks == expected_count
    assert next(iter(cursors.values())) == expected_count


@pytest.mark.asyncio
async def test_category_only_tier_keeps_cursor_on_deferred_category(monkeypatch):
    cfg = settings(browse_shelf_fraction=1.0)
    client = SimpleNamespace(is_throttled=False, request_count=0)
    summary = browse_pipeline.BrowseSummary()
    cursors = {}
    categories = [
        {"label": "Appliances", "token": "appl", "count": 10},
        {"label": "Bath", "token": "bath", "count": 12},
    ]

    async def fake_fetch_facets(*args, **kwargs):
        return 22, {"Category": categories}, {"fixture": True}

    async def fake_resolve_walks(client_arg, settings_arg, nav_param, label,
                                 store_id, storefilter, **kwargs):
        return [browse_pipeline.Walk(nav_param, label, 10)]

    def refuse_walk(client_arg, settings_arg, walk):
        return walk.label != "Appliances"

    async def fake_capture(*args, **kwargs):
        pytest.fail("A deferred category must not be captured")

    monkeypatch.setattr(browse_pipeline, "fetch_facets", fake_fetch_facets)
    monkeypatch.setattr(browse_pipeline, "resolve_walks", fake_resolve_walks)
    monkeypatch.setattr(browse_pipeline, "admits", refuse_walk)
    monkeypatch.setattr(browse_pipeline, "_capture_walk", fake_capture)

    await browse_pipeline._run_category_only_tier(
        client, cfg, summary, 1, "fixture-store", set(), cursors, "shelf"
    )

    assert next(iter(cursors.values())) == 0
    assert summary.deferred_walks == 1
