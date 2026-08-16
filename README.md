# 织景 StageWeaver

> **Shot 装配器**：从 Asset Manager 数据库资产清单自动组装 `shot.usda`——把散落的资产经纬交织成一张完整的 stage。

**版本正确性控制台**，不是 DCC 面板。主用户：Layout + Lighting 艺术家；TD 管家维护装配规则 / 版本冲突 / 批量更新。

## 快速开始

```bash
# 环境（已建）：项目内 conda env，Python 3.11
# 安装（开发模式）
cd /Volumes/Dev/dev_usd/stage_weaver
./env/bin/pip install -e .

# GUI（装配控制台）
./env/bin/stage-weaver

# 无头 CLI（农场 / CI / 批量）
./env/bin/stage-weaver assemble --show CyberPunk --seq sq_01 --shot sh_010
```

## 文档

- **[架构设计文档](docs/architecture.md)** — 分层设计、数据流、ADR-001~004、装配规则
- 决策过程存档：`memory/2026-08-09/stage-weaver-planning.md`

## 目录结构

```
config/     # 设置 + 项目注册
docs/       # 架构文档
scripts/    # 批量装配 / 冒烟验证
src/stage_weaver/
  core/     # ══ 引擎（无头，零 Qt）══：domain / services / usd / pipeline
  dal/      # ══ 数据访问 ══：只读 asset_manager 库 + stage_weaver schema
  controller/  # 信号路由
  ui/       # ══ Qt 界面 ══：三分栏 + 底部操作栏
tests/      # unit / integration
```

## 核心决策速览

| ADR | 决策 |
|:---|:-----|
| 001 | 数据复用 asset_manager 库 + 独立 schema `stage_weaver` |
| 002 | 读数据 = DAL 只读映射（方案 A，防 drift 三件套） |
| 003 | pxr = usd-core 26.8 独立安装（跨 DCC 冒烟验证通过） |
| 004 | 交付 = 独立应用 + 双入口（GUI / CLI） |

## 技术栈

Python 3.11 · usd-core 26.8 · PySide6 6.11.1 · SQLAlchemy 2.0 · PostgreSQL 16
