# ROUND 01 汇报（按 `docs/REPORT_TEMPLATE.md`）

Status: Draft v1.0
Domain: DSP_SIM
Canonical: `docs/dsp_sim/ROUND_01_REPORT.md`
Related: `docs/REPORT_TEMPLATE.md`、`docs/WORKFLOWS.md`、`docs/TOOL_REGISTRY.md`、`docs/dsp_sim/PROJECT_SYSTEM.md`
Date: 2026-12-11

---

## 0. 上轮“下一步”复议

| 上轮推荐 | 前提是否变化（本轮新证据） | 结论 | 本轮处置 | 对本轮范围的影响 |
|---|---|---|---|---|
| 无（首轮） | 用户指令：以 800G 基线为首个实例，把 ADS_AUTO_SIM 体系化；且明确指出“感觉失控”，要求收敛 | 采纳 | 冻结新增文档/工具，只做“体系骨架 + 一份按模板写的汇报” | 本轮不再扩代码，先把体系与证据固化 |

## 1. 本轮目标与范围

- 目标：建立仓库级六体系骨架（汇报模板、工作流目录、工具契约与冒烟门、证据与复核规则），并用 800G 基线做首个实例收口。
- 不做：不修 4 端口模型的物理问题、不做候选扫描、不重排线宽。
- 进入条件：`docs/TOOL_REGISTRY.md` + `tools/hfss/smoke_hfss3dlayout.py` 已落地（提交 `07becf9`）。

## 2. 做了什么（按工作流编号）

| 工作流 | 动作 | 产物 | 结果 |
|---|---|---|---|
| W5 板卡导入/测量 | 从 EDB 量出 87 条高速网络的层/线宽 | `evidence/highspeed_nets.json`、`evidence/board_widths.json` | ✅ |
| W1 建模 | 2 层叠层 + 梯形走线 + 4 edge port 的自动化链路 | `tools/hfss/run_baseline_auto.py` | ⚠️ 端口数量对，但求解仅 3.7 s（判定为无效端口/几何） |
| W2 求解导出 | 4 端口 50 mm 求解 + 导出 | — | ❌ `ExportNetworkData` |
| W2 求解导出（小模型） | 2 端口 10 mm 冒烟 | `runs/smoke.json`、`results/smoke.s2p` | ✅ 求解 106 s，导出成功 |
| W3 评分 | scikit-rf 混合模 + TDR | `tools/score_diff_cpwg_skrf.py` | ✅ 合成数据验证 |
| W6 收口 | 汇报模板 + 工作流目录 + 体系实例 | `docs/REPORT_TEMPLATE.md`、`docs/WORKFLOWS.md`、`docs/dsp_sim/PROJECT_SYSTEM.md` | ✅ |

## 3. 证据

| 结论 | 证据文件 | 复跑命令 |
|---|---|---|
| 芯片为 BCM87803（8×112G / 56 GBaud） | `docs/dsp_sim/PROJECT_SYSTEM.md` §0 + EDB 器件名 | `python -c "from ansys.aedt.core import Edb; ..."` |
| TOP 层 CL 对实测 10 mil、L4 为 7.4 mil | `projects/dsp_cpwg_baseline/evidence/board_widths.json` | 见 `docs/WORKFLOWS.md` W5 |
| 87 条高速网络的分层/线宽分布 | `projects/dsp_cpwg_baseline/evidence/highspeed_nets.json` | 同上 |
| 供应商表与 Dk 3.07 不一致（119.8 vs 100） | `projects/dsp_cpwg_baseline/evidence/verify_baseline_2d.json` | `python tools/hfss/cpwg_synth.py --mode diff --w 8.5mil ...` |
| 10 mil 差分支路二维解约 109 Ω | 同上（`corrected_widths` 与 hand calc） | 同上 |
| 冒烟测试 PASS（叠层/几何/端口/求解/导出五步全绿） | `projects/dsp_cpwg_baseline/runs/smoke.json` | `python tools/hfss/smoke_hfss3dlayout.py` |

## 4. 质量门

