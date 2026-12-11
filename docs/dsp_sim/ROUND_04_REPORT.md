# ROUND 04 汇报（按 `docs/REPORT_TEMPLATE.md`）

Status: Draft v1.0
Domain: DSP_SIM
Canonical: `docs/dsp_sim/ROUND_04_REPORT.md`
Related: `ROUND_03_REPORT.md`、`docs/WORKFLOWS.md`、`docs/REFACTOR_PLAN.md`、`docs/TOOL_REGISTRY.md`
Date: 2026-12-11（覆盖第 4–5 轮：工作区迁移、工作流层、仓库整理）

---

## 0. 上轮“下一步”复议

| 上轮推荐 | 前提是否变化 | 结论 | 处置 | 影响 |
|---|---|---|---|---|
| 复用单端写法做差分耦合模型（ROI 5.3） | 是：4 端口用 pin port 后 `analyze` 返回 True/250 s，但整段流水线在 D 盘复跑时挂起（CPU 12 s、45 分钟无输出） | 修改 | 差分结果推迟，先补工作流层与仓库整理；挂起问题交 2 个交叉复核人定位 | R1 仍 OPEN |

## 1. 本轮目标与范围

- 目标：让“工作流”从文档变成可执行物；把 E 盘（移动硬盘，易掉盘）的工作区迁到 D 盘；清理仓库根目录。
- 不做：不继续盲试差分模型（等复核结论）。

## 2. 做了什么

| 工作流/项 | 动作 | 产物 | 结果 |
|---|---|---|---|
| W0（新增） | 输入契约检查：叠层 Dk/厚度、项目频段/线宽、打分 profile | `tools/contracts/check_contracts.py` | ✅ 23 个配置 0 失败 |
| 工作流调度 | `config/workflows.json` + 统一入口 | `tools/workflows/run_workflow.py` | ✅ `w0_contracts` PASS，产出 `runs/wf_*.json` |
| 去重（B1） | 抽出唯一实现层 | `src/simads/hfss/layout_ops.py` | ✅ 已落地（脚本迁移见 B1 后续） |
| 重构计划 | 80 个脚本的重复盘点与批次 | `docs/REFACTOR_PLAN.md` | ✅ |
| 工作区迁移 | E:\...\ADS_AUTO_SIM → `D:\Work\ADS_AUTO_SIM` | 3872 文件 + `.git` + `.deps` | ✅ 冒烟从 D 跑通（PASS，95.6 s） |
| 仓库整理 | 根目录图片/报告归位 | `projects/TX_band1_RO4350/evidence/`、`docs/reports/sim83_plus/`、`docs/assets/images/`、`docs/reference/` | ✅ 提交 `0de3559` |
| 推送 | 走本机代理 `127.0.0.1:7890` | `c667121`、`0de3559` | ✅ origin/main 同步 |

## 3. 证据

| 结论 | 证据 | 复跑 |
|---|---|---|
| 契约门通过 | `runs/contracts.json`（23 检查 0 失败） | `python tools/workflows/run_workflow.py w0_contracts` |
| 工作区迁移后可用 | `runs/smoke.json`（PASS，solve 95.6 s，s2p 导出） | `python tools/hfss/smoke_hfss3dlayout.py` |
| 依赖版本一致 | pyaedt 1.10.0 / skrf 2.3.0 / numpy 1.26.4 | `python -c "import ansys.aedt.core as a; print(a.__version__)"` |
| 推送需代理 | `fatal: Recv failure` 直连；加 `-c http.proxy=http://127.0.0.1:7890` 成功 | — |

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 工具门 | 冒烟 PASS | ✅（D 盘） |
| 输入门 | W0 契约 PASS | ✅ |
| 数值门 | 差分 solve 有效 | ❌ 挂起（R1/R10） |
| 指标门 | Zdiff | ⬜ |
| 证据门 | run + 复跑命令 | ✅ 本轮新增工作流级证据 |

## 5. 偏差与残余

**偏差**

| # | 原计划 | 实际 | 理由 | 影响 |
|---|---|---|---|---|
| D1 | 本轮出 Zdiff | 未出 | 差分流水线在 D 盘挂起，先做交叉复核 | 结论推迟 |

**残余**

| # | 残余 | 状态 | 复验判据 | 闭环 |
|---|---|---|---|---|
| R1 | 4 端口差分模型无有效 s4p | OPEN | `results/diff_10mil.s4p` 存在且 solve ≥ 30 s | M3 |
| R9 | edge port 在镜像走线上只能建 1 个（已用 pin port 绕开） | WORKAROUND | 记录在案 | — |
| **R10** | `run_baseline_auto --mode diff` 在 D 盘挂起（AEDT CPU 12 s / 45 min） | **新** | 同一工程 10 分钟内出结果 | M3 |
| R6/R7/R8 | 同前 | OPEN | — | M2/M4 |

## 6. 提交与凭证

| 类型 | 提交 | 内容 |
|---|---|---|
| 工作流层 | `c667121` | workflows.json / run_workflow / check_contracts / layout_ops / REFACTOR_PLAN |
| 仓库整理 | `0de3559` | 根目录图片与报告归位，引用修正 |
| 迁移记录 | `c702908` | TOOL_REGISTRY §5：D 盘工作副本 + 代理 |

## 7. 下一步

1. 按交叉复核结论定位 R10（端口/sweep/导出），一条最小验证步骤先跑通。
2. 拿到 s4p 后用 `tools/score_diff_cpwg_skrf.py` 出 Zdiff，与供应商 8.5/10.5 → 100 Ω 对照。
3. 完成 B1：`run_baseline_auto.py` 与 `smoke_hfss3dlayout.py` 改调 `layout_ops`，删除重复实现。

## 8. 收口清单

- ☑ 结论均有证据与复跑命令
- ☑ ❌/⚠️ 有归属（R1/R9/R10）
- ☑ 契约状态照录
- ☑ 工具版本一致，冒烟已跑
- ☑ 提交与推送完成
