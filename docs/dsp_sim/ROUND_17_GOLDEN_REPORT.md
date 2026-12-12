# 长期目标 ROUND 17 汇报（COM 尝试：API 不接受 transport 关键字）

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| 用 `transport="com"` 打开会话 | pyaedt 1.10 不支持该关键字 | 换路径 |

## 1. 本轮动作与结果

```python
Hfss3dLayout(..., transport="com")
# -> TypeError: Hfss3dLayout.__init__() got an unexpected keyword argument 'transport'
```

也就是说，pyaedt 1.10 的 `Hfss3dLayout` 构造器**没有** `transport` 参数；
切 COM 需要通过全局设置（pyaedt 的 `settings.use_grpc_api = False`）或环境变量，
而不是构造参数。

## 2. 收口说明

本轮未验证 COM 下 `CreatePolygon` 是否可执行——只定位到"关键字不存在"。
这一点如实记录。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 构造参数 | `transport=` | **FAIL**（不存在） |
| COM 可用性 | 未验证 | — |

## 5. 偏差与残余

| # | 残余 | 状态 |
|---|---|---|
| R48 | gRPC CreatePolygon 不可用 | OPEN（下一步试 `settings.use_grpc_api = False`） |
| R47 | 端口方向假设 | OPEN |
| R30 | 求解与校准 | OPEN |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 证据 | 本轮 TypeError 输出 |

## 7. 下一步

1. 在打开会话前设 `ansys.aedt.core.settings.use_grpc_api = False`，再建多边形验证；
2. 若可用 → 在 `layout_ops` 增加"COM 写入器"（多边形/过孔/端口）；
3. 若仍不可用 → 转 DXF 导入（golden 已能导出 DXF）。

## 8. 收口清单

- "transport 关键字不存在"有明确报错
- 下一步切换为全局设置，范围更小、风险更低
- 未在未验证状态下改核心代码