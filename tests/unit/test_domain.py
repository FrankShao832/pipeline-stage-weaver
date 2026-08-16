"""Unit tests for core/domain objects (P1W1)."""

from __future__ import annotations

from stage_weaver.core.domain.assembly import (
    AssetRef,
    AssemblyResult,
    AssemblySpec,
)
from stage_weaver.core.domain.pin import PinRecord


def _ref(name: str = "cy_city_0010_comp", version: int = 3) -> AssetRef:
    return AssetRef(
        id=1,
        name=name,
        asset_type="comp",
        file_path=f"/mock/publish/{name}/v{version:03d}/{name}_v{version:03d}.usd",
        version_num=version,
    )


def test_asset_ref_fields():
    ref = _ref()
    assert ref.name == "cy_city_0010_comp"
    assert ref.asset_type == "comp"
    assert ref.version_num == 3
    assert ref.exists_on_disk is False  # mock path does not exist


def test_assembly_spec_defaults():
    spec = AssemblySpec(show="CyberPunk", seq="seq001_city", shot="cy_city_0010")
    assert spec.rule == "latest"


def test_assembly_result_summary_success():
    spec = AssemblySpec(show="CyberPunk", seq="seq001_city", shot="cy_city_0010")
    result = AssemblyResult(spec=spec, output_path="/tmp/x.usda", success=True)
    assert "OK 0 refs" in result.summary()
    assert "/tmp/x.usda" in result.summary()


def test_assembly_result_summary_failure():
    spec = AssemblySpec(show="CyberPunk", seq="seq001_city", shot="cy_city_0010")
    result = AssemblyResult(spec=spec, success=False, message="boom")
    assert "FAILED: boom" in result.summary()


def test_pin_record_outdated():
    pin = PinRecord(
        show="CyberPunk", seq="seq001_city", shot="cy_city_0010",
        asset_id=1, asset_name="x", pinned_version=2,
    )
    assert pin.is_outdated(3) is True
    assert pin.is_outdated(2) is False
