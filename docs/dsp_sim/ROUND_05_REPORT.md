# ROUND 05 汇报（按 `docs/REPORT_TEMPLATE.md`）

Status: Draft v1.0
Domain: DSP_SIM
Canonical: `docs/dsp_sim/ROUND_05_REPORT.md`
Related: `ROUND_04_REPORT.md`、`docs/WORKFLOWS.md`、`docs/skills/roi-next-step.md`
Date: 2026-12-11

---

## 0. 上轮“下一步”复议

| 上轮推荐 | 前提是否变化（本轮新证据） | 结论 | 处置 | 影响 |
|---|---|---|---|---|
| 定位差分模型挂起（R10） | 是：`convergence.txt` 显示 `IsConverged=true`、8 遍收敛；`NetworkDataSolution.planar` 139 KB 含 4×4 S 矩阵 → **求解早已完成**，挂起发生在导出/关闭阶段 | 采纳 | 重开已解算工程只做导出，导出 0.0 s 成功；随后修脚本顺序 | R1 关闭，R10 关闭 |

## 1. 本轮目标与范围

- 目标：拿到差分支路的全波 Zdiff，并修掉“假挂起”的工程缺陷。
- 不做：不做 8 线全通道、不改线宽。

## 2. 做了什么

| 工作流 | 动作 | 产物 | 结果 |
|---|---|---|---|
| W2 | 重开 `BL_1797003446.aedt`（已解算）导出 | `results/diff_10mil.s4p`（15,249 B，4 端口） | ✅ 0.0 s |
| W3 | 修正混合模计算（显式公式替代 skrf `se2gmm` 的错误排序）+ DC 外推 | `tools/score_diff_cpwg_skrf.py` | ✅ |
| W2 | 修脚本：solve 后立即 save、导出用 `stable_export_touchstone`、每阶段 flush 证据、release 放最后 | `tools/hfss/run_baseline_auto.py` | ✅ 端到端跑通（solve 224.9 s，导出成功，exit 0） |
| 交叉复核 | 两个子代理：差分挂起根因 + 工作流层审核 | 本文件 §5 | ✅ 采纳并修复 6 项 |

## 3. 结论与证据

| 结论 | 数值 | 证据 |
|---|---|---|
| **10/10.5 mil 差分对 Zdiff（50 mm，0.05–20 GHz）** | **99.2 Ω**（min 98.9） | `results/diff_10mil_score.json` |
| 同上，10 GHz/5 点复核 | 98.1 Ω（min 91.9） | `results/diff_e2e_score.json` |
| SDD11 / SDD21 / SCD21（20 GHz 版） | −12.3 dB / −3.0 dB / −24.4 dB | 同上 |
| SDD11 / SDD21 / SCD21（10 GHz 版） | −19.6 dB / −1.4 dB / −33.4 dB | 同上，三闸门 PASS |

**与供应商表对照**：表给的是 **8.5 mil / 10.5 gap → 100 Ω**；实测 **10 mil / 10.5 gap → 99 Ω**。
即板上实际走的 10 mil 已经接近 100 Ω，**不需要按之前二维解说的“加宽到 12 mil”**——那是二维解 9% 偏高的连带结论，现已作废（R7 的工程后果）。

## 4. 质量门

| 门 | 判据 | 结论 | 证据 |
|---|---|---|---|
| 工具门 | 冒烟 PASS | ✅（D 盘） | `runs/smoke.json` |
| 输入门 | W0 契约 PASS | ✅ | `runs/contracts.json` |
| 数值门 | solve ≥ 30 s 且收敛 | ✅ 224.9 s / IsConverged=true | `runs/auto_diff_e2e.json`、`convergence.txt` |
| 指标门 | Zdiff / SDD11 / SDD21 / SCD21 | ✅ 10 GHz 版三闸门 PASS | `diff_e2e_score.json` |
| 证据门 | run + sNp + 复跑命令 | ✅ | 见 §6 |

## 5. 交叉复核发现与处置

| # | 发现（来源） | 处置 |
|---|---|---|
| A1 | 4 端口导出从未成功，2 端口可以（agent-2） | 改用 `stable_export_touchstone` + 先 save 再导出 |
| A2 | JSON 只在 `finally` 且 release 之后写，挂起即丢证据（agent-2） | 每阶段 `_flush`，release 移到最末 |
| A3 | `setup.props["MaximumPasses"]` 在 3D Layout 静默无效（agent-2） | 删除该行并注释原因 |
| A4 | 门禁是文案，不参与判定；`known_fail` 掩盖导出失败（agent-3） | `checks` 机读求值 + 负向用例验证（exit=4） |
| A5 | `layout_ops.open_layout` 裸启 AEDT、rglob 删锁（agent-3） | 改走 `simads.hfss.session`（锁 + reaper） |
| A6 | W0 的 SKIP 被计为 OK（agent-3） | SKIP 单独统计、active family 缺字段即失败 |

## 6. 提交与凭证

| 类型 | 路径 | 备注 |
|---|---|---|
| 结果 | `projects/dsp_cpwg_baseline/results/diff_10mil.s4p`、`diff_e2e.s4p` | 4 端口 Touchstone |
| 评分 | `.../results/diff_10mil_score.json`、`diff_e2e_score.json` | 指标 + 闸门 |
| 运行记录 | `.../runs/auto_diff_e2e.json` | solve 224.9 s、4 端口、导出成功 |
| 代码 | `tools/hfss/run_baseline_auto.py`、`tools/score_diff_cpwg_skrf.py` | 顺序修复 + 混合模修正 |

## 7. 下一步

1. **消除 pin port 引入的反射**：SDD11 −12 dB 主要来自竖直 pin port；下一轮做「差分 edge port 对称化」或用波端口替代，目标 SDD11 ≤ −20 dB。
2. 把 `w_mil` 扫到 8.5 / 9.0，验证供应商 8.5 mil → 100 Ω 的说法（当前 10 mil 已 99 Ω，8.5 mil 应显著高于 100）。
3. 补 67 GHz 第二遍（内存与时间预算另评）。
4. 按 B1 完成 `run_baseline_auto` / `smoke` 迁移到 `layout_ops`（当前仍各自实现）。

## 8. 收口清单

- ☑ 结论有 s4p + score + run 三件证据
- ☑ R1/R10 关闭，R7 的工程后果已作废
- ☑ 交叉复核 6 项已修或记录
- ☑ 门禁可机读、负向用例可复现
- ☑ 提交范围清晰
