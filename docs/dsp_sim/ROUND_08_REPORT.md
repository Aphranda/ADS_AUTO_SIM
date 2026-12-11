# ROUND 08 汇报（按 `docs/REPORT_TEMPLATE.md`）

Status: Draft v1.0
Domain: DSP_SIM
Canonical: `docs/dsp_sim/ROUND_08_REPORT.md`
Related: `ROUND_07_REPORT.md`、`docs/REFACTOR_PLAN.md`、
Date: 2026-12-12

---

## 0. 上轮“下一步”复议

| 上轮推荐 | 前提变化 | 结论 | 处置 |
|---|---|---|---|
| B2：19 个 `probe_*`/`try_*`/`inspect_*` 归 attic | 实际清点 20 个（含 `diagnose_diff_ports.py`） | 采纳 | 本轮完成 |

## 1. 目标与范围

- 目标：把一次性探针移出工作流路径，让 `tools/hfss/` 顶层只剩正式脚本。
- 不做：不改端口、不重跑仿真（仅做门禁回归）。

## 2. 做了什么

| 项 | 动作 | 产物 | 结果 |
|---|---|---|---|
| B3 | 20 个脚本 `git mv` 到 `tools/hfss/attic/` | `attic/`（20 脚本） | ✅ |
| 说明 | `attic/README.md`：为什么归档、不要基于它们开发、复用请进 `layout_ops` | `tools/hfss/attic/README.md` | ✅ |
| 文档 | `REFACTOR_PLAN` 增加 §7（B3 前后对比） | `docs/REFACTOR_PLAN.md` | ✅ |
| 回归 | 契约门 + 冒烟门 | `runs/contracts.json`、`runs/smoke.json` | ✅ 均 PASS |

## 3. 结论与证据

| 结论 | 数值 | 证据 |
|---|---|---|
| `tools/hfss/` 顶层脚本 | 73 → **53** | `Get-ChildItem tools/hfss/*.py` |
| attic 归档 | **20** 个脚本 + README | `tools/hfss/attic/` |
| 工作流/源码对 attic 的引用 | 0 | `config/workflows.json`、`Select-String src/` |
| 契约门 | PASS | `runs/contracts.json` |
| 冒烟门（重构后回归） | PASS（solve 57.9 s，s2p 2314 B） | `runs/smoke.json` |

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 工具门 | 冒烟 PASS | ✅ |
| 输入门 | W0 契约 PASS | ✅ |
| 数值门 | smoke solve ≥ 30 s | ✅ 57.9 s |
| 证据门 | 两个门禁证据均在 `runs/` | ✅ |

## 5. 残余

| # | 残余 | 状态 | 复验判据 |
|---|---|---|---|
| R11 | pin port 竖直结构，SDD11 最差 −19.6 dB | OPEN | 换端口后 ≤ −25 dB |
| R12 | 只到 10/20 GHz | OPEN | 67 GHz |
| B2 | `build_cpwg_baseline_3d.py` 等 3D Modeler 脚本仍在顶层 | OPEN | 归 attic 或删除 |
| B4 | `run_existing_hfss3dlayout_verdict.py` 与 `run_baseline_auto` 职责重叠 | OPEN | 合并评估 |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 归档 | `tools/hfss/attic/`（20 脚本 + README） |
| 文档 | `docs/REFACTOR_PLAN.md` §7、本文件 |
| 证据 | `runs/contracts.json`、`runs/smoke.json` |

## 7. 下一步

1. B2：`build_cpwg_baseline_3d.py` 等 3D Modeler 脚本归 attic（CreateBox 反复失败的路径）。
2. R11 端口改造：pin port → 对称差分端口。
3. 用改造后的端口复核 8.5 mil 的 100 Ω，再上 67 GHz。

## 8. 收口清单

- ☑ 归档后有门禁回归证据
- ☑ 归档原因与使用边界写进 README
- ☑ 残余有归属
- ☑ 提交范围清晰
