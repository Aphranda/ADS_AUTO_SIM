# 长期目标 ROUND 23 汇报（SVG 渲染修正）

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| 呈现 core_pairs 的 SVG | 用户指出 **SVG 不对** | 已定位并修正渲染方式 |

## 1. 问题定位

上一版 SVG 由 `render_dxf_svg.py` 直接从 DXF 画：

- DXF 里金属是 `SOLID` 四边形、边界是 `LINE`，**没有线宽信息**，只能按 0.05 mm 描边；
- 24 mm 长的模型、0.2 mm 宽的走线 → 视觉上就是几根几乎看不见的发丝；
- 没有填充、没有端口标记、没有标题，和 TLF50 里那套图完全不是一个风格。

**结论：不是几何错，是渲染器选错了。**

## 2. 修正

新增 `tools/layout/render_layout_svg.py`，直接调用仓库自带导出器
`simads.exporters.svg.write_svg`（TLF50 那套图用的就是它）：

- 金属填充 + 分层配色（signal / gnd / boundary）；
- 端口用圆点 + `P1_P/P2_N` 标签；
- 自动按内容缩放，标题用 layout_id。

W9 的 SVG 阶段已改为调用它，8 条 DSP 出线重新出图（每张 3.3 KB，含 7 个 rect + 4 个端口标记）。

## 3. 顺带清理

删除 `layout/core_pairs/` 下不属于当前 8 条选中的旧文件（上一轮 family 选择遗留）。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 渲染正确 | 金属填充 + 端口 + 标签 | PASS |
| 一致性 | 与 TLF50 图同一导出器 | PASS |
| 工作流 | W9 重跑 8/8 ok | PASS |

## 5. 偏差与残余

| # | 残余 | 状态 | 复验判据 |
|---|---|---|---|
| R30 | 仍是直段模型（未含弯折/换层） | OPEN | 用 board.dxf 中心线生成多边形 |
| — | 上一版 `render_dxf_svg.py` 仍保留（用于 board 全板视图） | 保留 | 全板图仍用它 |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 渲染器 | `tools/layout/render_layout_svg.py` |
| 工作流 | `tools/workflows/run_core_pair_models.py`（svg 阶段改用它） |
| 产物 | `layout/core_pairs/*_param.svg`（8 张） |

## 7. 下一步

1. 你确认这版图（填充/端口/标签）是否合适；
2. 合适后跑 W2/W3 求 8 条 lane 的 Zdiff，对照 95 Ω；
3. R30：用真实中心线替换直段。

## 8. 收口清单

- SVG 问题定位到"渲染器选错"而非几何错
- 改用仓库导出器，风格与既有项目一致
- 旧文件已清理，避免混淆