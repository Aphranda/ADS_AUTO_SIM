# 长期目标 ROUND 26 汇报（严格约束：参数化建模的基础）

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| 补弧段细分做 golden | 已完成（R40 关闭） | 面积校验 PASS |
| 用户要求：约束必须严格 | 采纳 | 新增严格约束门 R1–R7，并接入 W9 |

## 1. 弧段细分（R40 关闭）

`copy_board_geometry.py` 现在按 `PolygonData.arcs`（ArcData：center/radius/start/end/is_ccw）
逐段采样展平，弦长默认 5 µm。

- 单对（D1_TX1_IN）：**面积校验 PASS**（4/4 多边形在 0.5% 内）
- 全板（908 个多边形、TOP+L4）：**900/908 通过**，8 个失败集中在 GND 铺铜/电源层

## 2. 严格约束门（新增）

`tools/layout/check_layout_constraints.py`，七条规则、失败关闭：

| 规则 | 内容 |
|---|---|
| R1 | units 必须 mm |
| R2 | 多边形 ≥3 点、有限、\|coord\|<1e4 mm |
| R3 | 多边形面积 > 0 |
| R4 | `metadata.geometry_validation.status == passed` |
| R5 | 每条面积校验 `ok` 且 `rel_error ≤ 0.005` |
| R6 | 端口 ≥2，且端口所在层必须有多边形/矩形 |
| R7 | 参数范围：w/gap 0.02–3 mm，length 1–500 mm |

W9 已接入：每个模型生成后必须过这道门，否则状态记为 PARTIAL、整体 FAIL。

## 3. 本轮判定

| 模型 | 约束门 | 说明 |
|---|---|---|
| 8 条 DSP 出线（参数化直段） | **PASS** | 0 违规 |
| 单对 1:1 拷贝（D1_TX1_IN） | **PASS** | 面积误差 ≤0.5% |
| 全板 1:1 拷贝（908 多边形） | **FAIL** | R4 + 8 条 R5：GND 铺铜含孔洞（voids）未处理 |

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 规则完备 | 七条覆盖单位/几何/面积/端口/参数 | PASS |
| 失败关闭 | 违规即 FAIL，无默认通过 | PASS |
| 接入工作流 | W9 8/8 PASS | PASS |
| 体系自检 | W7 118 项 | PASS |

## 5. 偏差与残余

| # | 残余 | 状态 | 复验判据 |
|---|---|---|---|
| **R41** | 铺铜孔洞（PolygonData.holes）未参与面积校验 | OPEN | 全板面积校验 908/908 通过 |
| R38 | 过孔未纳入拷贝（本批无 via 层图元） | OPEN | 含换层对出现 via |
| R30 | 8 条 lane 的 golden 尚未批量生成 | OPEN | 8/8 `*_copy_layout.json` 过约束门 |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 约束门 | `tools/layout/check_layout_constraints.py` |
| 细分 | `tools/layout/copy_board_geometry.py`（arc tessellation） |
| 证据 | `runs/layout_constraints_pair.json`、`runs/layout_constraints_board.json`、`runs/core_pair_models.json` |
| 全板模型 | `layout/board_copy_layout.json`（5.5 MB）、`layout/board_copy.svg`（2 MB） |

## 7. 下一步

1. 处理 `PolygonData.holes`（R41），让全板 908/908 通过；
2. 8 条 lane 批量 golden（R30），全部过约束门；
3. 用 golden 校准参数化模型（拟合等效 Dk/线宽），之后才允许做绝对判定。

## 8. 收口清单

- 严格约束门已建立并接入工作流（失败关闭）
- R40 关闭（弧段细分，单对面积 PASS）
- 全板失败原因定位到孔洞（R41），并如实记为 OPEN