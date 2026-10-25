"""Unit tests for AssemblyService (P2W3) — real engine on Mock catalog.

Uses tmp_publish_root with canonical asset files placed on disk so the
resolve_asset_path "canonical" branch is exercised; the no-file case
exercises the "missing" branch (assembly still succeeds with an empty stage).
"""

from __future__ import annotations

from pathlib import Path

import pytest

pxr = pytest.importorskip("pxr")
from pxr import Usd, UsdGeom  # noqa: E402

from stage_weaver.core.domain.assembly import AssemblySpec, VariantChoice  # noqa: E402
from stage_weaver.core.pipeline.paths import canonical_asset_path  # noqa: E402
from stage_weaver.core.services.assembly_service import AssemblyService  # noqa: E402
from stage_weaver.core.services.mock_data import MockAssetCatalogReader  # noqa: E402


@pytest.fixture
def reader():
    return MockAssetCatalogReader()


@pytest.fixture
def service(reader, tmp_publish_root):
    return AssemblyService(reader=reader, publish_root=tmp_publish_root)


def _write_canonical_asset(
    root: Path, show: str, name: str, version: int, with_variant: bool = False
) -> Path:
    """Create an asset file at its canonical path with a Cube prim."""
    path = canonical_asset_path(show, name, version, publish_root=root)
    stage = Usd.Stage.CreateNew(str(path))
    cube = UsdGeom.Cube.Define(stage, f"/{name}")
    stage.SetDefaultPrim(cube.GetPrim())
    if with_variant:
        vsets = cube.GetPrim().GetVariantSets()
        vset = vsets.AddVariantSet("shading")
        vset.AddVariant("red")
        vset.AddVariant("blue")
    stage.GetRootLayer().Save()
    return path


def _place_city_0010_assets(root: Path) -> list[Path]:
    """Place canonical files for cy_city_0010 (comp v3, lighting v2, fx v2)."""
    paths = []
    for name, ver in [
        ("cy_city_0010_comp", 3),
        ("cy_city_0010_lighting", 2),
        ("cy_city_0010_fx", 2),
    ]:
        paths.append(_write_canonical_asset(root, "CyberPunk", name, ver))
    return paths


def test_assemble_canonical_success(service, tmp_publish_root):
    """All assets on disk (canonical) → success with 3 refs, 0 missing."""
    _place_city_0010_assets(tmp_publish_root)
    spec = AssemblySpec(show="CyberPunk", seq="seq001_city", shot="cy_city_0010")
    result = service.assemble(spec)
    assert result.success is True
    assert len(result.refs) == 3
    assert len(result.missing) == 0
    assert len(result.outdated) == 0
    assert result.output_path is not None and result.output_path.exists()


def test_assemble_stage_shape_and_rule1(service, tmp_publish_root):
    """Read back the shot stage: root /Shot/{shot} + 3 typed Cube prims."""
    _place_city_0010_assets(tmp_publish_root)
    spec = AssemblySpec(show="CyberPunk", seq="seq001_city", shot="cy_city_0010")
    result = service.assemble(spec)
    stage = Usd.Stage.Open(str(result.output_path))
    root = stage.GetPrimAtPath("/Shot/cy_city_0010")
    assert root.IsValid()
    for name in ("cy_city_0010_comp", "cy_city_0010_lighting", "cy_city_0010_fx"):
        prim = stage.GetPrimAtPath(f"/Shot/cy_city_0010/{name}")
        assert prim.IsValid(), f"missing prim {name}"
        # Rule #1: reference prim resolves to the asset's Cube type.
        assert prim.GetTypeName() == "Cube", f"{name} type overridden"


def test_assemble_authors_canonical_default_prim(service, tmp_publish_root):
    """defaultPrim must be the root-level container name, not a prim path.

    USD requires a root-level name; `SetDefaultPrim(<nested prim>)` silently
    authors "/Shot/<shot>" instead, which breaks `@file@<defaultPrim>`
    references and usdz packaging (decided 2026-10-24, option b).
    """
    _place_city_0010_assets(tmp_publish_root)
    spec = AssemblySpec(show="CyberPunk", seq="seq001_city", shot="cy_city_0010")
    result = service.assemble(spec)

    stage = Usd.Stage.Open(str(result.output_path))
    default_prim = stage.GetRootLayer().defaultPrim
    assert default_prim == "Shot"
    assert "/" not in default_prim  # a path here means pxr got a nested prim
    # …and the stage shape is unchanged: /Shot/<shot>/<asset>.
    assert stage.GetDefaultPrim().GetPath().pathString == "/Shot"
    root = stage.GetPrimAtPath("/Shot/cy_city_0010")
    assert root.IsValid() and root.GetTypeName() == ""


def test_assemble_missing_assets_still_succeeds(service):
    """No files on disk → all missing, but stage is created (empty) and saved."""
    spec = AssemblySpec(show="CyberPunk", seq="seq001_city", shot="cy_city_0010")
    result = service.assemble(spec)
    assert result.success is True
    assert len(result.refs) == 3
    assert len(result.missing) == 3
    assert result.output_path is not None and result.output_path.exists()
    # Empty stage: root exists, no asset children.
    stage = Usd.Stage.Open(str(result.output_path))
    root = stage.GetPrimAtPath("/Shot/cy_city_0010")
    assert root.IsValid()
    assert not stage.GetPrimAtPath("/Shot/cy_city_0010/cy_city_0010_comp").IsValid()


