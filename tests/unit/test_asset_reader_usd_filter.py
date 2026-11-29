"""The catalog reader may only offer USD publishes as references (2026-11-28).

An asset stream mixes artifact types: ``re_test_001_fx`` held
``fx/script/v004/*.hip`` as its newest row and ``fx/cache/v003/*.usd`` one row
below. Taking ``max(version_num)`` handed the assembler a ``.hip`` to write into
a USD reference — a failure that only surfaces when the stage is opened.

These tests pin the rule without a database.
"""

from __future__ import annotations

from collections import namedtuple

import pytest

from stage_weaver.core.domain.assembly import AssetRef
from stage_weaver.core.pipeline.paths import resolve_asset_path
from stage_weaver.dal.asset_reader import (
    is_usd_path,
    pick_latest_usd,
    pick_reference,
)

Row = namedtuple("Row", "version_num file_path")


def test_newest_usd_wins_over_a_newer_hip():
    rows = [
        Row(7, "/pub/fx/script/v004/re_test_001_v004.hip"),
        Row(6, "/pub/fx/cache/v003/re_test_001_fx.usd"),
        Row(1, "/pub/fx/cache/v001/re_test_001_fx.usda"),
    ]
    assert pick_latest_usd(rows) == (6, "/pub/fx/cache/v003/re_test_001_fx.usd")


def test_hip_only_stream_reports_missing():
    rows = [Row(2, "/pub/fx/script/v002/shot_v002.hip")]
    assert pick_latest_usd(rows) is None


def test_empty_stream_reports_missing():
    assert pick_latest_usd([]) is None


def test_all_usd_flavours_count():
    rows = [
        Row(1, "/pub/a.usdc"),
        Row(2, "/pub/a.USDZ"),
        Row(3, "/pub/a.ma"),
    ]
    assert pick_latest_usd(rows) == (2, "/pub/a.USDZ")


def test_order_of_input_does_not_matter():
    rows = [Row(1, "/pub/a.usd"), Row(9, "/pub/b.usd")]
    assert pick_latest_usd(rows) == (9, "/pub/b.usd")


def test_dict_rows_are_accepted():
    rows = [{"version_num": 4, "file_path": "/pub/x.usda"}]
    assert pick_latest_usd(rows) == (4, "/pub/x.usda")


def test_none_version_and_none_path_are_survivable():
    rows = [Row(None, None), Row(3, "/pub/y.usd")]
    assert pick_latest_usd(rows) == (3, "/pub/y.usd")


@pytest.mark.parametrize(
    "path, expected",
    [
        ("/pub/x.usd", True),
        ("/pub/x.USDA", True),
        ("/pub/x.usdc", True),
        ("/pub/x.usdz", True),
        ("/pub/x.hip", False),
        ("/pub/x.ma", False),
        ("/pub/x", False),
        ("", False),
        (None, False),
    ],
)
def test_is_usd_path(path, expected):
    assert is_usd_path(path) is expected


def test_reference_keeps_stream_version_when_no_usd_exists():
    """A .nk-only comp stream: version is still meaningful, path is empty."""
    rows = [
        Row(2, "/pub/comp/script/v002/x_v002.nk"),
        Row(3, "/pub/comp/script/v003/x_v003.nk"),
    ]
    assert pick_reference(rows) == (3, "")


def test_reference_prefers_newest_usd_over_newer_scene():
    rows = [
        Row(8, "/pub/fx/script/v005/rehearsal_v005.hip"),
        Row(7, "/pub/fx/cache/v003/re_test_001_fx_v003.usd"),
    ]
    assert pick_reference(rows) == (7, "/pub/fx/cache/v003/re_test_001_fx_v003.usd")


def test_reference_of_empty_stream():
    assert pick_reference([]) == (0, "")


def test_resolve_asset_path_treats_empty_path_as_missing(tmp_path):
    """Path("") is "." and exists — an empty ref must not resolve as db."""
    ref = AssetRef(id=1, name="nope", department="comp", file_path="",
                   version_num=3, shot_id=1)
    rp = resolve_asset_path(ref, "CyberPunk", "seq001", "shot001", tmp_path)
    assert rp.source == "missing"
