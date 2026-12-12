# 长期目标 ROUND 15 汇报（COM 传输探测）

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| 试 `transport="com"` | 做了接口层探测 | 未做完整建模重试 |

## 1. 本轮动作与结果

最小探测（新建 3D Layout 工程、检查 `oeditor`）：

```
desktop ok
oeditor has CreatePolygon: True
```

- 方法在接口层**存在**（`hasattr` 为真）；
- 但上一轮失败发生在**执行期**（`GrpcApiError: Failed to execute ... CreatePolygon`），
  所以 `hasattr=True` 并不能证明 COM 下可执行。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 接口存在 | hasattr(CreatePolygon) | PASS |
| 可执行 | 实际创建多边形 | **未验证** |

## 5. 结论与下一步

要真正验证，必须让**整个建模会话**走 COM（改 `simads.hfss.session` 的启动参数），
而不是在 gRPC 会话里再探测一次接口。

下一轮的具体动作：
1. 在 `open_layout` 增加 `transport="com"` 参数并透传给 `Hfss3dLayout`；
2. 用 COM 会话重跑 `build_golden_model.py`；
3. 若 `CreatePolygon` 成功 → 批量建 8 条并求解；仍失败 → 转 DXF 导入。

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 证据 | 本轮探测输出（`CreatePolygon` 存在，执行未验证） |

## 7. 下一步

见 §5。

## 8. 收口清单

- 明确了 `hasattr` 不能作为可用性证据（上一轮已证执行期失败）
- 下一轮动作具体到"改会话 transport 参数"