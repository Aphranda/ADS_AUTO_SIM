# 长期目标 ROUND 25 汇报（复习参数化建模：能否 1:1 复刻）

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| 用真实中心线近似 | 用户要求：应当能**一比一复刻** | 改为直接拷贝 EDB 多边形轮廓 |

## 1. 复习结论：仓库的 layout 抽象本来就够 1:1

`simads.geometry` 的 `Layout / Boundary / Rect / Polygon / Via / Port` + `metadata`，
以及 `replace_hfss3dlayout_layout_primitives.py`（写回 AEDT）——这套东西足以表达：
多边形轮廓、过孔、端口、层、参考地、甚至 feature 语义。

**所以"1:1 复刻"的关键不是 schema，而是几何来源**：
- 之前用"中心线 + 线宽"重建（`generate_pair_from_centerline.py`）→ 必然近似；
- 正确做法是直接取 **EDB 的 `primitive.polygon_data` 轮廓点**（已含圆角/端帽的外形）。

## 2. 本轮实现

新增 `tools/layout/copy_board_geometry.py`：

1. 遍历指定网络的所有图元，取 `polygon_data.points`（m→mm）；
2. 同时抓取过孔（类型 `Via` 的坐标/直径）；
3. 用**多边形面积 vs EDB 面积**做 1:1 保真校验（shoelace）。

TX1 实跑（`D1_TX1_IN±`）：

```
4 polygons, 0 vias
L4_ART: 4.538876 mm² (EDB) vs 4.420292 mm² (polygon) → 误差 2.61%
TOP   : 0.143353 mm²  vs 0.102321 mm²  → 误差 28.6%
```

**校验失败 → 说明还不能算 1:1。**

## 3. 失败原因（已定位）

`polygon_data.points` 只给**顶点**，不含圆弧细分：走线端帽/圆角被当成直线弦，
所以面积偏小——短线（TOP 段仅 3 mm）受影响最大（28.6%）。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 几何来源正确 | 直接取 EDB 轮廓而非重建 | PASS |
| 1:1 保真 | 面积误差 ≤ 0.5% | **FAIL**（2.6% / 28.6%） |
| 失败可见 | 校验内置在生成物 metadata | PASS |

## 5. 偏差与残余

| # | 残余 | 状态 | 复验判据 |
|---|---|---|---|
| **R40** | 圆弧未细分导致面积偏差 | OPEN | 面积误差 ≤ 0.5% |
| R38 | 过孔未纳入（本对无 via） | OPEN | 含换层的对能看到 via |
| R39 | 斜接近似（已被 R40 覆盖） | 合并 | — |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 工具 | `tools/layout/copy_board_geometry.py` |
| 产物 | `layout/core_pairs/D1_TX1_IN_copy_layout.json` + `.svg` |
| 校验 | `metadata.geometry_validation.area_checks` |

## 7. 下一步

1. **R40**：改用能细分圆弧的接口（`polygon_data` 展平 / `edb.modeler` 的 tessellation），
   目标面积误差 ≤ 0.5%；
2. 通过后对 8 条 DSP 出线批量执行，产出 `<pair>_copy_layout.json`；
3. 再把 copy 模型写回 AEDT 求解（`replace_hfss3dlayout_layout_primitives.py`）。

## 8. 收口清单

- 明确了 1:1 的正确路径（EDB 轮廓，而非中心线重建）
- 实现了拷贝工具并内置保真校验
- 诚实记录校验未通过及其原因（圆弧未细分）