def test_assemble_detects_outdated(service, tmp_publish_root):
    """cy_city_0020_lighting v1 < latest 2 → flagged outdated."""
    _write_canonical_asset(root=tmp_publish_root, show="CyberPunk",
                           name="cy_city_0020_comp", version=2)
    _write_canonical_asset(root=tmp_publish_root, show="CyberPunk",
                           name="cy_city_0020_lighting", version=1)
    spec = AssemblySpec(show="CyberPunk", seq="seq001_city", shot="cy_city_0020")
    result = service.assemble(spec)
    assert result.success is True
    outdated_names = [r.name for r in result.outdated]
    assert "cy_city_0020_lighting" in outdated_names
    assert "cy_city_0020_comp" not in outdated_names


def test_assemble_records_pins_and_history(service, tmp_publish_root):
    _place_city_0010_assets(tmp_publish_root)
    spec = AssemblySpec(show="CyberPunk", seq="seq001_city", shot="cy_city_0010")
    result = service.assemble(spec)
    pins = service.pins.list_for_shot("CyberPunk", "seq001_city", "cy_city_0010")
    assert len(pins) == 3
    history = service.history.list(shot="cy_city_0010")
    assert len(history) == 1
    rec = history[0]
    assert rec.status == "success"
    assert rec.refs_total == 3
    assert rec.refs_missing == 0


def test_assemble_applies_variant(service, tmp_publish_root):
    """VariantChoice applies a variant selection on the assembled prim."""
    _write_canonical_asset(root=tmp_publish_root, show="CyberPunk",
                           name="cy_city_0010_comp", version=3, with_variant=True)
    _write_canonical_asset(root=tmp_publish_root, show="CyberPunk",
                           name="cy_city_0010_lighting", version=2)
    _write_canonical_asset(root=tmp_publish_root, show="CyberPunk",
                           name="cy_city_0010_fx", version=2)
    spec = AssemblySpec(show="CyberPunk", seq="seq001_city", shot="cy_city_0010")
    comp_ref = next(r for r in service.query.list_assets("CyberPunk", "seq001_city",
                                                         "cy_city_0010")
                    if r.name == "cy_city_0010_comp")
    result = service.assemble(
        spec,
        variants=[VariantChoice(asset_ref=comp_ref, variant_set="shading",
                                variant_name="blue")],
    )
    assert result.success is True
    stage = Usd.Stage.Open(str(result.output_path))
    prim = stage.GetPrimAtPath("/Shot/cy_city_0010/cy_city_0010_comp")
    selection = prim.GetVariantSets().GetVariantSet("shading").GetVariantSelection()
    assert selection == "blue"


def test_assemble_unknown_shot_empty_success(service):
    """A shot with no assets in the mock → empty stage, success."""
    spec = AssemblySpec(show="CyberPunk", seq="seq003_chase", shot="cy_chase_0010")
    result = service.assemble(spec)
    assert result.success is True
    assert len(result.refs) == 0
    assert result.output_path is not None and result.output_path.exists()


def test_assemble_fixed_path_overwrites_in_same_process(service, tmp_publish_root):
    """P5 regression (decision 2026-09-08): re-assembling the same shot at a
    fixed output path must succeed even when a previous stage for that path
    is still alive in this process (pxr layer registry caches identifiers).

    Previously AssemblyService used Usd.Stage.CreateNew directly on the
    final path → "A layer already exists with identifier". Now it writes a
    unique temp sibling and atomically replaces the fixed path.
    """
    _place_city_0010_assets(tmp_publish_root)
    spec = AssemblySpec(show="CyberPunk", seq="seq001_city", shot="cy_city_0010")

    result1 = service.assemble(spec)
    assert result1.success is True

    # Simulate the GUI preview: keep a stage for the output path alive.
    from pxr import Usd

    held_stage = Usd.Stage.Open(str(result1.output_path))
    assert held_stage is not None

    # Second assembly of the SAME shot while the first stage is still alive.
    result2 = service.assemble(spec)
    assert result2.success is True
    assert result2.output_path == result1.output_path

    # No temp residue next to the output.
    leftovers = [p for p in result2.output_path.parent.iterdir()
                 if p.name.startswith(f".{result2.output_path.stem}.")]
    assert leftovers == [], f"temp residue left behind: {leftovers}"


def test_open_stage_latest_sees_reassembled_content(service, tmp_publish_root):
    """P5 regression: plain Usd.Stage.Open returns pxr's STALE cached layer
    after the file on disk was atomically replaced. open_stage_latest must
    Reload() the cached layer first so callers see the new content.
    """
    from pxr import Usd, UsdGeom

    from stage_weaver.core.usd.stage_factory import open_stage_latest

    spec = AssemblySpec(show="CyberPunk", seq="seq001_city", shot="cy_city_0010")

    # First assembly: 3 assets on disk → 3 reference prims.
    _place_city_0010_assets(tmp_publish_root)
    result = service.assemble(spec)
    held = Usd.Stage.Open(str(result.output_path))
    root = held.GetPrimAtPath("/Shot/cy_city_0010")
    assert len(root.GetChildren()) == 3

    # Second assembly where an asset is now MISSING (file removed) → 2 prims.
    canon = canonical_asset_path(
        "CyberPunk", "cy_city_0010_fx", 2, publish_root=tmp_publish_root
    )
    canon.unlink()
    service.assemble(spec)

    # Plain Open would return the cached layer (3 children, stale)…
    stale = Usd.Stage.Open(str(result.output_path))
    assert len(stale.GetPrimAtPath("/Shot/cy_city_0010").GetChildren()) == 3

    # …but open_stage_latest reloads and sees the new content (2 children).
    fresh = open_stage_latest(str(result.output_path))
    assert len(fresh.GetPrimAtPath("/Shot/cy_city_0010").GetChildren()) == 2
