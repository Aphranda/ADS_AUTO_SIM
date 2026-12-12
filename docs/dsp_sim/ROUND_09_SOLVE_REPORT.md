# 攻坚目标 ROUND 09 汇报（确认 EDB 建端口是唯一有"参考面"的路径）

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| 转向 EDB 建端口 | 已读仓库既有实现，确认可行 | 下轮实施 |

## 1. 本轮证据

1. 仓库 `src/simads/hfss/ports.py:378-429` **已在用 EDB 建端口**，调用形态：
   ```python
   edb.excitation_manager.create_edge_port_on_polygon(
       polygon=signal_primitive, reference_polygon=gnd_primitive,
       terminal_point=..., reference_point=..., port_name=...,
       port_impedance=50.0, force_circuit_port=False)
   port._hfss_port_property.reference_name = ...   # ← 这里才是设置 Reference 的地方
   ```
2. AEDT 侧探测：`app.boundaries` 里**没有**地对象（"gnd_l3/gnd_l2" 是 modeler 图元，不是 boundary），
   且上轮建的 TP2 未保存（工程里没有端口）。
3. `modeler` 只有 `objects_by_layer / objects_by_net / objects_by_polygon`，无边界级 API。

## 2. 判读

- 在 AEDT 侧，"参考面"没有可写入口（agent-7 结论一致）；
- 在 **EDB 侧**，`create_edge_port_on_polygon(..., reference_polygon=...)` + `reference_name`
  是**唯一能显式指定参考的路径**，且仓库已有可复用实现。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 参考面可写 | AEDT 侧 | **否**（无 API） |
| 参考面可写 | EDB 侧 | **是**（仓库已有代码） |
| 修复 | ValidateCircuit=1 | 未做 |

## 5. 偏差与残余

| # | 残余 | 状态 |
|---|---|---|
| R67 | EDB 建端口 + 显式参考 | OPEN（下轮实施） |
| R61 | 端口无参考面 | 修法已确定 |

## 5. 下一步（具体）

1. `shutil.copytree` 板卡 `.aedb`（源文件只读）；
2. `Edb(副本, isreadonly=False)`，对 TX1 两个网络的图元各建 1 个
   `create_edge_port_on_polygon(polygon=…, reference_polygon=<L4 下方地多边形>, terminal_point=…(米))`；
3. `edb.save()` → `Hfss3dLayout` 打开 → `ValidateCircuit()` + `GetMessages`；
4. 判据：`ValidateCircuit()==1` 且无 `[error]`。

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 参考实现 | `src/simads/hfss/ports.py:378-429` |
| 证据 | 本轮探测输出（无地 boundary、TP2 未保存） |

## 7. 收口清单

- 明确了"参考面只能在 EDB 侧写"（AEDT 侧无入口）
- 找到了仓库内可复用的 EDB 端口代码
- 下一步动作可直接照抄该实现