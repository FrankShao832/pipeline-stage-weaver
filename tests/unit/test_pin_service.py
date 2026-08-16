"""Unit tests for PinService (P2W3)."""

from __future__ import annotations

from stage_weaver.core.domain.assembly import AssetRef
from stage_weaver.core.domain.pin import PinRecord
from stage_weaver.core.services.pin_service import PinService


def _ref(name="cy_city_0010_comp", version=3, asset_id=1):
    return AssetRef(
        id=asset_id,
        name=name,
        asset_type="comp",
        file_path="/publish/mock/none.usd",
        version_num=version,
    )


def test_pin_creates_record():
    svc = PinService()
    rec = svc.pin("CyberPunk", "seq001_city", "cy_city_0010", _ref())
    assert isinstance(rec, PinRecord)
    assert rec.asset_name == "cy_city_0010_comp"
    assert rec.pinned_version == 3
    assert rec.status == "current"


def test_get_returns_none_when_never_pinned():
    svc = PinService()
    assert svc.get("CyberPunk", "seq001_city", "cy_city_0010", 1) is None


def test_pin_then_get_roundtrip():
    svc = PinService()
    ref = _ref(asset_id=42)
    svc.pin("CyberPunk", "seq001_city", "cy_city_0010", ref)
    got = svc.get("CyberPunk", "seq001_city", "cy_city_0010", 42)
    assert got is not None
    assert got.asset_id == 42
    assert got.pinned_version == 3


def test_re_pin_replaces_previous_version():
    svc = PinService()
    svc.pin("CyberPunk", "seq001_city", "cy_city_0010", _ref(version=3, asset_id=7))
    svc.pin("CyberPunk", "seq001_city", "cy_city_0010", _ref(version=4, asset_id=7))
    got = svc.get("CyberPunk", "seq001_city", "cy_city_0010", 7)
    assert got.pinned_version == 4


def test_list_for_shot_filters_by_shot():
    svc = PinService()
    svc.pin("CyberPunk", "seq001_city", "cy_city_0010", _ref(asset_id=1))
    svc.pin("CyberPunk", "seq001_city", "cy_city_0010", _ref(name="fx", asset_id=2))
    svc.pin("CyberPunk", "seq001_city", "cy_city_0020", _ref(asset_id=3))
    records = svc.list_for_shot("CyberPunk", "seq001_city", "cy_city_0010")
    assert [r.asset_id for r in records] == [1, 2]


def test_evaluate_current_vs_outdated():
    svc = PinService()
    current = PinRecord(
        show="CyberPunk", seq="seq001_city", shot="cy_city_0010",
        asset_id=1, asset_name="a", pinned_version=3,
    )
    outdated = PinRecord(
        show="CyberPunk", seq="seq001_city", shot="cy_city_0010",
        asset_id=1, asset_name="a", pinned_version=1,
    )
    assert svc.evaluate(current, latest_version=3) == "current"
    assert svc.evaluate(current, latest_version=4) == "outdated"
    assert svc.evaluate(outdated, latest_version=3) == "outdated"
