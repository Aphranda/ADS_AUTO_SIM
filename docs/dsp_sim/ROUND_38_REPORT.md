# ROUND 38 汇报（按 `docs/REPORT_TEMPLATE.md`）

Status: Draft v1.0
Domain: ADS_AUTO_SIM（体系）
Canonical: `docs/dsp_sim/ROUND_38_REPORT.md`
Related: `ROUND_37_REPORT.md`、`docs/dsp_sim/EVIDENCE_INDEX.md`
Date: 2026-12-12

---

## 0. 上轮“下一步”复议

| 上轮推荐 | 前提变化 | 结论 | 处置 |
|---|---|---|---|
| R32：改时域拟合做去嵌 | 去嵌已连续 3 轮无结果，且不影响 ≥35 mm 的既有结论 | 按 ROI 降级 | 本轮转做“证据索引 + 状态账本”，把体系收敛 |

## 1. 目标与范围

- 目标：让 39 轮之后“哪些数字可信、哪些作废”一目了然，并让机器检查它不漂移。
- 不做：不跑仿真。

## 2. 做了什么

| 项 | 实现 | 结果 |
|---|---|---|
| 证据索引 | `tools/workflows/build_evidence_index.py` 自动生成 `docs/dsp_sim/EVIDENCE_INDEX.md` | ✅ 12 个 score、54 个 run、4 个 receipt |
| 索引内容 | §1 当前可用结论、§2 评分表、§3 最近运行、§4 收口凭证、§5 **不再引用的数据** | ✅ |
| 防漂移 | W7 审计新增 `evidence index coverage`：`results/` 下每个 score 必须出现在索引里 | ✅ |
| 状态账本 | `PROJECT_SYSTEM.md` 的里程碑表按现状重写（M0–M7） | ✅ |

## 3. 索引里的“当前可用结论”摘录

| 结论 | 数值 |
|---|---|
| 100 Ω 差分（w=8.5 / 9.0 / 10 mil，50 mm，10 GHz） | **100.63 / 100.00 / 99.11 Ω** |
| 短线（20 mm） | 96.03 Ω（偏低 ~4%，DSP-T08 限制引用） |
| 单端 10 mil | 50.4 Ω（历史口径） |
| 损耗（50 mm @10 GHz） | 实测 1.31 dB / 解析 1.27 dB（G7 通过） |
| 粗糙度影响 | 较光滑铜 +0.7 dB @10 GHz（乐观下界） |

并在 §5 明确列出**不再引用**的三类数据：67 GHz 的 SDD21/SCD21、早期 SE 损耗数字、L 形弯折的 Zdiff。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 索引覆盖 | 所有 score 都在索引中 | ✅ |
| 状态账本 | 与证据一致 | ✅ |
| 体系自检 | W7 82 项 0 失败 | ✅ |

## 5. 偏差与残余

| # | 残余 | 状态 | 复验判据 |
|---|---|---|---|
| R32 | ABCD 去嵌病态 | OPEN（降级） | 时域拟合误差 <1 Ω |
| R31 | 短线偏低 | OPEN（有契约约束） | 去嵌后 20 mm ≈ 99–100 Ω |
| R29/R30 | 弯折几何 | OPEN | se_s11 ≤ −10 dB |
| R15 | 板卡数据丢失 | OPEN | — |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 工具 | `tools/workflows/build_evidence_index.py` |
| 索引 | `docs/dsp_sim/EVIDENCE_INDEX.md` |
| 审计 | `tools/workflows/audit_system.py`（coverage check） |
| 账本 | `docs/dsp_sim/PROJECT_SYSTEM.md` §7 |

## 7. 下一步

1. 索引里的 `loss_ratio=None` 项（G7 前的旧评分）重算一遍，消除“字段缺失”。
2. R32 时域去嵌（若继续）。
3. R30 EDB 弯折（独立一轮）。

## 8. 收口清单

- ☑ 索引自动生成且有机器覆盖检查
- ☑ 状态账本与证据一致
- ☑ “不再引用”的数据被显式列出
