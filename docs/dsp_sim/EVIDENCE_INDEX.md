# 证据索引（自动生成）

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
| 粗糙度影响（0.8 µm） | **较光滑铜 +0.7 dB @10 GHz** | 模型为乐观下界 |

## 2. 评分结果（results/）

| 文件 | 候选 | Zdiff (Ω) | SDD11 (dB) | SDD21 (dB) | loss_ratio | 判定 |
|---|---|---|---|---|---|---|
| d20_score.json | d20 | 96.03 | -17.81 | -0.46 | 0.899 | PASS |
| d35_score.json | d35 | 100.56 | -18.37 | -1.18 | 1.335 | PASS |
| d50iso_score.json | d50iso | 99.11 | -19.04 | -1.31 | 1.039 | PASS |
| diff_10mil_score.json | diff_10mil_w10_s10p5 | 99.22 | -12.25 | -2.99 | None | FAIL (旧口径，无 G7) |
| diff_67g_w8p5_score.json | diff_67g_w8p5 | 100.62 | -13.49 | -7.4 | None | FAIL (旧口径，无 G7) |
| diff_ds005_score.json | diff_ds005 | 99.11 | -19.04 | -1.31 | None | PASS (旧口径，无 G7) |
| diff_e2e_score.json | diff_e2e_w10 | 98.11 | -19.63 | -1.37 | None | PASS (旧口径，无 G7) |
| launch_2mm_score.json | launch_2mm | 97.9 | -26.33 | -0.05 | None | PASS (旧口径，无 G7) |
| ppL2_score.json | ppL2 | 18.35 | -0.27 | -93.86 | 31.522 | FAIL |
| ppL_score.json | ppL | 1087.67 | -1.26 | -28.66 | 17.812 | FAIL |
| rep1_score.json | rep1 | 96.03 | -17.81 | -0.46 | 0.899 | PASS |
| rep2_score.json | rep2 | 96.03 | -17.81 | -0.46 | 0.899 | PASS |

## 3. 运行记录（runs/，共 54 个）

只列最近 10 个；完整列表见目录。

| 文件 | 状态 | solve_s |
|---|---|---|
| wf_neg_20261211-234427.json | FAIL | 0.1 |
| wf_w0_contracts_20261211-234424.json | PASS | 0.1 |
| wf_w0_contracts_20261212-000534.json | PASS | 0.1 |
| wf_w0_contracts_20261212-003443.json | PASS | 0.1 |
| wf_w0_contracts_233841.json | PASS | 0.1 |
| wf_w2_build_solve_export_20261212-003738.json | FAIL | 28.5 |
| wf_w2_build_solve_export_20261212-003822.json | FAIL | 28.7 |
| wf_w6_receipt_20261212-003139.json | PASS | 0.1 |
| wf_w7_system_audit_20261212-003224.json | PASS | 0.1 |
| wf_w7_system_audit_20261212-005440.json | PASS | 0.1 |

## 4. 收口凭证（receipts/，共 4 个）

| 凭证 | 判定 | 复核人 |
|---|---|---|
| diff_67g_w8p5.receipt.json | PASS | cross-check:agent-2 |
| w10_s10.5.receipt.json | PASS | self:round-16 |
| w8.5_s10.5.receipt.json | PASS | self:round-16 |
| w9_s10.5.receipt.json | PASS | self:round-16 |

## 5. 不再引用的数据

- 67 GHz 的 SDD21/SCD21（>30 GHz 受端口模型限制，见 ROUND_17 更正）
- 早期 SE 结果中的损耗数字（当时端口参考错误，见 ROUND_21）
- L 形弯折模型的 Zdiff（几何未连通，见 ROUND_32/33）