| 门 | 判据 | 结论 | 证据 |
|---|---|---|---|
| 工具门 | 冒烟 PASS（全部步骤，含导出） | ✅ PASS（solve 95.9 s，s2p 已导出） | `runs/smoke.json` |
| 输入门 | 叠层/几何/端口与 config 一致 | ✅ | `config/stackups/TU933P_2L_TOP.json` |
| 数值门 | solve 时间合理 | ❌ 4 端口 3.7 s（异常短） | `runs/auto_solve.json` |
| 指标门 | Zdiff/SDD11/SDD21/SCD21 | ⬜ 无有效 s4p | — |
| 证据门 | run + 快照 + sNp + 复核人 | ⚠️ 缺 sNp 与复核 | — |

## 5. 偏差与残余

**偏差**

| # | 原计划 | 实际 | 理由 | 影响 |
|---|---|---|---|---|
| D1 | 先体系化再动代码 | 中途并行做了工具升级与 DSP 板分析 | 需求连续追加 | 范围膨胀，已按用户要求冻结 |
| D2 | 4 端口基线一次跑通 | 端口数量对但求解无效 | 端口参考地/几何重叠 | 首批结论只能先给二维解 |

**残余**

| # | 残余 | 状态 | 触发条件 | 复验判据 | 闭环里程碑 |
|---|---|---|---|---|---|
| R1 | 4 端口基线求解无效（3.7 s） | OPEN | 每次建模 | solve ≥ 30 s 且导出成功 | M3 |
| R2 | Touchstone 导出在 4 端口模型报 `ExportNetworkData` | OPEN | 4 端口 | `results/base_10mil.s4p` 存在且端口数=4 | M3 |
| R3 | 供应商阻抗表与 Dk 3.07 不一致（疑按 Dk≈4.5 计算） | OPEN | 引用该表 | 与实测 TDR 对齐后判定 | M4 |
| R4 | 铜箔粗糙度与 Df 无来源 | OPEN | 损耗结论 | 拿到箔型/Df 或做敏感性 | M4 |
| R5 | 缺少候选扫描与收口复核 | OPEN | 进入 W4/W6 | `receipt.json` | M5/M6 |

## 6. 提交与凭证

| 类型 | 文件 | 凭证 |
|---|---|---|
| 体系 | `docs/REPORT_TEMPLATE.md`、`docs/WORKFLOWS.md`、`docs/dsp_sim/PROJECT_SYSTEM.md` | `e32bf13` |
| 工具 | `tools/hfss/smoke_hfss3dlayout.py`、`tools/score_diff_cpwg_skrf.py` | `07becf9`、`bcb9f92` |
| 证据 | `evidence/*.json`、`runs/*.json` | 见 §3 |
| 清理 | `.gitignore`（忽略生成工程/结果） | `c224123` |
| 技能 | `docs/skills/roi-next-step.md`（按 ROI 选下一步） | 本轮提交 |
| 报告 | `docs/dsp_sim/ROUND_01_REPORT.md`（本文件，按模板） | 本轮提交 |

## 7. 下一步（按 `docs/skills/roi-next-step.md` 打分排序）

| 候选 | U | C | R | B | ROI | 排序 |
|---|---|---|---|---|---|---|
| 修 4 端口基线（端口参考地 + 共面地条带） | 5 | 3 | 4 | 5 | **6.3** | 1（本轮执行） |
| 候选线宽扫描 | 2 | 2 | 2 | 5 | 3.4 | 2（前提：R1 通） |
| 解决 Dk 争议 | 4 | 2 | 2 | 1 | 3.3 | 3（依赖 R1 的 s4p） |
| 继续补文档/技能卡 | 2 | 4 | 5 | 5 | 3.3 | 4 |
| 补铜箔粗糙度/Df | 3 | 4 | 3 | 1 | 2.1 | 5（缺外部数据） |

执行顺序：①修 4 端口 → ②导出 s4p + skrf 出 Zdiff（与二维 109~110 Ω 对照）→ ③再决定是否重排线宽。

## 8. 收口清单

- ☑ 所有结论有证据文件与复跑命令（除 R1/R2 明确标 OPEN）
- ☑ 所有 ❌/⚠️ 有归属、影响、复验判据
- ☑ 契约状态与实际一致（DSP-T01–T05 照录）
- ☑ 工具版本与 `TOOL_REGISTRY` 一致，冒烟已跑
- ☑ 提交范围清晰（体系/工具/证据分开）
- ☑ 下一步已写入，可在下一轮复议
