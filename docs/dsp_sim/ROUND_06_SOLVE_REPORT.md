# 攻坚目标 ROUND 06 汇报（端口几何 API 摸清；下一步改为"重建即验参考"）

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| 几何预筛端面边 | 先摸清 primitive API | 采集完成 |

## 1. 本轮证据（API 探测）

```
modeler attrs: ['_init_prims', '_primitives', 'cleanup_objects',
                'objects_by_layer', 'objects_by_net', 'objects_by_polygon']
_primitives -> TypeError: object of type 'Modeler3DLayout' has no len()
```

结论：
- `modeler._primitives` **不可直接当容器用**（1.10 里它的语义变了）；
- 可用的是 **`objects_by_layer` / `objects_by_net` / `objects_by_polygon`** 三个索引。

## 2. 判读与策略调整

与其在"已有工程上删端口、猜边号"（已证明会超时），不如**回到写入器、一次性建对**：

1. 用 `objects_by_net` 拿到每条走线的对象名；
2. 建端口后**立刻回读 `Reference` 是否为空**（几毫秒），而不是靠"求解后发现没数据"；
3. 若为空，立刻换另一种端口类型/参考层再试（每次只改一个变量）。

这样每轮验证成本从"分钟级求解"降到"秒级回读"。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| API 摸清 | 有可用的对象索引 | PASS（objects_by_net 等） |
| 建端口 | Reference 非空 | 未验证 |

## 5. 偏差与残余

| # | 残余 | 状态 |
|---|---|---|
| R64 | 建带参考地的端口 | OPEN |
| R65 | 边号盲试不可行 | 已确认（超时） |
| **R66** | 缺少"建端口后立即回读 Reference"的快速判据 | OPEN（下一步实现） |

## 5. 下一步

写一个"建端口 + 立即回读"的最小脚本：
- 取 `objects_by_net['D1_TX1_IN-']` 的对象名；
- `create_pin_port(...)` 后读该端口的 `Reference` 属性与候选列表；
- 若为空，改 `create_edge_port(..., reference_primitive='gnd_l3')` 再读；
- 全过程不求解，秒级给出"哪种建法能得到非空参考"。

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 证据 | 本轮 API 探测输出 |

## 7. 下一步

见 §5。

## 8. 收口清单

- 摸清了可用的对象索引 API（R66 的前置）
- 明确放弃"盲试边号"（已超时一次）
- 下一步把验证成本从分钟级压到秒级