"""Unit tests for pipeline path conventions (P2W1)."""

from __future__ import annotations

from pathlib import Path

import pytest

from stage_weaver.core.domain.assembly import AssetRef
from stage_weaver.core.pipeline.paths import (
    canonical_asset_path,
    resolve_asset_path,
    resolve_publish_root,
    shot_output_path,
)


@pytest.fixture
def tmp_root(tmp_path: Path) -> Path:
    return tmp_path / "publish"


def test_shot_output_path_join(tmp_root):
    p = shot_output_path("CyberPunk", "seq001_city", "cy_city_0010", tmp_root)
    assert p == tmp_root / "CyberPunk" / "seq001_city" / "cy_city_0010" / "cy_city_0010.usda"


def test_shot_output_path_relative(tmp_path):
    root = Path("relative/publish")
    p = shot_output_path("Show", "seq", "shot_x", root)
    assert str(p).startswith("relative/publish")


def test_shot_output_path_absolute_default():
    p = shot_output_path("Show", "seq", "shot_x")
    assert p.is_absolute()


def test_canonical_asset_path(tmp_root):
    p = canonical_asset_path("CyberPunk", "cy_city_0010_comp", 3, tmp_root)
    assert p == (
        tmp_root / "CyberPunk" / "assets" / "cy_city_0010_comp"
        / "v003" / "cy_city_0010_comp_v003.usd"
    )


def test_resolve_state_db(tmp_path):
    root = tmp_path / "publish"
    db_file = root / "somewhere" / "asset.usd"
    db_file.parent.mkdir(parents=True)
    db_file.write_text("#usda 1.0\n")
    ref = AssetRef(id=1, name="a", department="comp", file_path=str(db_file), version_num=3)
    r = resolve_asset_path(ref, "CyberPunk", publish_root=root)
    assert r.source == "db"
    assert r.exists is True


def test_resolve_state_canonical(tmp_path):
    root = tmp_path / "publish"
    canon = canonical_asset_path("CyberPunk", "cy_city_0010_comp", 3, root)
    canon.parent.mkdir(parents=True)
    canon.write_text("#usda 1.0\n")
    ref = AssetRef(
        id=1, name="cy_city_0010_comp", department="comp",
        file_path="/publish/cyberpunk/city/v003/stale.usd",  # old seeded format, missing
        version_num=3,
    )
    r = resolve_asset_path(ref, "CyberPunk", publish_root=root)
    assert r.source == "canonical"
    assert r.path == canon


def test_resolve_state_missing(tmp_path):
    root = tmp_path / "publish"
    ref = AssetRef(
        id=1, name="ghost", department="fx",
        file_path="/publish/cyberpunk/city/v001/ghost.usd",
        version_num=1,
    )
    r = resolve_asset_path(ref, "CyberPunk", publish_root=root)
    assert r.source == "missing"
    assert r.exists is False
    assert "not found" in r.message


def test_resolve_publish_root_from_settings():
    # Default settings publish_root is absolute (project config)
    assert resolve_publish_root().is_absolute()
