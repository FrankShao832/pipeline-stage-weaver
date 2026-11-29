"""Integration tests for PostgresAssetCatalogReader (P3W1).

Requires the real asset_manager DB; skipped when unavailable.
Asserts the shape the UI/engine depends on: the three seed shows
(CyberPunk / DragonLand / SpaceOdyssey, 37 shots / 8 assets), plus the
ADR-002 compat check (no alembic_version → ok=True + warning).

New shows (e.g. RainPool, registered 2026-09-07) are expected additions —
assertions target the seed shows as a subset rather than the full DB,
so pipeline growth does not break drift detection.
"""

from __future__ import annotations

import pytest

from stage_weaver.dal.asset_reader import (
    PostgresAssetCatalogReader,
    create_asset_reader,
)
from stage_weaver.dal.database import is_db_available

# Seed shows the engine/UI depends on. The live DB may contain more shows
# (RainPool was added 2026-09-07); drift checks focus on these.
SEED_SHOWS = ["CyberPunk", "DragonLand", "SpaceOdyssey"]


@pytest.fixture
def pg_reader():
    if not is_db_available():
        pytest.skip("asset_manager DB not reachable")
    return PostgresAssetCatalogReader()


def test_list_shows(pg_reader):
    shows = pg_reader.list_shows()
    names = sorted(s["name"] for s in shows)
    # Seed shows must all be present; extra shows (new projects) are fine.
    assert set(SEED_SHOWS) <= set(names)


def test_list_sequences(pg_reader):
    seqs = pg_reader.list_sequences("CyberPunk")
    assert {"name": "seq001_city"} in seqs
    assert len(seqs) == 3  # seq001_city / seq002_interior / seq003_chase


def test_list_shots(pg_reader):
    shots = pg_reader.list_shots("CyberPunk", "seq001_city")
    assert any(s["name"] == "cy_city_0010" for s in shots)
    assert shots[0]["name"] == "cy_city_0010"  # ordered by name


def test_count_shapes(pg_reader):
    """37 shots across the three seed shows (not counting added projects)."""
    total_shots = 0
    for show in SEED_SHOWS:
        for seq in pg_reader.list_sequences(show):
            total_shots += len(pg_reader.list_shots(show, seq["name"]))
    assert total_shots == 37


def test_list_assets_by_shot(pg_reader):
    refs = pg_reader.list_assets_by_shot(
        "CyberPunk", "seq001_city", "cy_city_0010"
    )
    assert len(refs) == 3
    names = {r.name for r in refs}
    assert names == {
        "cy_city_0010_comp",
        "cy_city_0010_lighting",
        "cy_city_0010_fx",
    }
    by_name = {r.name: r for r in refs}
    # USD publishes are the only readable references: fx and lighting have
    # .usd rows, so they carry a path.
    for name in ("cy_city_0010_fx", "cy_city_0010_lighting"):
        assert by_name[name].version_num >= 1
        assert by_name[name].file_path.endswith(".usd")
    # The seed comp stream only ever published .nk — no USD artifact exists, so
    # the ref keeps its version number but offers no path (2026-11-28 rule).
    comp = by_name["cy_city_0010_comp"]
    assert comp.version_num == 3
    assert comp.file_path == ""


def test_get_latest_version(pg_reader):
    refs = pg_reader.list_assets_by_shot(
        "CyberPunk", "seq001_city", "cy_city_0010"
    )
    comp = next(r for r in refs if r.name == "cy_city_0010_comp")
    assert pg_reader.get_latest_version(comp.id) == comp.version_num


def test_get_shot_by_code(pg_reader):
    shot = pg_reader.get_shot_by_code("CyberPunk", "seq001_city", "cy_city_0010")
    assert shot is not None
    assert shot["name"] == "cy_city_0010"
    assert shot["frame_start"] == 1001
    assert pg_reader.get_shot_by_code("CyberPunk", "seq001_city", "nope") is None


def test_check_schema_compat_ok_with_warning(pg_reader):
    ok, message = pg_reader.check_schema_compat()
    assert ok is True
    # ADR-002: no alembic_version → usable but flagged as unmigrated warning
    assert "alembic_version" in message


def test_create_asset_reader_factory_prefers_db():
    reader = create_asset_reader(prefer_db=True)
    if is_db_available():
        assert isinstance(reader, PostgresAssetCatalogReader)
    else:
        from stage_weaver.core.services.mock_data import MockAssetCatalogReader

        assert isinstance(reader, MockAssetCatalogReader)
