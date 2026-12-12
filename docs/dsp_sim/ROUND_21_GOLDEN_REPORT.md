# 长期目标 ROUND 21 汇报（批量写入：3/3 lane 零失败）

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| 批量写入 lane | 前 3 条全部成功 | 继续剩余 5 条 |

## 1. 结果

对 TX1/TX2/TX3 的 golden 逐个建工程并 COM 写入：

```
TX1_HTX1_golden_layout:        written: 8  failed: 0
TX2_HTX2_golden_layout:        written: 8  failed: 0
TX3_D1_TX3_IN_golden_layout:   written: 8  failed: 0
```

每条 lane：4 个走线多边形 + 4 个过孔，**全部写入成功**，且跨层（L4_ART/TOP）也正常。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 多边形写入 | 每条 4/4 | PASS |
| 过孔写入 | 每条 4/4 | PASS |
| 跨层 lane | TX2 在 TOP 也成功 | PASS |

## 5. 偏差与残余

| # | 残余 | 状态 |
|---|---|---|
| R49 | 端口未写入 | OPEN |
| R30 | 求解与校准 | OPEN |
| — | 剩余 5 条 lane 未写（TX4–TX8） | 待批量 |

## 7. 下一步

1. 写完剩余 5 条（预计同样零失败）；
2. 端口写入：用 `layout_ops` 既有的 `add_edge_ports`/`add_pin_ports` 复用，不做新的猜测；
3. 建 setup + 扫频 + 求解 → Zdiff → 与 95 Ω 对照。

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 工具 | `tools/workflows/write_golden_com.py` |
| 工程 | `golden/run/TX1_HTX1_golden_layout.aedt` 等 3 个 |
| 证据 | 本轮输出（3× written: 8, failed: 0） |

## 7. 下一步

见 §5。

## 8. 收口清单

- 写入器在多个 lane 上稳定（3/3，零失败）
- 跨层 lane 验证通过
- 端口与求解是剩余两步