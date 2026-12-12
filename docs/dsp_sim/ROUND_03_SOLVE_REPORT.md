# 攻坚目标 ROUND 03 汇报（端口删除 API 不对，重建未发生）

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| 副本上重建 1 个端口并只做校验 | 未完成：**删端口就失败了** | 下轮改用正确 API |

## 1. 本轮实际结果

复制工程（`.aedt` + `.aedb` 一起）后：

```
ports before: ['P1_N','P1_P','P2_N','P2_P']
delete P2_P failed: AttributeError        ← app.modeler.boundaries[name] 不存在
ports after delete: 仍是 4 个
create_ports_by_nets -> 0
ValidateCircuit: 0
errors: 13（其中 6 条为 P1_N/P2_N/P1_P/P2_P "failed to collect the port geometry"）
```

**旧端口没删掉，新端口也没建出来**，所以校验必然还是 0——本轮没有验证任何假设，
只是确认了"删除 API 用错"。

## 2. 已确认可用的取证方式（本轮收获）

- `settings.use_grpc_api = False` 后 `app.odesktop.GetMessages(app.project_name, app.design_name, 0)`
  **能拿到真实 `[error]` 文本**（这是前几轮一直缺的能力）；
- `app.odesign.ValidateCircuit()` 返回 0/1，与 baseline（1）对比可靠。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 删除旧端口 | port_list 减少 | **FAIL**（API 不对） |
| 重建端口 | 新端口带 Reference | 未发生 |
| 校验 | ValidateCircuit=1 | FAIL（0） |

## 5. 偏差与残余

| # | 残余 | 状态 |
|---|---|---|
| R61 | 端口 Reference 为空 → 网格失败 | OPEN（真因未变） |
| **R63** | 删除 3D Layout 端口的正确 API 未找到（`modeler.boundaries[name].delete()` 不可用） | OPEN |
| R30 | Zdiff 与校准 | OPEN |

## 5. 下一步

1. 查明删除端口的正确方式（候选：`app.modeler.delete(...)`、`app.oexcitation.Delete(...)`、
   或直接**新建工程**从头建端口，绕开删除）；
2. 采用 `create_edge_port(assignment=<trace 对象名>, edge_number=<n>,
   reference_primitive=<地对象名>, reference_edge_number=0)`——该签名已确认支持显式参考；
3. 判据：`ValidateCircuit()==1` 且消息窗口无 `[error]`。

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 工具 | `tools/workflows/rebuild_ports_validate.py`（删除失败，保留作证据） |
| 证据 | 本轮输出（13 条 error，含 6 条端口几何错误） |

## 7. 下一步

见 §5。

## 8. 收口清单

- 明确了"能拿到真实报错"的方法（GetMessages + 非 gRPC 包装）
- 确认删除端口 API 用错，未把它当作修复失败
- 下一步两条路径（查删除 API / 新建工程）