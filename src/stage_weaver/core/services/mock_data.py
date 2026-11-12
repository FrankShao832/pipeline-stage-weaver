"""Mock catalog + assembly backend for StageWeaver UI (P1).

Provides:
- AssetCatalogReader protocol (formalized in dal/asset_reader.py at P3)
- MockAssetCatalogReader — data shaped exactly like the real DB
  (3 shows / 37 shots / 8 assets / 16 versions, frame ranges as of 2026-08-16)
- MockAssemblyService — simulated assembly result for the ActionBar wiring

The UI never knows whether it talks to Mock or PostgreSQL (dependency injection).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from stage_weaver.core.domain.assembly import (
    AssetRef,
    AssemblyResult,
    AssemblySpec,
)


class AssetCatalogReader(Protocol):
    """Read-only view over the asset catalog (Asset Manager DB).

    Formalized in dal/asset_reader.py at P3; Mock mirrors the same shape.
    """

    def list_shows(self) -> list[dict]: ...
    def list_sequences(self, show: str) -> list[dict]: ...
    def list_shots(self, show: str, seq: str) -> list[dict]: ...
    def list_assets(self, shot_id: int) -> list[AssetRef]: ...
    def list_assets_by_shot(self, show: str, seq: str, shot_code: str) -> list[AssetRef]: ...
    def get_latest_version(self, asset_id: int) -> int: ...
    def get_shot_by_code(self, show: str, seq: str, shot_code: str) -> dict | None: ...
    def check_schema_compat(self) -> tuple[bool, str]: ...


# ── Mock data (aligned to real asset_manager DB, 2026-08-16) ────────────
# assets 元组: (name, type, current_version)；current 与 latest 不一致 → outdated 徽标演示

# 各资产最新版本覆盖表（默认 latest == current）
LATEST_VERSIONS: dict[str, int] = {
    "cy_city_0020_lighting": 2,  # current=1 < latest=2 → outdated
}

SHOWS: dict[str, dict] = {
    "CyberPunk": {
        "code": "cy",
        "sequences": {
            "seq001_city": {
                "shots": {f"cy_city_{i:04d}": (1001, 1100) for i in range(10, 100, 10)},
                "assets": {
                    "cy_city_0010": [
                        ("cy_city_0010_comp", "comp", 3),
                        ("cy_city_0010_lighting", "lighting", 2),
                        ("cy_city_0010_fx", "fx", 2),
                    ],
                    "cy_city_0020": [
                        ("cy_city_0020_comp", "comp", 2),
                        # outdated 示例：latest=2，本清单 v1（UI 徽标演示 outdated 黄标）
                        ("cy_city_0020_lighting", "lighting", 1),
                    ],
                },
            },
            "seq002_interior": {
                "shots": {f"cy_int_{i:04d}": (1101, 1200) for i in range(10, 70, 10)},
                "assets": {
                    "cy_int_0010": [
                        ("cy_int_0010_comp", "comp", 2),
                        ("cy_int_0010_lighting", "lighting", 1),
                    ],
                },
            },
            "seq003_chase": {
                "shots": {f"cy_chase_{i:04d}": (1201, 1300) for i in range(10, 60, 10)},
                "assets": {},
            },
        },
    },
    "DragonLand": {
        "code": "dl",
        "sequences": {
            "seq001_forest": {
                "shots": {f"dl_for_{i:04d}": (1001, 1100) for i in range(10, 50, 10)},
                "assets": {
                    "dl_for_0010": [
                        ("dl_for_0010_comp", "comp", 3),
                    ],
                },
            },
            "seq002_castle": {
                "shots": {f"dl_castle_{i:04d}": (1101, 1200) for i in range(10, 60, 10)},
                "assets": {},
            },
        },
    },
    "SpaceOdyssey": {
        "code": "so",
        "sequences": {
            "seq001_launch": {
                "shots": {f"so_launch_{i:04d}": (1001, 1100) for i in range(10, 30, 10)},
                "assets": {},
            },
            "seq002_voyage": {
                "shots": {f"so_voyage_{i:04d}": (1001, 1100) for i in range(10, 70, 10)},
                "assets": {},
            },
        },
    },
}


class MockAssetCatalogReader:
    """In-memory catalog reader shaped like the real DB."""

    def __init__(self) -> None:
        self._shows = SHOWS
        self._asset_ids: dict[tuple[str, str], int] = {}  # (shot, name) -> id
        self._shot_ids: dict[tuple[str, str, str], int] = {}  # (show, seq, shot) -> id
        self._shot_id_seq = 5000
        self._id_counter = 1000

    # ── Catalog lookups ─────────────────────────────────────

    def list_shows(self) -> list[dict]:
        return [
            {"name": name, "code": data["code"]} for name, data in self._shows.items()
        ]

    def list_sequences(self, show: str) -> list[dict]:
        show_data = self._shows.get(show, {})
        return [{"name": seq} for seq in show_data.get("sequences", {})]

    def list_shots(self, show: str, seq: str) -> list[dict]:
        seq_data = self._shows.get(show, {}).get("sequences", {}).get(seq, {})
        return [
            {"name": name, "code": name.split("_")[-1], "frame_start": fr[0], "frame_end": fr[1]}
            for name, fr in sorted(seq_data.get("shots", {}).items())
        ]

    def list_assets(self, shot_id: int) -> list[AssetRef]:
        """Return AssetRefs for a shot (mock: derive from shot name)."""
        # Map shot_id -> shot code via a lightweight scan of the mock tree.
        shot_code = self._shot_code_by_id(shot_id)
        if shot_code is None:
            return []
        for show_data in self._shows.values():
            for seq_data in show_data["sequences"].values():
                if shot_code in seq_data.get("assets", {}):
                    return self._assets_for(shot_code, seq_data, shot_id)
        return []

    def list_assets_by_shot(self, show: str, seq: str, shot_code: str) -> list[AssetRef]:
        """Return AssetRefs for a shot identified by show/seq/shot code."""
        seq_data = self._shows.get(show, {}).get("sequences", {}).get(seq, {})
        assets = seq_data.get("assets", {})
        if shot_code not in assets:
            return []
        shot_id = self._ensure_shot_id(show, seq, shot_code)
        return self._assets_for(shot_code, seq_data, shot_id)

    def _assets_for(self, shot_code: str, seq_data: dict, shot_id: int) -> list[AssetRef]:
        refs = []
        for name, atype, nvers in seq_data.get("assets", {}).get(shot_code, []):
            refs.append(
                AssetRef(
                    id=self._ensure_asset_id(shot_code, name),
                    name=name,
                    department=atype,
                    file_path=f"/publish/mock/{name}/v{nvers:03d}/{name}_v{nvers:03d}.usd",
                    version_num=nvers,
                    shot_id=shot_id,
                )
            )
        return refs

    def get_latest_version(self, asset_id: int) -> int:
        for (shot_code, name), aid in self._asset_ids.items():
            if aid == asset_id:
                for show_data in self._shows.values():
                    for seq_data in show_data["sequences"].values():
                        for sname, assets in seq_data.get("assets", {}).items():
                            if sname == shot_code:
                                for aname, _, nvers in assets:
                                    if aname == name:
                                        return LATEST_VERSIONS.get(name, nvers)
        return 1

    def get_shot_by_code(self, show: str, seq: str, shot_code: str) -> dict | None:
        seq_data = self._shows.get(show, {}).get("sequences", {}).get(seq, {})
        shots = seq_data.get("shots", {})
        if shot_code in shots:
            fr = shots[shot_code]
            return {"name": shot_code, "code": shot_code.split("_")[-1],
                    "frame_start": fr[0], "frame_end": fr[1]}
        return None

    def check_schema_compat(self) -> tuple[bool, str]:
        return True, "mock catalog (no real schema check)"

    # ── Internals ───────────────────────────────────────────

    def _ensure_asset_id(self, shot_code: str, name: str) -> int:
        key = (shot_code, name)
        if key not in self._asset_ids:
            self._asset_ids[key] = self._id_counter
            self._id_counter += 1
        return self._asset_ids[key]

    def _ensure_shot_id(self, show: str, seq: str, shot_code: str) -> int:
        key = (show, seq, shot_code)
        if key not in self._shot_ids:
            self._shot_ids[key] = self._shot_id_seq
            self._shot_id_seq += 1
        return self._shot_ids[key]

    def _shot_code_by_id(self, shot_id: int) -> str | None:
        for (shot_code, _name), aid in self._asset_ids.items():
            if aid == shot_id:
                return shot_code
        return None


@dataclass
class MockAssemblyService:
    """Simulated assembly backend for P1 UI wiring (replaced by real engine at P2)."""

    def assemble(self, spec: AssemblySpec) -> AssemblyResult:
        result = AssemblyResult(spec=spec, success=True, message="mock assembly")
        # Simulate: a few known shots succeed with all refs; unknown → empty success.
        reader = MockAssetCatalogReader()
        shot = reader.get_shot_by_code(spec.show, spec.seq, spec.shot)
        if shot:
            result.output_path = (
                f"/mock/publish/{spec.show}/{spec.seq}/{spec.shot}/{spec.shot}.usda"
            )
        else:
            result.output_path = (
                f"/mock/publish/{spec.show}/{spec.seq}/{spec.shot}/{spec.shot}.usda"
            )
            result.message = "shot not found (mock returns empty stage)"
        return result
