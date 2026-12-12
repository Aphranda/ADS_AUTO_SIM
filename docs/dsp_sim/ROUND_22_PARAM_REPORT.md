# 长期目标 ROUND 22 汇报（核心 = DSP 出线 D1_TX1..8）

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| 按 family 选核心对 | 用户指正：**DSP 出线才是核心** | 改为按网络名 `D1_TX<n>_IN` 选取 |

## 1. 判据：核心线 = DSP 发送端到信道的差分对

从网络名识别（EDB 的 differential pair 命名不可靠，很多被自动命名为 `DIFFPAIR*`）：

| 平台 | 网络名模式 | 含义 |
|---|---|---|
| DSP TX | `D1_TX<n>_IN±` | 芯片出线（本轮核心） |
| DSP RX | `D1_RX<n>_OUT±` | 芯片收线 |
| CL 组 | `CL<n>_ON/OP`、`CL<n>_IN/IP` 等 | 连接器侧短扇出 |

W9 改为 `--net-pattern D1_TX[0-9]+_IN`，命中 8 对（lane 1–8）。

## 2. 8 条 DSP 出线（全部 95 Ω 目标）

| lane | pair | 层 | 线宽 | 边距 | 长度 | 长度档 |
|---|---|---|---|---|---|---|
| TX1 | HTX1 | L4_ART | 8.20 | 8.80 | 24.86 | mid |
| TX2 | HTX2 | TOP | 7.86 | 8.70 | 18.90 | short |
| TX3 | D1_TX3_IN | L4_ART | 8.20 | 8.80 | 24.15 | mid |
| TX4 | DIFFPAIR60 | TOP | 9.72 | 9.28 | 18.08 | short |
| TX5 | DIFFPAIR19 | L4_ART | 8.20 | 8.80 | 24.08 | mid |
| TX6 | DIFFPAIR59 | TOP | 9.72 | 9.28 | 18.00 | short |
| TX7 | DIFFPAIR17 | L4_ART | 8.20 | 8.80 | 24.00 | mid |
| TX8 | HTX8 | TOP | 9.72 | 9.28 | 17.92 | short |

**结构清晰**：4 条走 L4（8.20/8.80 mil，约 24 mm）+ 4 条走 TOP（9.72/9.28 mil，约 18 mm），TX2 例外（TOP 7.86/8.70）。

分类汇总：`by_layer {L4:4, TOP:4}`、`by_target {95Ω:8}`、`by_direction {chip_tx:8}`、`lanes [1..8]`。

## 3. 每条的参数化模型

`projects/dsp_cpwg_baseline/layout/core_pairs/<pair>_param_layout.json|.dxf|.svg`，
由 `tools/layout/generate_board_diff_layout.py` 生成（可配宽度/间距/长度/层/共面地/过孔围栏）。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 选取完整 | lane 1–8 全部命中 | PASS（8/8） |
| 模型生成 | 8/8 ok，geometry_validation=passed | PASS |
| 调度器门禁 | wf_w9_core_pairs verdict=PASS | PASS |
| 体系自检 | W7 114 项 | PASS |

## 5. 偏差与残余

| # | 残余 | 状态 | 复验判据 |
|---|---|---|---|
| R30 | 直段模型，未含真实弯折/换层 | OPEN | 用 board.dxf 中心线生成多边形 |
| R37 | 个别 SVG 图元偏少 | OPEN | 与 DXF 图元数对齐 |
| — | TX2 线宽（7.86）与同层其他 3 条（9.72）不同 | 待确认 | 核对板卡是否有意收窄 |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 工作流 | W9（args 改为 net-pattern） |
| 分类 | `evidence/core_pairs_classified.json`（含 lane/direction） |
| 模型 | `layout/core_pairs/`（8 组三件套） |

## 7. 下一步

1. 对这 8 条跑 W2/W3 求 Zdiff，与 95 Ω 逐条对照（同一 Dk 口径）；
2. 把 board.dxf 的真实中心线（含弯折/换层）替代直段（R30）；
3. 确认 TX2 线宽差异。

## 8. 收口清单

- 核心定义与判据明确（DSP TX 出线）
- 8 条 lane 全部建模并分类
- 已工作流化且门禁通过