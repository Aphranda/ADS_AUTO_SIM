# 攻坚目标 ROUND 08 汇报（子代理 agent-7 调研 + 一次快速实验）

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| 建端口后读 Reference | 已做：**仍为空** | 转向 EDB 建端口 |

## 1. 本轮实验（秒级）

在无端口的 `TX1_ports3.aedt` 上：

```
create_pin_port(name='TP2', x=43.7162, y=9.4488, top_layer='L4_ART')   # 不传 bottom_layer
ports after: ['TP2']
TP2 ref props: {'Reference': ''}     ← 依然为空
```

→ **去掉 bottom_layer 也没用**，`Reference` 仍为空。

## 2. 子代理 agent-7 的关键结论（有源码/文档出处）

1. **`Reference` 是"参考面（stackup 平面）"，不是 net**；空值 + 候选 0 = 终端几何与任何候选参考面**不相邻**；
2. **pyaedt 1.10 没有任何 API 能设置这个 `Reference`**（只有 `AddRefPort`/`AssignRefPort`，那是负终端/参考半径，不是它）
   → 我原先计划的 `reference_primitive=...` **不是修法**；
3. `create_pin_port` **没有参考层推断逻辑**，padstack 硬编码 `Padstacks:NoPad SMT East`，`CreatePin` 参数里**没有 net**；
   我们把 `bottom_layer` 设为 GND 层，等于把 pin 直接放到参考面上 → 没 gap → 候选为 0（推断）；
4. **EDB 层可直接建合法端口**，而且**本仓库已有先例**：
   `src/simads/hfss/ports.py:401` 就在调用 `edb.excitation_manager.create_edge_port_on_polygon(...)`。

## 3. 三个候选做法（agent-7 给出代码与出处）

| 方案 | 要点 | 备注 |
|---|---|---|
| **A. EDB 参考层端口** | `create_edge_port_on_polygon(polygon=…, terminal_point=[x,y](米!), reference_layer="GND")` | 推荐；终端点必须精确落在多边形边上 |
| B. AEDT 双终端 | `create_wave_port_from_two_conductors(assignment=[trace, gnd], edge_numbers=[…])` | `edge_number` 来自 `object.edges` / `edge_by_point` |
| C. Net 路线 | `create_ports_by_nets` 只要求 net 上有 trace/polygon | 我们返回 0 → 说明 trace 未归属 net |

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 实验可复现 | pin port 无参考 | PASS（已复现） |
| 修法有据 | 源码/文档 | PASS（agent-7） |
| 修复 | ValidateCircuit=1 | 未做 |

## 5. 偏差与残余

| # | 残余 | 状态 |
|---|---|---|
| R61 | 端口 Reference 为空 | OPEN（真因确认，修法改为 EDB） |
| R64 | 在 AEDT 内补端口的方案 | **放弃**（无 API 可设 Reference） |
| **R67** | 改用 EDB 建端口 | OPEN（下一步） |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 子代理 | agent-7 调研（源码行号 + 官方文档链接，已并入本文） |
| 实验 | pin port 无参考（本轮输出） |

## 7. 下一步

用**仓库已有的** EDB 端口接口（`simads/hfss/ports.py:401`）：
1. 复制板卡 EDB 到工作副本（只读源，不动原文件）；
2. 对 TX1 的两个网络，用 `create_edge_port_on_polygon(polygon=…, terminal_point=…(米), reference_layer="GND")` 各建 1 个端口；
3. 保存 → AEDT 打开 → `ValidateCircuit()` + `GetMessages`；
4. 判据：`ValidateCircuit()==1` 且无 `[error]`；通过后求解 → s4p → Zdiff。

## 8. 收口清单

- 实验证否了"去掉 bottom_layer 就能有参考"
- 修法从"AEDT 内补端口"改为"EDB 内建端口"，且仓库已有可复用代码
- 下一步动作具体到函数名与参数