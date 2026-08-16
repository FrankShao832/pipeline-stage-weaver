"""Pytest fixtures for StageWeaver.

- tmp_publish_root: isolated output root per test (tmp_path based)
- db_available: session-scoped DB probe (skip tests when DB is down)
- mock_reader: a MockAssetCatalogReader instance (P1 fixture, shape-aligned to real DB)
"""

from __future__ import annotations

import socket
from pathlib import Path

import pytest

from config.settings import get_settings

# Make project root importable (config package lives at repo root)
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


@pytest.fixture
def tmp_publish_root(tmp_path: Path) -> Path:
    """An isolated publish root for a single test."""
    root = tmp_path / "publish"
    root.mkdir(parents=True)
    return root


@pytest.fixture(scope="session")
def db_available() -> bool:
    """Probe whether the asset_manager PostgreSQL DB is reachable.

    Session-scoped; tests that require the real DB should `skip` when False.
    """
    settings = get_settings()
    try:
        import psycopg2

        conn = psycopg2.connect(
            host=settings.db.host,
            port=settings.db.port,
            dbname=settings.db.name,
            user=settings.db.user,
            password=settings.db.password,
            connect_timeout=2,
        )
        conn.close()
        return True
    except Exception:
        return False


@pytest.fixture
def mock_reader():
    """A MockAssetCatalogReader shaped like the real DB (3 shows / 37 shots / 8 assets)."""
    from tests.fixtures.mock_catalog import MockAssetCatalogReader

    return MockAssetCatalogReader()
