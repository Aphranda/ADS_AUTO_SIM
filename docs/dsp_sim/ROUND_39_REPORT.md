# ROUND 39 汇报（按 `docs/REPORT_TEMPLATE.md`）

Status: Draft v1.0
Domain: ADS_AUTO_SIM（体系）
Canonical: `docs/dsp_sim/ROUND_39_REPORT.md`
Related: `ROUND_38_REPORT.md`、`docs/dsp_sim/EVIDENCE_INDEX.md`
Date: 2026-12-12

---

## 0. 上轮“下一步”复议

| 上轮推荐 | 前提变化 | 结论 | 处置 |
|---|---|---|---|
| 重算 `loss_ratio=None` 的旧评分 | 无 | 采纳 | 关键两例已重算，其余标为“旧口径” |

## 1. 目标与范围

- 目标：消除索引里“字段缺失”的歧义，让每行要么有 G7，要么明确标注为旧口径。
- 不做：不跑仿真。

## 2. 做了什么

| 项 | 动作 | 结果 |
|---|---|---|
| 关键两例重算 | `d50iso`（50 mm）与 `d20`（20 mm）用 G7 重评分 | `loss_ratio` 1.039 / 0.899，全门 PASS |
| 历史标注 | 索引生成器对 `loss_ratio is None` 的行追加 “（旧口径，无 G7）” | ✅ |
| 索引重建 | `build_evidence_index.py` | 12 scores / 54 runs / 4 receipts |

## 3. 证据

| 文件 | Zdiff | loss_ratio | G7 |
|---|---|---|---|
| `d50iso_score.json` | 99.11 Ω | 1.039 | pass |
| `d20_score.json` | 96.03 Ω | 0.899 | pass |

其余 7 个历史评分（`diff_10mil`、`diff_67g`、`launch_2mm`、`ppL*` 等）在索引里带“旧口径”标记，不作为当前结论。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 索引覆盖 | 每个 score 都在索引中 | ✅ |
| 字段完整 | 当前引用的两例有 G7 | ✅ |
| 体系自检 | W7 83 项 0 失败 | ✅ |

## 5. 偏差与残余

| # | 残余 | 状态 | 复验判据 |
|---|---|---|---|
| R31/R32 | 短线去嵌未成 | OPEN（降级） | 时域拟合误差 <1 Ω |
| R29/R30 | 弯折几何 | OPEN | se_s11 ≤ −10 dB |
| R15 | 板卡数据丢失 | OPEN | — |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 工具 | `tools/workflows/build_evidence_index.py`（历史标注） |
| 索引 | `docs/dsp_sim/EVIDENCE_INDEX.md` |
| 证据 | `results/d50iso_score.json`、`results/d20_score.json`（重算） |

## 7. 下一步

1. 把“旧口径”的评分文件从 `results/` 移到 `results/legacy/`，让当前目录只放有效证据（索引同步）。
2. R32 时域去嵌或 R30 EDB 弯折（按 ROI 择一）。
3. 冒烟门 + W2 端到端复跑一次，确认体系端到端仍然可用。

## 8. 收口清单

- ☑ 当前引用证据有 G7
- ☑ 历史数据被显式标注
- ☑ 索引与数据一致（有机器覆盖检查）
