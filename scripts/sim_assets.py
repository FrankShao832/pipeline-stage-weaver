#!/usr/bin/env python3
"""W4.1 sim_assets — 模拟资产生成器 + 样例场景（正式版，全资产）。

在 SIM_ROOT 下生成：
    {root}/{Show}/assets/{name}/v{n:03d}/{name}_v{n:03d}.usd    规范路径资产（canonical 兜底分支）
    {root}/publish/{show_lower}/{seq_slug}/v{n:03d}/...         旧格式兼容目录（DB file_path 结构）
    {root}/{Show}/{seq}/{shot}/{shot}.usda                      --scenes 预装配样例场景（真引擎）

资产清单来源（决策：DB 在线时用真库，与开发计划一致）：
    PostgresAssetCatalogReader（asset_manager DB，只 SELECT）→ 8 个真实资产
    DB 不可用 → MockAssetCatalogReader（内存树，同 8 资产结构）
    全不可用 → 内嵌 fallback 清单

用法：
    env/bin/python scripts/sim_assets.py --root /tmp/sw_sim
    env/bin/python scripts/sim_assets.py --root /tmp/sw_sim --no-scenes
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Iterable

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / "src"
for p in (SRC, REPO):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from pxr import Sdf, Usd, UsdGeom  # noqa: E402

from config.settings import get_settings  # noqa: E402
from stage_weaver.core.domain.assembly import AssemblySpec  # noqa: E402
from stage_weaver.core.services.assembly_service import AssemblyService  # noqa: E402
from stage_weaver.core.services.mock_data import MockAssetCatalogReader  # noqa: E402
from stage_weaver.core.usd.path_utils import asset_prim_path  # noqa: E402

# 几何映射：comp → Cube，lighting → Sphere，fx → Cylinder
_GEOM_BY_TYPE = {"comp": UsdGeom.Cube, "lighting": UsdGeom.Sphere, "fx": UsdGeom.Cylinder}
_COLOR_BY_TYPE = {
    "comp": (0.20, 0.55, 1.00),
    "lighting": (1.00, 0.82, 0.25),
    "fx": (0.95, 0.35, 0.90),
}
# 按部门错开摆位：三个引用 prim 都按 version 偏移会叠在一起，
# Solaris 视口里糊成一坨，看不出这是三个部门的资产。
_OFFSET_BY_TYPE = {
    "comp": (-2.0, 0.0, 0.0),
    "fx": (0.0, 0.0, 0.0),
    "lighting": (2.0, 0.0, 0.0),
}
_LOOK_VARIANTS = {"red": (0.95, 0.15, 0.15), "blue": (0.15, 0.35, 0.95), "green": (0.15, 0.85, 0.30)}

# 内嵌 fallback 清单（仅当 DB 与 Mock 都不可用时）: (show, seq, shot, name, type, max_version)
FALLBACK_ASSETS: list[tuple[str, str, str, str, str, int]] = [
    ("CyberPunk", "seq001_city", "cy_city_0010", "cy_city_0010_comp", "comp", 3),
    ("CyberPunk", "seq001_city", "cy_city_0010", "cy_city_0010_lighting", "lighting", 2),
    ("CyberPunk", "seq001_city", "cy_city_0010", "cy_city_0010_fx", "fx", 2),
    ("CyberPunk", "seq001_city", "cy_city_0020", "cy_city_0020_comp", "comp", 2),
    ("CyberPunk", "seq001_city", "cy_city_0020", "cy_city_0020_lighting", "lighting", 1),
]


def _seq_slug(shot_name: str) -> str:
    """旧格式目录 slug：cy_city_0010 → city，cy_int_0010 → int，dl_for_0010 → for。"""
    parts = shot_name.split("_")
    return parts[1] if len(parts) >= 2 else shot_name


def _show_code(show: str) -> str:
    """DB file_path 里的 show 小写名：CyberPunk → cyberpunk，DragonLand → dragonland。"""
    return show.lower()


# ── 清单收集 ────────────────────────────────────────────────

def _collect_from_mock() -> list[tuple[str, str, str, str, str, int]]:
    """从 MockAssetCatalogReader 的内存树收集 (show, seq, shot, name, type, max_version)。"""
    reader = MockAssetCatalogReader()
    out: list[tuple[str, str, str, str, str, int]] = []
    for show in reader.list_shows():
        show_name = show["name"]
        for seq in reader.list_sequences(show_name):
            seq_name = seq["name"]
            for shot in reader.list_shots(show_name, seq_name):
                refs = reader.list_assets_by_shot(show_name, seq_name, shot["name"])
                for ref in refs:
                    out.append((show_name, seq_name, shot["name"], ref.name, ref.department, ref.version_num))
    return out


def _collect_from_db() -> list[tuple[str, str, str, str, str, int]] | None:
    """从 asset_manager 真库收集（只 SELECT）。DB 不可用返回 None。"""
    try:
        from sqlalchemy import func, select

        from stage_weaver.dal.asset_reader import PostgresAssetCatalogReader
        from stage_weaver.dal.database import connect

        reader = PostgresAssetCatalogReader()
        with connect() as conn:
            stmt = (
                select(
                    reader._shows.c.name.label("show_name"),
                    reader._sequences.c.name.label("seq_name"),
                    reader._shots.c.name.label("shot_name"),
                    reader._assets.c.name.label("asset_name"),
                    reader._assets.c.department.label("department"),
                    func.max(reader._versions.c.version_num).label("max_ver"),
                )
                .join(reader._sequences, reader._sequences.c.show_id == reader._shows.c.id)
                .join(reader._shots, reader._shots.c.sequence_id == reader._sequences.c.id)
                .join(reader._assets, reader._assets.c.shot_id == reader._shots.c.id)
                .join(reader._versions, reader._versions.c.asset_id == reader._assets.c.id)
                .group_by(
                    reader._shows.c.name,
                    reader._sequences.c.name,
                    reader._shots.c.name,
                    reader._assets.c.name,
                    reader._assets.c.department,
                )
                .order_by(reader._shows.c.name, reader._assets.c.name)
            )
            rows = [r._mapping for r in conn.execute(stmt)]
        return [
            (r["show_name"], r["seq_name"], r["shot_name"], r["asset_name"], r["department"], r["max_ver"])
            for r in rows
        ]
    except Exception:
        return None


def collect_assets() -> list[tuple[str, str, str, str, str, int]]:
    """资产清单：真库优先 → Mock → fallback。"""
    db_rows = _collect_from_db()
    if db_rows:
        print(f"[assets] 清单来源：asset_manager DB（{len(db_rows)} 资产）")
        return db_rows
    mock_rows = _collect_from_mock()
    if mock_rows:
        print(f"[assets] 清单来源：MockAssetCatalogReader（{len(mock_rows)} 资产）")
        return mock_rows
    print(f"[assets] 清单来源：fallback（{len(FALLBACK_ASSETS)} 资产）")
    return FALLBACK_ASSETS


# ── USD 生成 ────────────────────────────────────────────────

def _add_variant_look(stage: Usd.Stage, prim: Usd.Prim) -> None:
    """给资产 prim 挂 variantSet 'look'（red/blue/green），变体内设 displayColor。"""
    vsets = prim.GetVariantSets()
    vs = vsets.AddVariantSet("look")
    for name, color in _LOOK_VARIANTS.items():
        vs.AddVariant(name)
        vs.SetVariantSelection(name)
        with vs.GetVariantEditContext():
            pv = UsdGeom.PrimvarsAPI(prim).CreatePrimvar(
                "displayColor", Sdf.ValueTypeNames.Color3fArray
            )
            pv.Set([color])
    # 显式选一个默认变体（blue）：文件一打开就有颜色，切到 red 必然可见变化。
    vs.SetVariantSelection("blue")


def make_asset_file(root: Path, show: str, name: str, asset_type: str, version: int) -> Path:
    """生成单个规范资产文件（canonical 路径），返回文件路径。"""
    out = root / show / "assets" / name / f"v{version:03d}" / f"{name}_v{version:03d}.usd"
    out.parent.mkdir(parents=True, exist_ok=True)

    stage = Usd.Stage.CreateNew(str(out))
    geom_cls = _GEOM_BY_TYPE.get(asset_type, UsdGeom.Cube)
    schema = geom_cls.Define(stage, f"/{name}")
    prim = schema.GetPrim()
    stage.SetDefaultPrim(prim)  # 引用通过 <defaultPrim> 解析
    dx, dy, dz = _OFFSET_BY_TYPE.get(asset_type, (0.0, 0.0, 0.0))
    schema.AddTranslateOp().Set((dx, dy, dz + float(version) * 0.5))

    # 只有没有 variantSet 的资产才写 prim 级基础色：本地意见强于变体，
    # comp/fx 若也写在这里，切 look 颜色不会变（2026-11-23 实测）。
    if asset_type == "lighting":
        base_color = _COLOR_BY_TYPE.get(asset_type, (0.6, 0.6, 0.6))
        pv = UsdGeom.PrimvarsAPI(prim).CreatePrimvar(
            "displayColor", Sdf.ValueTypeNames.Color3fArray
        )
        pv.Set([base_color])

    # comp/fx 带 variantSet 'look' —— 颜色只存在于变体分支里
    if asset_type != "lighting":
        _add_variant_look(stage, prim)

    stage.GetRootLayer().Save()
    return out


def make_legacy_file(root: Path, show: str, shot_name: str, name: str, version: int) -> Path:
    """生成旧格式兼容文件（DB file_path 目录结构）：{root}/publish/{show}/{slug}/v{n:03d}/..."""
    out = root / "publish" / _show_code(show) / _seq_slug(shot_name) / f"v{version:03d}" / f"{name}_v{version:03d}.usd"
    out.parent.mkdir(parents=True, exist_ok=True)

    stage = Usd.Stage.CreateNew(str(out))
    schema = UsdGeom.Xform.Define(stage, f"/{name}")
    stage.SetDefaultPrim(schema.GetPrim())  # 引用通过 <defaultPrim> 解析
    schema.AddTranslateOp().Set((0.0, 0.0, 0.0))
    stage.GetRootLayer().Save()
    return out


def generate_assets(root: Path, rows: Iterable[tuple[str, str, str, str, str, int]]) -> list[Path]:
    """生成全部规范资产 + 旧格式兼容文件，返回规范资产文件列表。"""
    files: list[Path] = []
    legacy: list[Path] = []
    for show, _seq, shot, name, asset_type, max_ver in rows:
        n_versions = max(1, max_ver)
        for version in range(1, n_versions + 1):
            files.append(make_asset_file(root, show, name, asset_type, version))
            legacy.append(make_legacy_file(root, show, shot, name, version))
    print(f"[gen] 规范资产 {len(files)} 文件，旧格式兼容 {len(legacy)} 文件")
    return files


# ── 场景预装配 ──────────────────────────────────────────────

def assemble_scenes(root: Path, rows: list[tuple[str, str, str, str, str, int]]) -> list[Path]:
    """用真引擎对每个有资产的 shot 预装配样例场景。返回场景文件列表。"""
    scenes: list[Path] = []
    by_shot: dict[tuple[str, str, str], None] = {}
    for show, seq, shot, *_ in rows:
        by_shot.setdefault((show, seq, shot), None)

    # DB 在线 → 真库 reader 装配（file_path 为旧格式绝对路径，磁盘不存在 → canonical 兜底命中）
    db_reader = None
    try:
        from stage_weaver.dal.asset_reader import PostgresAssetCatalogReader

        db_reader = PostgresAssetCatalogReader()
    except Exception:
        db_reader = None
    reader = db_reader if db_reader is not None else MockAssetCatalogReader()
    engine = AssemblyService(reader, publish_root=root)

    for show, seq, shot in by_shot:
        spec = AssemblySpec(show=show, seq=seq, shot=shot, rule="latest")
        result = engine.assemble(spec)
        status = "✅" if result.success else "❌"
        print(f"[scene] {show}/{seq}/{shot} {status} {result.summary()}")
        if result.output_path:
            scenes.append(result.output_path)
    return scenes


# ── 自检 ────────────────────────────────────────────────────

def self_check(root: Path, asset_files: list[Path], scene_files: list[Path]) -> None:
    """验证：资产/场景文件可 Usd.Stage.Open；场景引用 prim 类型来自资产（规则 #1）。"""
    ok = 0
    for f in asset_files:
        stage = Usd.Stage.Open(str(f))
        assert stage is not None, f"asset open failed: {f}"
        prims = [p for p in stage.Traverse()]
        assert prims, f"asset has no prims: {f}"
        assert prims[0].GetTypeName() in {"Cube", "Sphere", "Cylinder", "Xform"}, \
            f"unexpected asset type {prims[0].GetTypeName()}: {f}"
        ok += 1
    print(f"[check] 资产 {ok}/{len(asset_files)} 可 Open，类型正确")

    for f in scene_files:
        stage = Usd.Stage.Open(str(f))
        assert stage is not None, f"scene open failed: {f}"
        # 规则 #1：引用 prim 的类型必须从被引用资产解析（非空且属于几何类型）
        typed = 0
        for p in stage.Traverse():
            if p.GetPath().IsPrimPath() and p.HasAuthoredReferences():
                assert p.GetTypeName() in {"Cube", "Sphere", "Cylinder"}, \
                    f"rule#1 violated at {p.GetPath()}: type={p.GetTypeName()}"
                typed += 1
        assert typed > 0, f"scene has no referenced prims: {f}"
        print(f"[check] 场景 {f.name} 可 Open，{typed} 个引用 prim 类型正确（规则 #1 ✅）")


