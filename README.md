# 织景 StageWeaver

> **Shot assembly console** — assembles `shot.usda` from the Asset Manager database catalog, weaving scattered, versioned assets into one coherent USD stage.
>
> **镜头装配控制台** —— 从 Asset Manager 数据库资产清单自动组装 `shot.usda`，把散落的、带版本的资产经纬交织成一张完整的 USD stage。

**A version-correctness console, not a DCC panel.** Primary users: Layout & Lighting artists. The TD curates assembly rules, version conflicts, and batch updates.

**是版本正确性控制台，不是 DCC 面板。** 主用户：Layout + Lighting 艺术家；TD 管家维护装配规则 / 版本冲突 / 批量更新。

**Status / 状态：v2.2.0** — GUI console + headless CLI dual entry, released 2026-12-11.
GUI 装配控制台 + 无头 CLI 双入口，2026-12-11 定版。

## 快速开始 / Quick Start

```bash
# Environment (already built): project-local conda env, Python 3.11 + usd-core 26.8
# 环境（已建）：项目内 conda env，Python 3.11 + usd-core 26.8
# The repo does not ship env/ — rebuild from environment.yml
# 本仓不附带 env/，重建见 environment.yml
cd <project root>   # e.g. /Volumes/Development/tools/usd/stage_weaver

# Install (development mode) / 安装（开发模式）
./env/bin/python -m pip install -e .

# GUI: assembly console (PathBar + three panes + action bar)
# GUI 装配控制台：顶栏 PathBar + 三分栏 + 操作栏
./env/bin/stage-weaver

# Headless CLI (farm / CI / batch) — driven by the real database
# 无头 CLI（农场 / CI / 批量）—— 真实库驱动
./env/bin/stage-weaver assemble --show CyberPunk --seq seq001_city --shot cy_city_0010
./env/bin/stage-weaver history --show CyberPunk
./env/bin/stage-weaver pin --list --show CyberPunk
```

> The entry-point shebangs record the interpreter path at env creation time. After moving the repo on disk, use `./env/bin/python -m pip` / `python -m stage_weaver.main` instead; to rebuild, `conda env create -p ./env -f environment.yml`, then reinstall editable.
>
> entry point 脚本的 shebang 写死建 env 时的路径。磁盘改名后请改用 `./env/bin/python -m pip` / `python -m stage_weaver.main` 等价入口；conda 重建请 `conda env create -p ./env -f environment.yml` 后重装 editable。

## 装配产物语义 / What the Artifact Is

| 层 / Layer | 保存方式 / Storage | 说明 / Notes |
|:---|:---|:---|
| 几何缓存 / geometry caches (fx/cache etc.) | **Flatten Stage 自包含单文件 + 版本化**<br>Self-contained Flatten Stage file, versioned | 终端消费，可跨 DCC 移动<br>Terminal consumption; portable across DCCs |
| 装配 / 灯光层 / assembly & lighting (`shot.usda`) | **保留引用（不烘）+ 固定路径 + 每次覆盖**<br>References kept (no bake), fixed path, overwritten on every run | 派生物，DB + 已发布版本可重放；引用方永远指向稳定装配点<br>Derivative, replayable from DB + published versions; downstream always points at a stable path |

The assembly artifact (`shot.usda`) is a **derivative**: fixed path, overwritten every run — no `v###` copies. When an fx layer bumps its version, a re-assembly is all it takes; lighting references never break. Writes go through temp → atomic replace (`os.replace`) so a half-written file can't survive; repeated assemblies in one process are safe (pxr layer-registry aware). Only geometry caches get versioned Flatten Stages. If review/rollback needs appear later, switch to `v###` + a `latest` pointer, or resolve a manifest from the DB.

装配产物（`shot.usda`）是**派生物**：固定路径 + 每次覆盖（不做 `v###` 副本）。fx 层升版本后仅需重装配，lighting 等引用方无感。落盘走 temp → 原子替换（`os.replace`），防半写；同进程重复装配安全（pxr layer registry 兼容）。几何缓存才做版本化 Flatten Stage。将来 review/回退需求出现时，改 `v###` + `latest` 指针或 DB 清单解析。

