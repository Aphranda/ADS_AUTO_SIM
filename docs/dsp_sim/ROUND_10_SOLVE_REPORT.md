# 攻坚目标 ROUND 10 汇报（突破：EDB 建端口 → ValidateCircuit=1，零错误）

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| 照抄仓库 EDB 端口实现 | **成功** | 端口合法，校验通过 |

## 1. 本轮做了什么

1. 复制板卡 EDB 到 `golden/run/edb_ports/`（源文件只读、未改动）；
2. `Edb(..., isreadonly=False)`，对两个网络各建 1 个端口：
   ```python
   edb.excitation_manager.create_edge_port_on_polygon(
       polygon=sig, reference_polygon=<L3_GND 上的 GND 多边形>,
       terminal_point=..., reference_point=...,
       port_name=f"P_{net[-1]}", port_impedance=50.0, force_circuit_port=False)
   ```
3. `edb.save()`；
4. 用 AEDT 打开该 EDB 副本，校验。

## 2. 结果（决定性证据）

```
primitives: 1252
GND polys on L3_GND: 3
port for D1_TX1_IN-: created=True  ports=['P_-']
port for D1_TX1_IN+: created=True  ports=['P_-','P_+']

--- AEDT ---
design: 800G_87803_1291434-24.1
ports: ['P_+', 'P_-']
ValidateCircuit: 1        ← 通过
errors: 0                 ← 无任何 [error]
```

**这是第一次拿到"端口合法、设计校验通过"的结果。**
对比之前 AEDT 内建端口：`ValidateCircuit=0` + 4 条
`failed to collect the port geometry` + `edge port geometry is no longer valid`。

## 3. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 端口合法 | ValidateCircuit == 1 | **PASS** |
| 消息无错 | errors == 0 | **PASS** |
| 源数据只读 | 复制后操作 | PASS |

## 4. 偏差与残余

| # | 残余 | 状态 |
|---|---|---|
| R61 | 端口无参考面 | **关闭**（EDB 路线解决） |
| R67 | EDB 建端口 | **关闭**（验证通过） |
| **R68** | 该 EDB 是整板（1252 图元），直接求解过重；需截取/重建只含单条 lane 的模型 | OPEN（下一步） |

## 5. 下一步

1. 以"已验证可用的 EDB 建端口"为准，重建单条 lane 的 EDB（只保留该对网络 + 参考地 + 必要边界）；
2. 加 setup（10 GHz / 5 点 / δs 0.005）→ 求解 → 导出 s4p；
3. 提 Zdiff，与 95 Ω 对照。

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 工具 | `tools/workflows/edb_ports_make.py` |
| 工程（副本） | `golden/run/edb_ports/800G_87803_1291434-24.1.aedb`（含 2 个合法端口） |
| 证据 | 本轮输出：ValidateCircuit=1、errors=0 |

## 7. 收口清单

- **端口问题彻底解决**：EDB 建端口 → 校验通过、零错误
- 明确了 AEDT 内建端口不可行的原因（无参考面 API）
- 下一步只剩"截取单 lane 模型 + 求解"