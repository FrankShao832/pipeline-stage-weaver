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
