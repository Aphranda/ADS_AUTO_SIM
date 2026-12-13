# 证据索引（自动生成）

Status: Active
Domain: DSP_SIM / EVIDENCE
Canonical: `docs/dsp_sim/EVIDENCE_INDEX.md`
Related: `docs/dsp_sim/LOG_CONVENTIONS.md`、`docs/dsp_sim/ROUND_INDEX.md`、`docs/dsp_sim/PARAM_MODELING.md`
Last updated: 2026-12-13
Owner: DSP_SIM

> 本文件由 `tools/workflows/build_evidence_index.py` 生成；`runs/system_audit.json` 会检查
> `results/` 下的每个 score 是否都在此出现，防止“证据漂移”。

## 1. 当前可用结论（可直接引用）

| 结论 | 数值 | 证据 |
|---|---|---|
| 100 Ω 差分基线（w=8.5 mil，gap=10.5，50 mm，10 GHz） | **100.63 Ω** | `candidates/w8.5_s10.5/score.json`，三闸门 PASS |
| 100 Ω 差分基线（w=9.0 mil） | **100.00 Ω** | `candidates/w9_s10.5/score.json` |
| 100 Ω 差分基线（w=10 mil，板卡实走宽度） | **99.11 Ω** | `results/d50iso_score.json` |
| 短线（20 mm） | **96.03 Ω（偏低 ~4%，launch 主导）** | DSP-T08：仅 ≥35 mm 可用于阻抗结论 |
| 单端 10 mil（50 mm，20 GHz） | **50.4 Ω** | `results/se_10mil.s2p`（历史，早期端口） |
| 损耗（50 mm @10 GHz） | **实测 1.31 dB / 解析 1.27 dB（比值 1.04）** | G7 通过 |
| Dk 口径（全波 vs 供应商表） | **Dk=3.07（SE 50 mm 得 50.4 Ω 反证生效）；全波比表高约 5%** | results/board_top_score.json、board_l4_score.json vs TU-933+ 表 |
| 粗糙度影响（0.8 µm） | **较光滑铜 +0.7 dB @10 GHz** | 模型为乐观下界 |

## 2. 评分结果（results/）

| 文件 | 候选 | Zdiff (Ω) | SDD11 (dB) | SDD21 (dB) | loss_ratio | 判定 |
|---|---|---|---|---|---|---|
| board_l4_score.json | board_l4 | 99.74 | -14.7 | -0.47 | 0.572 | FAIL |
| board_top_score.json | board_top | 99.81 | -19.96 | -0.75 | 1.153 | PASS |
| d20_score.json | d20 | 96.03 | -17.81 | -0.46 | 0.899 | PASS |
| d35_score.json | d35 | 100.56 | -18.37 | -1.18 | 1.335 | PASS |
| d50iso_score.json | d50iso | 99.11 | -19.04 | -1.31 | 1.039 | PASS |
| dk33_score.json | dk33 | 100.44 | -19.08 | -1.1 | 1.624 | FAIL |
| golden_TX1_4p_acc3g_score.json | golden_TX1_4p_acc3g | 85.24 | -14.44 | -0.71 | 1.652 | FAIL |
| golden_TX1_4p_dense_score.json | golden_TX1_4p_dense | 84.02 | -13.68 | -0.72 | 1.773 | FAIL |
| golden_TX1_4p_score.json | golden_TX1_4p | 92.27 | -13.95 | -0.42 | 2.715 | FAIL |
| ppL2_score.json | ppL2 | 18.35 | -0.27 | -93.86 | 31.522 | FAIL |
| ppL_score.json | ppL | 1087.67 | -1.26 | -28.66 | 17.812 | FAIL |
| rep1_score.json | rep1 | 96.03 | -17.81 | -0.46 | 0.899 | PASS |
| rep2_score.json | rep2 | 96.03 | -17.81 | -0.46 | 0.899 | PASS |
| TX1_diffport_40g_mm_score.json |  | 100.46 | -24.79 | -1.94 | None | PASS (旧口径，无 G7) |
| TX1_diffport_40g_score.json | TX1_diffport_40g | 99.57 | -24.79 | -1.94 | 0.598 | FAIL |
| TX1_wave_40g_score.json | TX1_wave_40g | 72.47 | -0.12 | -30.17 | 10.064 | FAIL |

## 3. 运行记录（runs/，共 582 个）

只列最近 10 个；完整列表见目录。

| 文件 | 状态 | solve_s |
|---|---|---|
| wf_w7_system_audit_20261213-183128.json | PASS | 1.4 |
| wf_w7_system_audit_20261213-183226.json | PASS | 1.4 |
| wf_w7_system_audit_20261213-194121.json | PASS | 5.6 |
| wf_w7_system_audit_20261213-203453.json | PASS | 1.4 |
| wf_w7_system_audit_20261213-204805.json | PASS | 1.6 |
| wf_w8_layout_build_20261212-091226.json | FAIL | 4.1 |
| wf_w8_layout_build_20261212-091248.json | PASS | 4.2 |
| wf_w9_core_pairs_20261212-122519.json | PASS | 5.7 |
| wf_w9_core_pairs_20261212-125252.json | PASS | 12.2 |
| workflow_registry.json | PASS | None |

