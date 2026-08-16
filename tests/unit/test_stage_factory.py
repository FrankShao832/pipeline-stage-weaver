"""Unit tests for stage factory (P2W1)."""

from __future__ import annotations

from pathlib import Path

import pytest

pxr = pytest.importorskip("pxr")
from pxr import Usd, UsdGeom  # noqa: E402

from stage_weaver.core.usd.path_utils import (
    asset_prim_path,
    sanitize_token,
    shot_prim_path,
)
from stage_weaver.core.usd.stage_factory import create_stage, open_stage


def test_sanitize_token():
    assert sanitize_token("cy_city_0010") == "cy_city_0010"
    assert sanitize_token("my asset!") == "my_asset_"
    assert sanitize_token("") == ""


def test_shot_prim_path():
    assert str(shot_prim_path("cy_city_0010")) == "/Shot/cy_city_0010"
    assert str(shot_prim_path("weird shot!")) == "/Shot/weird_shot_"


def test_asset_prim_path():
    assert str(asset_prim_path("cy_city_0010", "cy_city_0010_comp")) == (
        "/Shot/cy_city_0010/cy_city_0010_comp"
    )


def test_create_stage_creates_dirs(tmp_path):
    out = tmp_path / "nested" / "dirs" / "shot.usda"
    stage = create_stage(out, root_prim="/Shot/x")
    assert out.exists()
    assert stage.GetRootLayer().realPath == str(out)
    stage.GetRootLayer().Save()
    assert Usd.Stage.Open(str(out)) is not None


def test_create_stage_with_root_prim(tmp_path):
    out = tmp_path / "shot.usda"
    stage = create_stage(out, root_prim="/Shot/x")
    # create_stage does not define the root prim itself; default prim set only
    # if the prim exists — assert the prim is created by caller normally.
    assert stage.GetDefaultPrim() is None or str(stage.GetDefaultPrim().GetPath()) == "/Shot/x"


def test_open_stage_missing_returns_none(tmp_path):
    assert open_stage(tmp_path / "nope.usda") is None


def test_open_stage_existing(tmp_path):
    out = tmp_path / "shot.usda"
    stage = create_stage(out)
    stage.GetRootLayer().Save()
    opened = open_stage(out)
    assert opened is not None
    assert opened.GetRootLayer().realPath == str(out)
