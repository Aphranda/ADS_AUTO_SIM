# 攻坚目标 ROUND 07 汇报（端口的秒级回读通路摸清）

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| 建端口后立即回读 Reference | 通路已摸清 | 下一轮落地判据 |

## 1. 本轮证据

```
--- before: ports=[]
   boundaries type: list
pin port created
--- after pin: ports=['TP1']
    TP1 read failed: TypeError            ← 误区：app.boundaries 是 list，不能 [name]
create_edge_port failed: AttributeError 'function' object has no attribute 'get'
objects_by_net() missing 1 required positional argument: 'net'
```

三条 API 事实（本轮收获）：
1. `app.boundaries` 是 **list**，要遍历按 `name` 匹配；
2. `app.modeler.objects_by_net` 是**函数**，必须传网络名：`objects_by_net('D1_TX1_IN-')`；
3. `create_edge_port` 需要 `assignment` 为对象名（不能传 net 索引结果）。

## 2. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 建端口 | TP1 创建成功 | PASS |
| 读 Reference | 遍历 boundaries 读 props | 未完成（API 用法刚修正） |
| 校验 | ValidateCircuit=1 | 未做 |

## 3. 偏差与残余

| # | 残余 | 状态 |
|---|---|---|
| R66 | 建端口后秒级回读 Reference | 通路已明确，未跑通 |
| R64 | 带参考地的端口 | OPEN |

## 4. 下一步（下一轮直接执行）

```python
for b in app.boundaries:            # list，不是 dict
    if b.name == 'TP1':
        props = b.props
        print(props.get('Reference'), props.get('Reference/Choices'))
objs = app.modeler.objects_by_net('D1_TX1_IN-')   # 需要参数
```

判据：`Reference` 非空 → 说明 pin port 可用；为空 → 改
`create_edge_port(assignment=objs[0], edge_number=<端面边>, reference_primitive='gnd_l3')`。

## 5. 提交与凭证

| 类型 | 路径 |
|---|---|
| 工具 | `tools/workflows/port_readback.py`（建端口 + 读回，含本轮 API 教训） |
| 证据 | 本轮输出（TP1 创建成功、边界为 list、objects_by_net 需参数） |

## 6. 下一步

见 §4。

## 7. 收口清单

- 端口的"创建"已验证可行（TP1）
- 三个 API 用法错误被纠正并记录
- 下一轮可直接跑出"Reference 是否为空"的判定