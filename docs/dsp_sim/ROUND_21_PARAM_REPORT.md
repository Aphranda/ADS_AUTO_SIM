# 长期目标 ROUND 21 汇报（核心差分线筛选 + 参数化模型 + 分类）

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| 看 SVG 后再定建模对象 | 用户要求：识别核心差分线并建参数化模型 + 分类 | 本轮完成 |

## 1. 筛选规则（写死在代码里，可复算）

`tools/workflows/run_core_pair_models.py`：

- 层：TOP / L4_ART（记录是否跨层 `layer_change`）；
- 中心距 14–22 mil、线宽 6–11 mil（板卡实际布线区间）；
- |对内不等长| ≤ 0.5 mm；
- 长度 ≥ 15 mm（排除扇出短线）；
- 排序：family 优先（D1_TX > D1_RX > CL > DIFFPAIR），其次按长度降序。

## 2. 核心差分线（8 对）与分类

| 对 | 层 | 家族 | 长度 | 长度档 | 线宽 | 边距 | 边距档 | 目标 |
|---|---|---|---|---|---|---|---|---|
| D1_TX3_IN | L4_ART | D1_TX | 24.15 | mid | 8.20 | 8.80 | tight | **95** |
| D1_RX1_OUT | L4_ART | D1_RX | 25.36 | mid | 7.20 | 9.80 | tight | — |
| D1_RX5_OUT | L4_ART | D1_RX | 24.07 | mid | 8.10 | 8.90 | tight | — |
| D1_RX2_OUT | TOP | D1_RX | 19.18 | short | 6.00 | 12.89 | wide | — |
| DIFFPAIR2 | L4_ART | DIFFPAIR | 42.63 | long | 7.47 | 9.54 | tight | **95** |
| DIFFPAIR8 | L4_ART | DIFFPAIR | 41.21 | long | 7.47 | 9.54 | tight | **95** |
| DIFFPAIR38 | L4_ART | DIFFPAIR | 40.70 | long | 7.37 | 13.77 | wide | — |
| DIFFPAIR30 | L4_ART | DIFFPAIR | 39.33 | long | 7.37 | 14.52 | wide | — |

汇总：L4_ART 7 / TOP 1；D1_TX 1 / D1_RX 3 / DIFFPAIR 4；mid 3 / short 1 / long 4；tight 5 / wide 3；目标 95 Ω 3 个，其余无表项。

## 3. 每对产出的模型

`projects/dsp_cpwg_baseline/layout/core_pairs/`：

- `<pair>_param_layout.json`（shapes/ports/metadata，含 `geometry_validation`）
- `<pair>_param_layout.dxf`
- `<pair>_param.svg`（可视化）

生成器：`tools/layout/generate_board_diff_layout.py`（通用：宽度/间距/长度/层/共面地/过孔围栏）。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 模型生成 | 8/8 status=ok，validation=passed | PASS |
| DXF/SVG | 每对均有 | PASS |
| 调度器门禁 | wf_w9_core_pairs verdict=PASS | PASS |
| 体系自检 | W7 113 项 | PASS |

## 5. 偏差与残余

| # | 残余 | 状态 | 复验判据 |
|---|---|---|---|
| R30 | 模型仍是直段，未含真实弯折/跨层 | OPEN | 用 board.dxf 中心线生成带拐角多边形 |
| R37 | 部分对（DIFFPAIR53/6）SVG 偏小（1.0 KB），疑似未包含全部图元 | OPEN | 与 DXF 图元数对齐 |
| — | 目标阻抗仅 3 对能在表里查到 | 记录 | 其余按 family 归类 |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 工作流 | `tools/workflows/run_core_pair_models.py`（W9） |
| 分类 | `tools/extract/classify_core_pairs.py` → `evidence/core_pairs_classified.json` |
| 生成器 | `tools/layout/generate_board_diff_layout.py` |
| 证据 | `runs/core_pair_models.json`、`runs/wf_w9_core_pairs_*.json` |

## 7. 下一步

1. 把 core_pairs 的直段模型接 W2/W3 求解，得到每对的 Zdiff（与 95 Ω 对照）；
2. 用 board.dxf 真实中心线替换直段（R30），补弯折/跨层；
3. 修 R37（SVG 图元不全）。

## 8. 收口清单

- 核心线有明确筛选规则与分类
- 每对都有参数化模型（JSON/DXF/SVG）
- 已工作流化（W9）并有门禁