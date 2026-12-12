# 长期目标 ROUND 02 汇报

Status: v1.0
Date: 2026-12-12
Related: `ROUND_01_PARAM_REPORT.md`

## 0. 上轮下一步复议

| 推荐 | 结论 | 处置 |
|---|---|---|
| 按 93/95 Ω 真实目标、用板卡参数跑参数化模型 | 采纳 | 本轮已完成 TOP 一档 |

## 1. 本轮动作

用板卡 TOP 层真实参数建模：**w = 9.65 mil、边距 9.35 mil（中心距 19 − 线宽 9.65）、长度 25 mm**，
10 GHz / 5 点 / MaxDeltaS 0.005 / 隔离求解。

## 2. 结果

| 项 | 值 |
|---|---|
| solve | 93.6 s |
| **Zdiff** | **99.81 Ω**（min 见 score） |
| loss_ratio（G7） | 1.153 |
| short_line_bias | true（25 mm < 35 mm，DSP-T08） |
| 门禁 | G3–G7 全 PASS |

## 3. 发现（需要下一轮定）

板卡 TOP 参数算出来是 **≈100 Ω**，而阻抗匹配表标注这些网络是 **93/95 Ω**（102 行里 93Ω 48、95Ω 48、100Ω 仅 6）。
两者不一致，可能原因：
1. 板上实际边距小于“中心距 − 线宽”的假设（例如两侧不对称或我按中线距减半宽算偏大）；
2. 93/95 Ω 行对应的是 L4 或其他层，而非 TOP；
3. 阻抗表是设计目标而非实测。

## 4. 证据

- `results/board_top_*.s4p`、`results/board_top_score.json`
- `runs/board_top_*.json`（solve 93.6 s）
- `evidence/diff_pairs_stats.json`（TOP：9.65 mil / pitch 19）

## 5. 下一步

1. 逐层核对阻抗表（按层/按网络族拆开），确认 93/95/100 各对应哪些层；
2. 用 EDB 精确量边距（当前用中心距−线宽近似）；
3. 再跑 L4 参数（7.47 mil / 17 pitch）做第二条对照。
