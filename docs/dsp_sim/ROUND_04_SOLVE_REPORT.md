# 攻坚目标 ROUND 04 汇报（端口已删除成功；按网络建端口失败）

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| 用 `app.delete_port` 删端口 | **成功，4/4 删除** | 下一步建端口 |

## 1. 本轮证据

```
ports before: ['P1_N','P1_P','P2_N','P2_P']
deleted P1_N / P1_P / P2_N / P2_P      ← app.delete_port 有效
ports after: []
create_ports_by_nets(['D1_TX1_IN-','D1_TX1_IN+']) -> 0   ← 未创建任何端口
ValidateCircuit: 0
errors: 1 → "No excitations are defined."
```

结论：
- **删除 API 已确认可用**（R63 关闭）；
- `create_ports_by_nets` **不能用于本设计**——它依赖元件引脚/焊盘，而我们的网络没有 component pin
  （板卡几何是从 EDB 逐多边形拷贝的，没有元件实例）。

## 2. 判读

必须用 `create_edge_port(assignment=<trace 对象>, edge_number=<n>,
reference_primitive=<地对象>, reference_edge_number=0)` 显式建端口：
- `assignment` = 走线多边形对象名（如 `D1_TX1_IN-_0`）；
- `reference_primitive` = 地对象名（`gnd_l3` 或 `gnd_l2`）；
- `edge_number` 需要选到**走线端面所在的那条边**。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 删除端口 | port_list 为空 | **PASS** |
| 重建端口 | 新端口带 Reference | FAIL（本方式不适用） |
| 校验 | ValidateCircuit=1 | FAIL（0，No excitations） |

## 5. 偏差与残余

| # | 残余 | 状态 |
|---|---|---|
| R63 | 删除端口 API | **关闭** |
| **R64** | 需用 `create_edge_port` 显式指定端面边号 + 参考地对象 | OPEN |
| R61 | 端口 Reference 为空（真因） | OPEN（修法即 R64） |

## 5. 下一步

1. 枚举走线多边形的边（`app.modeler` 3D Layout 的 primitive 对象 API；
   注意 `modeler.primitives` 在 1.10 已弃用，需用 `_primitives` 或 `app.modeler.objects`）；
2. 选**端面边**（中点最接近端口坐标的边），用 `create_edge_port(..., reference_primitive='gnd_l3')` 建；
3. 判据：`ValidateCircuit()==1` 且无 `[error]`。

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 工具 | `tools/workflows/rebuild_ports_v2.py` |
| 工程 | `golden/run/TX1_ports3.aedt`（端口已清空，可作为"干净重建"起点） |

## 7. 下一步

见 §5。

## 8. 收口清单

- 删端口这步确认可用（4/4）
- 按网络建端口的方式被证否（无元件引脚）
- 只剩"选对端面边 + 显式参考地"这一件事