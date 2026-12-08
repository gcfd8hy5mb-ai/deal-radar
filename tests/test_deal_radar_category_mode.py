"""Offline regression checks for category-only configuration."""
import pytest
import typer

from hd.cli import _need_brand_tokens
from hd.config import Settings


def settings(**kwargs):
    return Settings(_env_file=None, brands="", brand_tokens="",
                    shelf_category_walks="", **kwargs)


def test_category_only_guard_accepts_configured_category(monkeypatch):
    cfg = settings()
    cfg.shelf_category_walks = "Fixture department:fixture"
    _need_brand_tokens(cfg)


def test_empty_browse_scope_is_rejected():
    with pytest.raises(typer.Exit):
        _need_brand_tokens(settings())


def test_brand_mode_remains_supported():
    cfg = settings()
    cfg.brand_tokens = "Fixture brand:fixture"
    _need_brand_tokens(cfg)


@pytest.mark.asyncio
async def test_category_only_network_mode_rejected():
    from hd.pipeline.browse import run_browse
    from unittest.mock import MagicMock
    cfg = settings()
    cfg.shelf_category_walks = "Fixture department:fixture"
    with pytest.raises(ValueError, match="shelf tier"):
        await run_browse(cfg, store_ids=["fixture"], client=MagicMock(),
                         tiers=("network",))
