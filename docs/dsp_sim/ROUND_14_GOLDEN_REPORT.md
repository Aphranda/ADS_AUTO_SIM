# 长期目标 ROUND 14 汇报（地平面跳过成功；多边形创建被 gRPC 拦住）

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| 试 `--gnd-boundary-mode` 等规避 | 采用 metadata 开关 | 地平面跳过成功 |

## 1. 本轮动作

发现 `layout.py` 支持 `metadata.suppress_default_reference_ground_plane`，
在 golden 的 metadata 里置为 true（板卡本身有地平面，不需要建模器再造一块）。

## 2. 结果：地平面问题解决，前进到多边形创建

```
CreatePolygon(vArg1) -> GrpcApiError
```

- 默认地平面不再创建 ✅
- 8 条 lane 重新生成仍 8/8 PASS ✅
- 但**走线多边形**无法通过 gRPC 创建 ❌

## 3. 判读

这是本轮最关键的结论：**AEDT 2026.1 的 gRPC 不提供可用的 `CreatePolygon`**
（与之前 `CreateRectangle`、`ExportDXF` 同一类限制）。
也就是说，"程序化把 1:1 拷贝写进 3D Layout"这条路在当前版本走不通。

可行的替代路径（下一轮择一）：
1. **切 COM 传输**（pyaedt 支持 `transport="com"`），COM 上 `CreatePolygon` 通常可用；
2. 由 golden 导出 DXF → AEDT `File → Import DXF`（一次性手工，之后复用）；
3. 把 golden 降到只用矩形（不可接受：会毁掉 1:1）。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 地平面 | 不再创建 | PASS |
| golden | 8/8 PASS | PASS |
| 多边形写入 | CreatePolygon | **FAIL**（gRPC 限制） |

## 5. 偏差与残余

| # | 残余 | 状态 |
|---|---|---|
| R48 | 3D Layout gRPC 图元创建不可用 | OPEN（改 COM 或 DXF 导入） |
| R47 | 端口方向假设 | OPEN |
| R30 | 求解与校准 | OPEN |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 代码 | `tools/layout/copy_board_geometry.py`（suppress 开关） |
| 证据 | `runs/lane_goldens.json`（8/8）、本轮 gRPC 报错 |

## 7. 下一步

1. 试 `transport="com"` 重跑 `build_golden_model.py`；
2. 若 COM 可用 → 直接批量建 8 条并求解；
3. 若仍不可用 → 走 DXF 导入（golden 已能导出 DXF）。

## 8. 收口清单

- 地平面卡点解决（有明确开关）
- 新卡点定性为"gRPC 不支持多边形创建"，不是几何错
- 两条替代路径明确且成本可控