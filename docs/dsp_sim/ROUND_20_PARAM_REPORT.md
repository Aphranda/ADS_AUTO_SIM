# 长期目标 ROUND 20 汇报（板卡参数化 → SVG 流程）

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| 参数化建模工作流化 | 已在 W8 完成（TLF50 项目） | 本轮转回 **DSP 板卡**，把"参数化 + 出图"做成 W5 |

## 1. 目标

把"DSP 板卡 → 参数表 → SVG 可视化"做成一条可复跑的工作流，便于先看形状再建模。

## 2. 做了什么

W5（`run_board_intake.py`）从三步扩到六步：

```
extract -> stats -> schema -> dxf -> svg_top -> svg_l4
```

新增两个工具：
- `tools/extract/edb_to_dxf.py`（EDB 图元 → DXF，中心线 + 线宽，853 条折线）
- `tools/extract/render_dxf_svg.py`（DXF → SVG，按层着色、线宽即 stroke-width、支持 `--bbox` 局部放大）

## 3. 结果

| 阶段 | 结果 |
|---|---|
| extract | 52 个差分对 |
| stats | TOP 18 对 / L4 15 对（剔除 19 个异常对） |
| schema | `board_param_layout.json` |
| dxf | 853 条折线 |
| svg_top | 669 条折线（TOP） |
| svg_l4 | 142 条折线（L4_ART） |

调度器实跑：`run_workflow.py w5_board_intake` → **verdict PASS**。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 链路可跑 | 六阶段全 OK | PASS |
| 产物完整 | dxf + 两张 SVG 均生成 | PASS |
| 调度器门禁 | wf_w5_board_intake verdict=PASS | PASS |
| 体系自检 | W7 110 项 | PASS |

## 5. 偏差与残余

| # | 残余 | 状态 | 复验判据 |
|---|---|---|---|
| R30 | 用真实折线（含过渡/曲率）建模 | 数据与可视化已就绪 | 从 board.dxf 生成 layout JSON 并求解 |
| R36 | SVG 全板视图会把边缘退化图元裁掉（2–98 百分位） | 已记录 | 需要全板时用 `--bbox` 指定窗口 |
| — | 弯折段的曲率/taper 剖面 | 未提取 | 逐段角度/线宽/间距表 |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 工作流 | `tools/workflows/run_board_intake.py`（六阶段） |
| 工具 | `tools/extract/edb_to_dxf.py`、`tools/extract/render_dxf_svg.py` |
| 证据 | `evidence/board.dxf`、`board_top.svg`、`board_l4.svg`、`runs/board_intake.json` |
| 文档 | `docs/WORKFLOWS.md`（W5 章节） |

## 7. 下一步

1. 你看 SVG 后指出要改的窗口/层/局部；
2. 用真实中心线生成 layout JSON（Polygon 变宽带）→ AEDT → 求解，完成 R30；
3. 提取逐段曲率/线宽/间距剖面（R36 之后）。

## 8. 收口清单

- 板卡参数化到出图已是一条工作流（有门禁、有证据）
- SVG 可按层/窗口复现
- 下一步（真实折线建模）明确