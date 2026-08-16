"""Unit tests for composition + layer ops (P2W2) — rule #1 regression.

Rule #1: reference prims must be DefinePrim (no type). If a caller declares
a type (e.g. UsdGeom.Xform.Define), the referenced asset's type is overridden
and geometry disappears. These tests assert the safe path works and that the
unsafe path is detectable.
"""

from __future__ import annotations

from pathlib import Path

import pytest

pxr = pytest.importorskip("pxr")
from pxr import Sdf, Usd, UsdGeom  # noqa: E402

from stage_weaver.core.usd.composition import (  # noqa: E402
    add_payload,
    add_reference,
    add_sublayer,
    set_variant,
)
from stage_weaver.core.usd.layer_ops import flatten_for_check, save  # noqa: E402
from stage_weaver.core.usd.stage_factory import create_stage  # noqa: E402


@pytest.fixture
def asset_stage(tmp_path: Path):
    """A reference-able asset: /Cube (Cube prim, typed, defaultPrim set)."""
    path = tmp_path / "asset.usda"
    stage = Usd.Stage.CreateNew(str(path))
    cube = UsdGeom.Cube.Define(stage, "/Cube")
    stage.SetDefaultPrim(cube.GetPrim())
    stage.GetRootLayer().Save()
    return path


def test_add_reference_rule1_preserves_type(tmp_path, asset_stage):
    out = tmp_path / "shot.usda"
    stage = create_stage(out, root_prim="/Shot/x")
    prim = add_reference(stage, "/Shot/x/Cube", asset_stage)
    # Rule #1: the reference prim's resolved type must be Cube (from asset),
    # NOT Xform (which a declared type would have forced).
    assert prim.GetTypeName() == "Cube"
    save(stage)


def test_rule1_declared_type_overrides_and_loses_geometry(tmp_path, asset_stage):
    """Regression guard: declaring a type on a reference prim loses geometry."""
    out = tmp_path / "shot_bad.usda"
    stage = create_stage(out, root_prim="/Shot/x")
    # BAD practice (must not happen in pipeline code): Xform.Define on the ref
    bad = UsdGeom.Xform.Define(stage, "/Shot/x/CubeBad")
    bad.GetPrim().GetReferences().AddReference(Sdf.Reference(str(asset_stage)))
    save(stage)
    # Reload: the type is Xform (overridden) — geometry effectively hidden.
    reopened = Usd.Stage.Open(str(out))
    prim = reopened.GetPrimAtPath("/Shot/x/CubeBad")
    assert prim.GetTypeName() == "Xform"
    assert not UsdGeom.Cube(prim)  # not a Cube anymore — the pitfall


def test_flatten_preserves_type(tmp_path, asset_stage):
    out = tmp_path / "shot.usda"
    stage = create_stage(out, root_prim="/Shot/x")
    add_reference(stage, "/Shot/x/Cube", asset_stage)
    save(stage)
    flat = flatten_for_check(stage, tmp_path / "flat.usda")
    flat_stage = Usd.Stage.Open(str(flat))
    prim = flat_stage.GetPrimAtPath("/Shot/x/Cube")
    assert prim.GetTypeName() == "Cube"


def test_set_variant(tmp_path):
    asset = tmp_path / "var_asset.usda"
    stage = Usd.Stage.CreateNew(str(asset))
    root = stage.DefinePrim("/Thing")
    vsets = root.GetVariantSets()
    vset = vsets.AddVariantSet("shading")
    vset.AddVariant("red")
    vset.AddVariant("blue")
    stage.SetDefaultPrim(root)
    stage.GetRootLayer().Save()

    shot = tmp_path / "shot.usda"
    s = create_stage(shot, root_prim="/Shot/x")
    prim = add_reference(s, "/Shot/x/Thing", asset)
    assert set_variant(s, "/Shot/x/Thing", "shading", "blue") is True
    assert prim.GetVariantSets().GetVariantSet("shading").GetVariantSelection() == "blue"
    # Unknown variant set / name → False, no crash
    assert set_variant(s, "/Shot/x/Thing", "nope", "x") is False
    assert set_variant(s, "/Shot/x/Thing", "shading", "nope") is False


def test_add_payload_lazy(tmp_path, asset_stage):
    out = tmp_path / "shot.usda"
    stage = create_stage(out, root_prim="/Shot/x")
    prim = add_payload(stage, "/Shot/x/CubeLazy", asset_stage)
    # payload arc is authored on the prim spec (prepend list)
    spec = prim.GetPrimStack()[0]
    assert spec.hasPayloads is True
    assert "prepend payload = @" in stage.GetRootLayer().ExportToString()
    save(stage)


def test_add_sublayer(tmp_path):
    sub = tmp_path / "shared.usda"
    sub_stage = Usd.Stage.CreateNew(str(sub))
    sub_stage.GetRootLayer().Save()
    out = tmp_path / "shot.usda"
    stage = create_stage(out, root_prim="/Shot/x")
    add_sublayer(stage, sub)
    assert str(sub) in stage.GetRootLayer().subLayerPaths
