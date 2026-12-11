# ROUND 35 汇报（按 `docs/REPORT_TEMPLATE.md`）

Status: Draft v1.0
Domain: DSP_SIM
Canonical: `docs/dsp_sim/ROUND_35_REPORT.md`
Related: `ROUND_34_REPORT.md`、`docs/dsp_sim/PROJECT_SYSTEM.md`
Date: 2026-12-12

---

## 0. 上轮“下一步”复议

| 上轮推荐 | 前提变化 | 结论 | 处置 |
|---|---|---|---|
| R31：短线做 launch 去嵌，把 20 mm 拉回 99–100 Ω | 去嵌是研究级工作（需建 launch 模型或 TRL 校准件） | 修改 | 本轮先把**约束写进契约并用机器标记**，去嵌列为后续 |

## 1. 目标与范围

- 目标：让“短线阻抗不可直接引用”成为机器可判、流程可查的规则。
- 不做：不实现去嵌算法。

## 2. 做了什么

| 项 | 实现 | 结果 |
|---|---|---|
| 评分器标记 | `metrics.short_line_bias = (length_mm < 35)`；`score.json.notes` 写明“短线需去嵌” | ✅ |
| 契约 | `PROJECT_SYSTEM.md` 增加 **DSP-T08**：阻抗结论仅对 L ≥ 35 mm 有效 | ✅ |

## 3. 证据

| 项 | 值 |
|---|---|
| 20 mm 评分 | `metrics.short_line_bias = True` |
| notes | `length < 35 mm: pin-port launch biases Zdiff low by ~4%; de-embed before quoting` |
| 35/50 mm | `short_line_bias = False`（未标记） |

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 标记正确 | 20 mm 为 True，35/50 mm 为 False | ✅ |
| 契约可查 | DSP-T08 在体系文档里 | ✅ |
| 未夸大为“已去嵌” | 没有给出任何“修正后”的假数字 | ✅ |

## 5. 偏差与残余

| # | 残余 | 状态 | 复验判据 |
|---|---|---|---|
| R31 | 短线 Zdiff 偏低 ~4%（launch 电感） | OPEN（已标记 + 契约约束） | 去嵌后 20 mm 与 50 mm 差 ≤1% |
| R29/R30 | 弯折几何需 EDB 多边形 | OPEN | se_s11 ≤ −10 dB 的弯折模型 |
| R15/R21/R16 | 同前 | OPEN | — |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 评分器 | `tools/score_diff_cpwg_skrf.py`（`short_line_bias` + `notes`） |
| 契约 | `docs/dsp_sim/PROJECT_SYSTEM.md`（DSP-T08） |
| 证据 | `results/d20_check.json`（bias=True + note） |

## 7. 下一步

1. R31 去嵌：用 2 mm/50 mm 两条线拟合“端口串联 L + 理想线”，或用 20/35/50 三点拟合 launch 参数，给出修正后的 20 mm Zdiff。
2. R30：EDB 多边形弯折（独立一轮）。
3. 把 `short_line_bias` 接进 W2 的机读 checks（长度 <35 mm 时要求 `--deembed` 或直接拒跑阻抗结论）。

## 8. 收口清单

- ☑ 短线偏差被机器标记并写入契约
- ☑ 没有伪造“去嵌后”的数字
- ☑ 下一步给出具体去嵌方法
