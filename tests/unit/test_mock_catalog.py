"""Unit tests for the Mock catalog reader (P1W1)."""

from __future__ import annotations

from tests.fixtures.mock_catalog import MockAssetCatalogReader, MockAssemblyService
from stage_weaver.core.domain.assembly import AssemblySpec


def test_mock_shows_shape():
    reader = MockAssetCatalogReader()
    shows = reader.list_shows()
    assert [s["name"] for s in shows] == ["CyberPunk", "DragonLand", "SpaceOdyssey"]


def test_mock_sequences_shape():
    reader = MockAssetCatalogReader()
    seqs = reader.list_sequences("CyberPunk")
    assert [s["name"] for s in seqs] == ["seq001_city", "seq002_interior", "seq003_chase"]
    assert len(reader.list_sequences("DragonLand")) == 2
    assert len(reader.list_sequences("SpaceOdyssey")) == 2


def test_mock_shots_total_37():
    reader = MockAssetCatalogReader()
    total = 0
    for show in reader.list_shows():
        for seq in reader.list_sequences(show["name"]):
            total += len(reader.list_shots(show["name"], seq["name"]))
    assert total == 37


def test_mock_shots_city_9():
    reader = MockAssetCatalogReader()
    shots = reader.list_shots("CyberPunk", "seq001_city")
    assert len(shots) == 9
    assert shots[0]["name"] == "cy_city_0010"
    assert shots[0]["frame_start"] == 1001
    assert shots[0]["frame_end"] == 1100


def test_mock_assets_cy_city_0010():
    reader = MockAssetCatalogReader()
    # Shot id lookup: find first shot id by scanning assets
    # (list_assets takes shot_id; mock derives from internal map — verify via service)
    svc = MockAssemblyService()
    result = svc.assemble(AssemblySpec(show="CyberPunk", seq="seq001_city", shot="cy_city_0010"))
    assert result.success is True
    assert result.output_path.endswith("cy_city_0010.usda")


def test_mock_get_shot_by_code():
    reader = MockAssetCatalogReader()
    shot = reader.get_shot_by_code("CyberPunk", "seq001_city", "cy_city_0010")
    assert shot is not None
    assert shot["code"] == "0010"
    assert reader.get_shot_by_code("CyberPunk", "seq001_city", "nope") is None