**Save Style 决策表 / decision table**: geometry endpoint → Flatten Stage; still overlaid or updated later → keep references.
几何终点 → Flatten Stage；还要被别人叠 / 要更新 → 保留引用。

## 使用流程 / How to Use (GUI)

1. **Shot List (right pane) / 右栏 Shot List**：pick Show / Seq, filter by search, click a shot.
   选 Show / Seq 下拉 → 搜索过滤 → 点选镜头。
2. **PathBar (top) / 顶栏 PathBar**：breadcrumb Show ▸ Seq ▸ Shot; click the Show/Seq segment to step back up.
   Show ▸ Seq ▸ Shot 面包屑，点击 Show/Seq 段回退层级。
3. **Manifest (middle) / 中栏 Manifest**：asset list with status badges (ok green / outdated yellow / missing red).
   资产清单 + 状态徽标（ok 绿 / outdated 黄 / missing 红）。
4. **Preview (left) / 左栏 Preview**：Sdf structure tree of the assembled artifact.
   装配产物的 Sdf 结构树。
5. **Action bar / 操作栏**：Assemble (real engine) | Update Version | Open DCC | View References (TD) | History.
   Assemble（真引擎装配）| Update Version | Open DCC | View References（TD）| History.

**Open DCC**: resolves the DCC executable through pipeline_hatch config and launches it; if no hatch config or the DCC is unavailable, degrades gracefully — copies the pxr quick-check command to the clipboard.

**Open DCC**：优先经 pipeline_hatch 配置解析 DCC 可执行并启动；无 hatch 配置 / DCC 不可用则降级——复制 pxr quick-check 命令到剪贴板。

> Process documents (architecture design, development plan, progress log, acceptance screenshots) stay local and are not committed — this repository carries runnable code only.
>
> 过程文档（架构设计、开发计划、进度日志、验收截图）保留在本地、不入库；本仓库只含可运行代码。

## 目录结构 / Layout

```
config/     # settings (DB / publish root / sim root) · 设置（DB / 发布根 / sim 根）
launcher/   # cross-platform desktop shell (.app / .desktop / .bat → launch.py) · 跨平台桌面启动壳
scripts/    # sim data generator / batch assembly / path-state verification · 模拟数据 / 批量装配 / 路径三态验证
src/stage_weaver/
  core/     # engine (headless, zero Qt): domain / services / usd / pipeline · 引擎（无头，零 Qt）
  dal/      # data access: read-only over the asset_manager DB + stage_weaver schema · 数据访问
  controller/  # signal routing (PathBar / panes / action bar) · 信号路由
  ui/       # Qt interface: PathBar + three panes + action bar + status badges · Qt 界面
tests/      # unit (22 files) / integration (5 files, real DB / sim data) · 单测 / 集成
```

## 核心决策速览 / Core Decisions

| ADR | 决策 / Decision |
|:---|:---|
| 001 | 数据复用 asset_manager 库 + 独立 schema `stage_weaver`<br>Reuse the asset_manager database plus a dedicated `stage_weaver` schema |
| 002 | 读数据 = DAL 只读映射（方案 A，防 drift 三件套）<br>Reads go through a read-only DAL mapping (option A, drift guards in place) |
| 003 | pxr = usd-core 26.8 独立安装（跨 DCC 冒烟验证通过）<br>pxr comes from a standalone usd-core 26.8 (cross-DCC smoke verified) |
| 004 | 交付 = 独立应用 + 双入口（GUI / CLI）<br>Ship as a standalone app with dual entry points (GUI / CLI) |

## 技术栈 / Stack

Python 3.11 · usd-core 26.8 · PySide6 6.11.1 · SQLAlchemy 2.0 · PostgreSQL 16 · pytest

## 回归 / Regression

```bash
./env/bin/python -m pytest tests/ -q        # 188 passed (unit + integration) / 全绿
./env/bin/stage-weaver --smoke-test         # GUI smoke, exit 0 / GUI 冒烟
./env/bin/python scripts/verify_resolve_states.py   # path-state verification / 路径三态
```

## 许可 / License

MIT License — see [LICENSE](LICENSE).
MIT 许可 —— 见 [LICENSE](LICENSE)。
