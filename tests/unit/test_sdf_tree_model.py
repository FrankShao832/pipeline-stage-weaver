"""Unit tests for SdfTreeModel (P1W3) — temporary usda → row assertions."""

from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

pxr = pytest.importorskip("pxr")
from pxr import Sdf, Usd, UsdGeom  # noqa: E402

from stage_weaver.ui.models.sdf_tree_model import SdfTreeModel  # noqa: E402


@pytest.fixture
def simple_stage(tmp_path: Path):
    """A stage with: /Shot_root (Xform), /Shot_root/geo (Cube)."""
    usda = tmp_path / "simple.usda"
    stage = Usd.Stage.CreateNew(str(usda))
    root = UsdGeom.Xform.Define(stage, "/Shot_root")
    cube = UsdGeom.Cube.Define(stage, "/Shot_root/geo")
    stage.GetRootLayer().Save()
    return stage


def test_empty_model_no_stage():
    model = SdfTreeModel()
    assert model.has_stage() is False
    assert model.rowCount() == 0


def test_set_stage_populates(simple_stage):
    model = SdfTreeModel()
    model.set_stage(simple_stage)
    assert model.has_stage() is True
    # pseudo root has one child: Shot_root
    assert model.rowCount() == 1
    child = model.index(0, 0)
    assert model.data(child) == "Shot_root"
    # Shot_root has one child: geo
    assert model.rowCount(child) == 1
    grand = model.index(0, 0, child)
    assert model.data(grand) == "geo"


def test_set_stage_none_clears(simple_stage):
    model = SdfTreeModel()
    model.set_stage(simple_stage)
    model.set_stage(None)
    assert model.has_stage() is False
    assert model.rowCount() == 0


def test_prim_at(simple_stage):
    model = SdfTreeModel()
    model.set_stage(simple_stage)
    child = model.index(0, 0)
    prim = model.prim_at(child)
    assert prim is not None
    assert prim.GetName() == "Shot_root"
    assert model.prim_at(model.index(0, 0)) is not None


# ── v2.1: file row instead of /Shot/<shot> scaffolding ─────────


def _assembled_stage(tmp_path: Path, default_prim: str | None):
    """A shot artifact shaped like the real thing: /Shot/<shot>/{3 assets}."""
    usda = tmp_path / "shot_0010.usda"
    stage = Usd.Stage.CreateNew(str(usda))
    stage.DefinePrim("/Shot/shot_0010")  # typeless, like the real writer
    UsdGeom.Cube.Define(stage, "/Shot/shot_0010/shot_0010_comp")
    UsdGeom.Sphere.Define(stage, "/Shot/shot_0010/shot_0010_lighting")
    UsdGeom.Cylinder.Define(stage, "/Shot/shot_0010/shot_0010_fx")
    if default_prim:
        stage.GetRootLayer().defaultPrim = default_prim
    stage.GetRootLayer().Save()
    return stage


def test_default_prim_collapses_scaffolding_to_file_row(tmp_path: Path):
    """defaultPrim anchors the tree → one `<file>.usda` row + content prims."""
    model = SdfTreeModel()
    model.set_stage(_assembled_stage(tmp_path, "Shot"))
    assert model.rowCount() == 1
    file_row = model.index(0, 0)
    assert model.data(file_row) == "shot_0010.usda"
    # `Shot` and the shot prim were both scaffolding: only geometry remains.
    assert model.rowCount(file_row) == 3
    names = [model.data(model.index(row, 0, file_row)) for row in range(3)]
    assert names == ["shot_0010_comp", "shot_0010_lighting", "shot_0010_fx"]
    # Composed type column still resolves through the references.
    assert model.data(model.index(0, 1, file_row)) == "Cube"


def test_collapsed_file_row_path_lookup_stays_correct(tmp_path: Path):
    """Hidden wrapper prims must not corrupt prim_at paths (v2.1 regression)."""
    model = SdfTreeModel()
    model.set_stage(_assembled_stage(tmp_path, "Shot"))
    file_row = model.index(0, 0)
    assert model.prim_at(file_row).GetPath().pathString == "/Shot/shot_0010"
    comp = model.index(0, 0, file_row)
    assert model.prim_at(comp).GetPath().pathString == "/Shot/shot_0010/shot_0010_comp"
    # child → parent navigation still resolves through the collapsed row
    assert model.parent(comp) == file_row
    assert not model.parent(file_row).isValid()


def test_single_leaf_child_is_never_skipped(tmp_path: Path):
    """A lone leaf child is real content — descending past it would hide it."""
    usda = tmp_path / "plain.usda"
    stage = Usd.Stage.CreateNew(str(usda))
    UsdGeom.Xform.Define(stage, "/root")
    UsdGeom.Cube.Define(stage, "/root/geo")
    stage.GetRootLayer().defaultPrim = "root"
    stage.GetRootLayer().Save()

    model = SdfTreeModel()
    model.set_stage(stage)
    root_row = model.index(0, 0)
    assert model.data(root_row) == "plain.usda"
    assert model.data(model.index(0, 0, root_row)) == "geo"
    assert model.prim_at(root_row).GetPath().pathString == "/root"
