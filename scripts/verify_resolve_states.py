#!/usr/bin/env python3
"""W4.2 — resolve_asset_path 三态真实验证（在真实 sim_output 数据上）。

分支 1: file_path（DB legacy 绝对路径）存在            → source="db"
分支 2: file_path 不存在，canonical {root}/{Show}/assets/... 存在 → source="canonical"
分支 3: 两者都不存在                                    → source="missing"

用法：
    env/bin/python scripts/verify_resolve_states.py
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / "src"
for p in (SRC, REPO):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from stage_weaver.core.domain.assembly import AssetRef
from stage_weaver.core.pipeline.paths import resolve_asset_path

SIM_ROOT = REPO / "scripts" / "sim_output"
# 真实存在的 legacy 文件（DB file_path 结构，W4.1 生成）
LEGACY_REAL = SIM_ROOT / "publish" / "cyberpunk" / "city" / "v001" / "cy_city_0010_comp_v001.usd"
# 模拟 DB seed 的绝对路径（/publish/cyberpunk/... 不存在于磁盘）
DB_STALE = Path("/publish/cyberpunk/city/v003/cy_city_0010_comp_v003.usd")
GHOST = Path("/publish/cyberpunk/city/v001/cy_city_0010_ghost.usd")


def main() -> int:
    fails = []

    # ── 分支 1：legacy/db 路径真实存在 → "db" ──────────────────────────────
    ref = AssetRef(id=1, name="cy_city_0010_comp", asset_type="comp",
                   file_path=str(LEGACY_REAL), version_num=1)
    r1 = resolve_asset_path(ref, "CyberPunk", publish_root=SIM_ROOT)
    print(f"[1] db branch       → source={r1.source!r} path={r1.path.relative_to(SIM_ROOT)}")
    if not (r1.source == "db" and r1.exists):
        fails.append("branch1")

    # ── 分支 2：DB 路径不存在（seed 绝对路径），canonical 存在 → "canonical" ──
    ref = AssetRef(id=1, name="cy_city_0010_comp", asset_type="comp",
                   file_path=str(DB_STALE), version_num=3)
    r2 = resolve_asset_path(ref, "CyberPunk", publish_root=SIM_ROOT)
    canon = SIM_ROOT / "CyberPunk" / "assets" / "cy_city_0010_comp" / "v003" / "cy_city_0010_comp_v003.usd"
    print(f"[2] canonical branch → source={r2.source!r} path={r2.path.relative_to(SIM_ROOT)}")
    if not (r2.source == "canonical" and r2.path == canon and r2.exists):
        fails.append("branch2")

    # ── 分支 3：两者都不存在 → "missing"（记录不致命）───────────────────────
    ref = AssetRef(id=1, name="cy_city_0010_ghost", asset_type="fx",
                   file_path=str(GHOST), version_num=1)
    r3 = resolve_asset_path(ref, "CyberPunk", publish_root=SIM_ROOT)
    print(f"[3] missing branch  → source={r3.source!r} exists={r3.exists}")
    print(f"    message={r3.message}")
    if not (r3.source == "missing" and not r3.exists):
        fails.append("branch3")

    if fails:
        print(f"\nFAIL: branches {fails}")
        return 1
    print("\nOK: resolve_asset_path 三态全部符合预期")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