def main() -> None:
    ap = argparse.ArgumentParser(description="W4.1 sim asset generator + sample scenes")
    ap.add_argument("--root", type=Path, default=None, help="生成根（默认 settings.sim_root）")
    ap.add_argument("--no-scenes", action="store_true", help="跳过场景预装配")
    ap.add_argument(
        "--shows",
        nargs="*",
        default=["CyberPunk", "DragonLand"],
        help="仅生成这些 show 的模拟资产（默认演示 shows；RainPool 等真实项目不入 sim 数据）",
    )
    args = ap.parse_args()

    root = args.root or get_settings().sim_root
    root = root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    print(f"[sim] root = {root}")

    # DB 在线时清单以真库为准，但只保留演示 shows —— RainPool 是活跃真实
    # 项目（发布文件指向真实发布根，可能无 defaultPrim），不属于 sim 实验数据。
    rows = [r for r in collect_assets() if r[0] in set(args.shows)]
    print(f"[sim] 资产范围: {len(rows)} 个（{', '.join(sorted(set(r[0] for r in rows)))}）")

    asset_files = generate_assets(root, rows)
    scene_files = assemble_scenes(root, rows) if not args.no_scenes else []
    self_check(root, asset_files, scene_files)
    print(f"[done] 资产 {len(asset_files)} 文件 + 场景 {len(scene_files)} 个 → {root}")


if __name__ == "__main__":
    main()
