# 长期目标 ROUND 19 汇报（COM 写入成功：4/4 多边形）

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| 用 COM 写多边形 | **成功写入 4/4** | R48 对多边形已解决 |

## 1. 结果

`write_golden_com.py`（切 COM：`settings.use_grpc_api = False`）写 TX1 golden：

```
layout: 4 polygons, 4 vias, 4 ports
stackup: TU933P_8L
written: 4   failed: 8
```

- **4 个走线多边形全部写入成功**（`create_polygon(layer, point_list, units, name, net)`）；
- 8 个失败全是**过孔**：`create_via()` 不接受 `diameter` 关键字；`create_circle()` 参数冲突。
  即过孔需要正确的签名，不是几何问题。

## 2. 判读

**R48 在多边形层面已解决**：COM 模式可以 1:1 写入真实轮廓。
这条路径此前四轮被判"不可用"，实际是 gRPC 的限制。

剩余：过孔写入（签名待查）、端口写入。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 多边形写入 | 4/4 | **PASS** |
| 过孔写入 | 0/4 | FAIL（签名不对） |
| 端口写入 | 未做 | — |

## 5. 偏差与残余

| # | 残余 | 状态 |
|---|---|---|
| R48 | 多边形已可写；过孔/端口待补 | 部分关闭 |
| R47 | 端口方向假设 | OPEN |
| R30 | 求解与校准 | OPEN |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 工具 | `tools/workflows/write_golden_com.py` |
| 证据 | 本轮输出（4 写入 / 8 失败） |

## 7. 下一步

1. 查 `create_via` 正确签名并补过孔；
2. 补端口（或先用 edge port 简化）；
3. 8 条 lane 批量写 → 求解 → Zdiff → 校准。

## 8. 收口清单

- 多边形 1:1 写入已跑通（4/4）
- 过孔失败原因具体到签名，非几何
- 下一步两条动作明确