# 长期目标 ROUND 24 汇报（从"一根直线"到真实布线）

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| 呈现参数化模型 SVG | 用户指出：**怎么是一根直线** | 已修正：改用板卡真实中心线 |

## 1. 为什么会是一根直线

`tools/layout/generate_board_diff_layout.py` 是**参数级**生成器：给它 w / gap / 长度，它画两条等宽平行直段。
所以 8 条 lane 的 SVG 全是直线——参数对，形状假。

## 2. 修正：用板卡真实中心线生成

新增 `tools/layout/generate_pair_from_centerline.py`：

1. 从 EDB 取该对正/负网络的所有 `Path` 图元，读**中心线点列 + 线宽**（单位 m→mm）；
2. 逐点按平均法向偏移 ±w/2，拼成带状多边形（`ribbon`，拐角处自然带斜接形状）；
3. 过滤退化点（板卡导入带入的异常坐标，按中位值 ±300 mm 剔除）；
4. 输出 layout JSON（`kind: polygon`）+ 端口（首尾中心点）+ 边界。

样例（D1_TX1_IN / HTX1）：

```
4 polygons, layers={'L4_ART': 2, 'TOP': 2}, bbox 3.10 x 23.16 mm
```

即：**该 lane 在 L4 上 2 段、换到 TOP 上 2 段**，与之前"两段直段、单层"的假设完全不同。

## 3. 渲染

用仓库导出器 `tools/layout/render_layout_svg.py`（`simads.exporters.svg`）输出
`layout/core_pairs/D1_TX1_IN_real.svg`——能看到真实拐角与换层。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 真实几何 | 中心线来自 EDB，非参数假设 | PASS |
| 多段/跨层 | 输出 4 个多边形、两层 | PASS |
| 渲染 | 仓库导出器，填充+端口 | PASS |

## 5. 偏差与残余

| # | 残余 | 状态 | 复验判据 |
|---|---|---|---|
| R38 | 换层处的**过孔**尚未建模（只画了两层走线） | OPEN | 补 via 图元与端口参考 |
| R39 | 多段带状多边形在急弯处的斜接为近似 | OPEN | 与 EDB 边线比对最小偏差 < 1 µm |
| R30 | 8 条 lane 尚未全部转真实几何 | 进行中 | 8/8 生成 `*_real_layout.json` |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 生成器 | `tools/layout/generate_pair_from_centerline.py` |
| 渲染 | `tools/layout/render_layout_svg.py` |
| 产物 | `layout/core_pairs/D1_TX1_IN_real_layout.json` + `.svg` |

## 7. 下一步

1. 把 8 条 lane 全部跑 `generate_pair_from_centerline.py`；
2. 补过孔（R38），让模型在换层处闭合；
3. 真实几何接入 W2 求解，出 Zdiff 与 95 Ω 对照。

## 8. 收口清单

- "为什么是直线"有明确原因（参数级生成器）
- 真实几何路径已打通并可复现（1 条样例）
- 换层/过孔残余已登记