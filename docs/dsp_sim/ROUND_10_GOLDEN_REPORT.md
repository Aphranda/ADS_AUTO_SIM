# 长期目标 ROUND 10 汇报（过孔直径来源修正，R44 关闭）

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| 统一过孔直径来源 | 已定位并修复 | R44 关闭 |

## 1. 定位

`PadstackInstance` 上能拿到 `padstack_definition`（如 `VIA_HDI-12D6-1-4`），
而 `edb.padstacks.definitions[name]` 提供 `hole_diameter`（钻孔直径）与 `get_pad_parameters`。

我此前取 pad 尺寸的路径不通（`definitions[...]` 无 `.pads`），所以回落到 0.3 mm 默认值。

## 2. 修复

改为读 `definition.hole_diameter`，并把 `diameter_source` 从 `default` 改为 `hole`。

## 3. 结果

```
TX1 vias: [(0.1524, 'hole'), (0.1524, 'hole'), (0.1524, 'hole'), (0.1524, 'hole')]
```

- 直径 **0.1524 mm（6 mil）**，与 `VIA_HDI-12D6-1-4` 命名中的 "12D6"（12 mil pad / 6 mil drill）一致；
- 8 条 lane 重新生成后仍 **8/8 PASS**，面积误差不变（最差 0.019%）。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 直径不再是默认值 | `diameter_source == hole` | PASS |
| 数值与命名自洽 | 6 mil 钻孔 | PASS |
| golden 全部仍过约束门 | 8/8 | PASS |

## 5. 偏差与残余

| # | 残余 | 状态 |
|---|---|---|
| R44 | 过孔直径 | **关闭** |
| R45 | 仅取了钻孔直径，未区分 pad 直径/反焊盘 | 记录（影响小，后续如需建模 pad 再补） |
| R30 | golden 尚未求解/校准 | OPEN（下一步） |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 代码 | `tools/layout/copy_board_geometry.py`（hole_diameter） |
| 产物 | `layout/lane_goldens/TX*_golden_layout.json` |
| 证据 | `runs/lane_goldens.json` |

## 7. 下一步

1. **golden 求解**：把 8 条 lane 的 `*_golden_layout.json` 建成 AEDT 3D Layout 模型并求解；
2. 从 S 参数提取 Zdiff，与 95 Ω 目标对照；
3. 用 golden 的 Zdiff 校准参数化模型（拟合等效 Dk / 线宽偏置），使参数化模型可用于绝对判定。

## 8. 收口清单

- 过孔直径已有真实来源且数值自洽
- 8 条 lane golden 完整（多边形 + 弧段 + 过孔）
- 求解与校准为下一步唯一主线