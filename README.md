# 织景 StageWeaver

> **Shot 装配器**：从 Asset Manager 数据库资产清单自动组装 `shot.usda`——把散落的资产经纬交织成一张完整的 stage。

**版本正确性控制台**，不是 DCC 面板。主用户：Layout + Lighting 艺术家；TD 管家维护装配规则 / 版本冲突 / 批量更新。

**状态：v2.0.0**（P0–P5 全阶段完成，2026-09-08 定版）。

## 快速开始

```bash
# 环境（已建）：项目内 conda env，Python 3.11 + usd-core 26.8
# 位置：/Volumes/Development/tools/usd/stage_weaver（macOS）/ /srv/share/dev/tools/usd/stage_weaver（Linux）
cd /Volumes/Development/tools/usd/stage_weaver

# 安装（开发模式；env/ 不入库，重建见 environment.yml）
./env/bin/python -m pip install -e .

# GUI（装配控制台：PathBar + 三分栏 + 操作栏）
./env/bin/stage-weaver

# 无头 CLI（农场 / CI / 批量）——真实库驱动
./env/bin/stage-weaver assemble --show CyberPunk --seq seq001_city --shot cy_city_0010
./env/bin/stage-weaver history --show CyberPunk
./env/bin/stage-weaver pin --list --show CyberPunk
```

> 注意：entry point 脚本的 shebang 写死建 env 时的路径，磁盘改名后请改用
> `./env/bin/python -m pip` / `python -m stage_weaver.main` 等价入口；conda
> 重建请 `conda env create -p ./env -f environment.yml` 后重装 editable。

## 装配产物语义（2026-09-08 定案）

| 层 | 保存方式 | 说明 |
|:---|:---------|:-----|
| 几何缓存（fx/cache 等） | **Flatten Stage 自包含单文件 + 版本化** | 终端消费，可跨 DCC 移动 |
| 装配 / 灯光层（shot.usda） | **保留引用（不烘）+ 固定路径 + 每次覆盖** | 派生物，DB + 已发布版本可重放；引用方永远指向稳定装配点 |

装配产物（`shot.usda`）是**派生物**：固定路径 + 每次覆盖（不做 v###）。
fx 层升版本后仅需重装配，lighting 等引用方无感。落盘走 temp→原子替换
（`os.replace`），防半写；同进程重复装配安全（pxr layer registry 兼容）。
几何缓存才做版本化 Flatten Stage。将来 review/回退需求出现时改
v###+latest 指针或 DB 清单解析。

**Save Style 决策表**：几何终点 → Flatten Stage；还要被别人叠 / 要更新 → 保留引用。

## 使用流程（GUI）

1. **右栏 Shot List**：Show / Seq 下拉选项目 → 搜索过滤 → 点选镜头
2. **顶栏 PathBar**：Show ▸ Seq ▸ Shot 面包屑，点击 Show/Seq 段回退层级
3. **中栏 Manifest**：资产清单 + 状态徽标（ok 绿 / outdated 黄 / missing 红）
4. **左栏 Preview**：装配产物的 Sdf 结构树
5. **操作栏**：Assemble（真引擎装配）| Update Version | Open DCC | View References（TD）| History

**Open DCC**（v2.0.0）：优先经 pipeline_hatch 配置解析 DCC 可执行并启动；
无 hatch 配置 / DCC 不可用则降级——复制 pxr quick-check 命令到剪贴板。

## 文档

- **[架构设计文档](docs/architecture.md)** — 分层设计、数据流、ADR-001~004、装配规则（已含实现对照）
- **[开发计划书](docs/development-plan.md)** — P0–P5 窗口期蓝本
- **[开发进度日志](docs/progress.md)** — 各阶段完成项 / 验收 / 决策点
- 决策过程存档：`memory/2026-08-09/stage-weaver-planning.md`

## 目录结构

```
config/     # 设置（DB / 发布根 / sim 根）
docs/       # 架构 / 计划 / 进度 + screenshots/ 验收截图
scripts/    # 模拟数据生成 / 批量装配 / 冒烟 / 截图
src/stage_weaver/
  core/     # ══ 引擎（无头，零 Qt）══：domain / services / usd / pipeline
  dal/      # ══ 数据访问 ══：只读 asset_manager 库 + 写 stage_weaver schema
  controller/  # 信号路由（PathBar / 三栏 / 操作栏）
  ui/       # ══ Qt 界面 ══：PathBar + 三分栏 + 操作栏 + 状态徽标
tests/      # unit（14 文件）/ integration（5 文件，真库 / sim 数据）
```

## 核心决策速览

| ADR | 决策 |
|:---|:-----|
| 001 | 数据复用 asset_manager 库 + 独立 schema `stage_weaver` |
| 002 | 读数据 = DAL 只读映射（方案 A，防 drift 三件套） |
| 003 | pxr = usd-core 26.8 独立安装（跨 DCC 冒烟验证通过） |
| 004 | 交付 = 独立应用 + 双入口（GUI / CLI） |

## 技术栈

Python 3.11 · usd-core 26.8 · PySide6 6.11.1 · SQLAlchemy 2.0 · PostgreSQL 16 · pytest

## 回归

```bash
./env/bin/python -m pytest tests/ -q        # 114 passed（unit + integration）
./env/bin/stage-weaver --smoke-test         # GUI 冒烟 exit 0
./env/bin/python scripts/verify_resolve_states.py   # 路径三态
```
