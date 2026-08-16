"""Unit tests for config/settings.py (P0)."""

from __future__ import annotations

from config.settings import Settings, get_settings


def test_get_settings_singleton():
    assert get_settings() is get_settings()


def test_db_defaults():
    settings = Settings()
    assert settings.db.name == "asset_manager"
    assert settings.db.port == 5432
    assert settings.db.host == "localhost"


def test_db_url():
    settings = Settings()
    url = settings.db.url
    assert url.startswith("postgresql://")
    assert url.endswith(":5432/asset_manager")


def test_paths_resolve():
    settings = get_settings()
    assert settings.publish_root.exists() or settings.publish_root.is_absolute()
    assert settings.sim_root.name == "sim_output"
    assert settings.db_schema == "stage_weaver"
