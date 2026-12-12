# 长期目标 ROUND 09 汇报（过孔打通：padstack 实例，R38 关闭）

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| 查 via 图元为何为 0 | 已查清并修复 | R38 关闭 |

## 1. 根因

这块板卡的 EDB 里**根本没有 via 图元**：

```
primitive types: {'Path': 1092, 'Polygon': 159, 'Rectangle': 1}
via-like count: 0
```

过孔存在于 **padstack 实例**中：

```
edb.padstacks.instances: 7032
edb.padstacks.vias:      7032
edb.padstacks.get_via_instance_from_net('D1_TX1_IN-'): 2
```

## 2. 修复

`copy_board_geometry.py` 增加 padstack 实例提取：

- 对每个目标网络调用 `get_via_instance_from_net(net)`；
- 取 `position` → (x, y) mm；
- 直径优先取 padstack 定义中的 pad 尺寸，取不到则记 `default=0.3 mm` 并在记录里标注来源。

## 3. 结果（8 条 lane 重新生成）

| lane | pair | 多边形 | **过孔** | 最大面积误差 |
|---|---|---|---|---|
| TX1 | HTX1 | 4 | **4** | 0.019% |
| TX2 | HTX2 | 4 | **4** | 0.006% |
| TX3 | D1_TX3_IN | 4 | **4** | 0.015% |
| TX4 | DIFFPAIR60 | 2 | 0 | 0.003% |
| TX5 | DIFFPAIR19 | 4 | **4** | 0.009% |
| TX6 | DIFFPAIR59 | 2 | 0 | 0.003% |
| TX7 | DIFFPAIR17 | 4 | **4** | 0.016% |
| TX8 | HTX8 | 2 | 0 | 0.004% |

**规律自洽**：跨层（4 个多边形）的 4 条 lane 各有 4 个过孔（每网络 2 个），
单层（2 个多边形）的 3 条 lane 过孔为 0。说明提取与几何一致。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 过孔提取 | 跨层 lane 均非零 | PASS |
| 面积 1:1 | ≤0.5% | PASS（最差 0.019%） |
| 约束门 | 0 违规 | PASS（8/8） |
| 调度器 | w10 verdict=PASS | PASS |

## 5. 偏差与残余

| # | 残余 | 状态 |
|---|---|---|
| R38 | 过孔 | **关闭** |
| R44 | 部分过孔直径用默认 0.3 mm（padstack 定义未取到） | OPEN |
| R30 | golden 尚未求解/校准 | OPEN |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 代码 | `tools/layout/copy_board_geometry.py`（padstack 提取） |
| 产物 | `layout/lane_goldens/TX*_golden_layout.json`（含 via） |
| 证据 | `runs/lane_goldens.json` |

## 7. 下一步

1. 把过孔直径来源统一（`diameter_source`），必要时从 padstack 定义精确取；
2. golden 求解（W2/W3），得到 8 条 lane 的真实 Zdiff；
3. 用 golden 校准参数化模型（等效 Dk / 线宽），再谈绝对判定。

## 8. 收口清单

- 过孔根因查清（padstack 实例而非图元），已修复
- 8 条 lane golden 含过孔且面积 1:1
- 剩余（直径来源、求解、校准）已登记