"""Integration test — full assembly flow (P2W4).

MockAssetCatalogReader + tmp publish root with canonical asset files on disk
→ AssemblyService.assemble → read the output stage back and assert prim
count, types (rule #1) and variant selection.
"""

from __future__ import annotations

from pathlib import Path

import pytest

pxr = pytest.importorskip("pxr")
from pxr import Usd, UsdGeom  # noqa: E402

from stage_weaver.core.domain.assembly import AssemblySpec  # noqa: E402
from stage_weaver.core.pipeline.paths import canonical_asset_path  # noqa: E402
from stage_weaver.core.services.assembly_service import AssemblyService  # noqa: E402
from stage_weaver.core.services.mock_data import MockAssetCatalogReader  # noqa: E402


@pytest.fixture
def reader():
    return MockAssetCatalogReader()


def _write_canonical_asset(
    root: Path, show: str, name: str, version: int
) -> Path:
    path = canonical_asset_path(show, name, version, publish_root=root)
    stage = Usd.Stage.CreateNew(str(path))
    cube = UsdGeom.Cube.Define(stage, f"/{name}")
    stage.SetDefaultPrim(cube.GetPrim())
    stage.GetRootLayer().Save()
    return path


def test_full_flow_roundtrip(reader, tmp_publish_root):
    """assemble cy_city_0010 (3 assets) → read back → assert structure."""
    for name, ver in [
        ("cy_city_0010_comp", 3),
        ("cy_city_0010_lighting", 2),
        ("cy_city_0010_fx", 2),
    ]:
        _write_canonical_asset(tmp_publish_root, "CyberPunk", name, ver)

    service = AssemblyService(reader=reader, publish_root=tmp_publish_root)
    spec = AssemblySpec(show="CyberPunk", seq="seq001_city", shot="cy_city_0010")
    result = service.assemble(spec)

    assert result.success is True
    assert len(result.refs) == 3
    assert len(result.missing) == 0
    assert result.output_path is not None and result.output_path.exists()

    # Read back and assert prim count + types.
    stage = Usd.Stage.Open(str(result.output_path))
    root = stage.GetPrimAtPath("/Shot/cy_city_0010")
    assert root.IsValid()
    expected = ["cy_city_0010_comp", "cy_city_0010_lighting", "cy_city_0010_fx"]
    children = [p.GetName() for p in root.GetChildren()]
    assert sorted(children) == sorted(expected)
    for name in expected:
        prim = stage.GetPrimAtPath(f"/Shot/cy_city_0010/{name}")
        assert prim.GetTypeName() == "Cube"  # rule #1: no declared type


def test_full_flow_with_missing_asset(reader, tmp_publish_root):
    """cy_city_0020: only comp on disk; lighting missing → partial success."""
    _write_canonical_asset(root=tmp_publish_root, show="CyberPunk",
                           name="cy_city_0020_comp", version=2)

    service = AssemblyService(reader=reader, publish_root=tmp_publish_root)
    spec = AssemblySpec(show="CyberPunk", seq="seq001_city", shot="cy_city_0020")
    result = service.assemble(spec)

    assert result.success is True
    assert len(result.missing) == 1
    assert result.missing[0].name == "cy_city_0020_lighting"
    assert len(result.outdated) == 1  # lighting v1 < latest 2
    stage = Usd.Stage.Open(str(result.output_path))
    children = [p.GetName() for p in
                stage.GetPrimAtPath("/Shot/cy_city_0020").GetChildren()]
    assert children == ["cy_city_0020_comp"]


def test_history_recorded_across_runs(reader, tmp_publish_root):
    """Two assemblies → two history records (in-memory history)."""
    _write_canonical_asset(root=tmp_publish_root, show="CyberPunk",
                           name="cy_city_0010_comp", version=3)
    _write_canonical_asset(root=tmp_publish_root, show="CyberPunk",
                           name="cy_city_0010_lighting", version=2)
    _write_canonical_asset(root=tmp_publish_root, show="CyberPunk",
                           name="cy_city_0010_fx", version=2)

    service = AssemblyService(reader=reader, publish_root=tmp_publish_root)
    service.assemble(AssemblySpec(show="CyberPunk", seq="seq001_city",
                                  shot="cy_city_0010"))
    service.assemble(AssemblySpec(show="CyberPunk", seq="seq001_city",
                                  shot="cy_city_0010"))
    assert len(service.history.list()) == 2
    assert len(service.history.list(shot="cy_city_0010")) == 2
    assert len(service.pins.list_for_shot("CyberPunk", "seq001_city",
                                          "cy_city_0010")) == 3