## 4. 收口凭证（receipts/，共 5 个）

| 凭证 | 判定 | 复核人 |
|---|---|---|
| diff_67g_w8p5.receipt.json | PASS | cross-check:agent-2 |
| TX1_diffport_40g_baseline.receipt.json | PASS | cross-check:lead (nominal baseline; G7 open as R87) |
| w10_s10.5.receipt.json | PASS | self:round-16 |
| w8.5_s10.5.receipt.json | PASS | self:round-16 |
| w9_s10.5.receipt.json | PASS | self:round-16 |

## 4b. 历史评分（results/legacy/，不作为当前结论）

| 文件 | 说明 |
|---|---|
| diff_10mil_score.json | G7 之前的口径；保留作追溯 |
| diff_67g_w8p5_score.json | G7 之前的口径；保留作追溯 |
| diff_ds005_score.json | G7 之前的口径；保留作追溯 |
| diff_e2e_score.json | G7 之前的口径；保留作追溯 |
| launch_2mm_score.json | G7 之前的口径；保留作追溯 |

## 6. 工作流索引

| 工作流 | 含义 | 入口 | checks | 最近判定 |
|---|---|---|---|---|
| w0_contracts | 输入契约检查（不需要 AEDT） | tools/contracts/check_contracts.py | 2 | PASS |
| w1_smoke | 工具门：HFSS 3D Layout 冒烟（五步全绿才算过） | tools/hfss/smoke_hfss3dlayout.py | 2 | PASS |
| w2_build_solve_export | 建模 + 求解 + 导出（单端或差分） | tools/hfss/run_baseline_auto.py | 6 | FAIL |
| w3_score | 评分：混合模 + TDR + 门禁 | tools/score_diff_cpwg_skrf.py | 2 | - |
| w4_candidates | 候选扫描：对每个候选跑 W2+W3 并汇总 | tools/workflows/run_candidates.py | 1 | - |
| w6_receipt | 收口：从证据生成 receipt（run+s4p+score+复核人） | tools/workflows/make_receipt.py | 1 | PASS |
| w7_system_audit | 体系自检：六体系文件/工作流/凭证一致性 | tools/workflows/audit_system.py | 2 | PASS |
| w5_board_intake | 板卡导入与参数化：EDB -> 差分对表 -> 统计 -> layout schema | tools/workflows/run_board_intake.py | 2 | PASS |
| w8_layout_build | 参数化布局：参数 -> layout JSON -> 生成器自校验 -> DXF ->（可选）AEDT 建模 | tools/workflows/run_layout_build.py | 1 | PASS |
| w9_core_pairs | DSP 出线（D1_TX1..8）：筛选 -> 参数化模型(layout JSON/DXF/SVG) -> 分类 | tools/workflows/run_core_pair_models.py | 1 | PASS |
| w10_lane_goldens | DSP 出线 golden：EDB 1:1 拷贝 + 严格约束门（8 条 lane） | tools/workflows/run_lane_goldens.py | 2 | PASS |
| w11_golden_solve | golden 求解：EDB 裁切 -> 带参考面的端口 -> 校验 -> 求解 -> Touchstone | tools/workflows/golden_solve.py | 1 | - |
| w12_param_channel | 参数化重建：spec(线/过孔) -> HFSS 3D 模型(design variables) -> 求解 -> s4p -> 扫描表 | tools/workflows/run_param_channel.py | 1 | - |
| w13_log_conventions | 日志规范门：五类日志存在、字段齐全、旧记录祖父级豁免 | tools/workflows/check_log_conventions.py | 2 | PASS |
| w14_script_registry | 脚本登记门：tools/**/*.py 全部登记 class/runtime，且无失效条目 | tools/workflows/check_script_registry.py | 2 | PASS |
| w15_workflow_registry | 工作流登记门：config/workflows.json 的字段/入口/产物/门禁自洽，无孤儿脚本 | tools/workflows/check_workflow_registry.py | 2 | PASS |
| w16_param_semantics | 参数化/基线语义审查 | tools/workflows/audit_param_semantics.py | 1 | - |
| w17_param_constraints | 参数化建模约束审查（PM-01…PM-14） | tools/workflows/check_param_model_constraints.py | 1 | - |
| w18_metric_selftest | 参数化度量自检（合成用例） | tools/workflows/test_param_metrics.py | 1 | - |

## 5. 不再引用的数据

- 67 GHz 的 SDD21/SCD21（>30 GHz 受端口模型限制，见 ROUND_17 更正）
- 早期 SE 结果中的损耗数字（当时端口参考错误，见 ROUND_21）
- L 形弯折模型的 Zdiff（几何未连通，见 ROUND_32/33）
