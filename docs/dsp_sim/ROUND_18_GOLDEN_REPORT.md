# 长期目标 ROUND 18 汇报（COM 模式下找到多边形 API —— 关键突破）

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| 用 `settings.use_grpc_api=False` 试 COM | 成功进入 COM，且**多边形 API 存在** | 下一步按正确签名写入 |

## 1. 本轮证据

1. `settings.use_grpc_api = False` 后会话正常打开（COM）；
2. `app.modeler.create_polygon(...)` **存在**（此前 gRPC 下是执行期报错）；
3. 参数名不对导致 TypeError，随后读出了真实签名：

```python
Primitives3DLayout.create_polygon(
    self, layer: str, point_list: list, units: str | None = None,
    name: str | None = None, net: str | None = None
) -> Polygons3DLayout
```

## 2. 结论

**COM 模式下可以创建多边形**，只是我传了错误的关键字（`layer_name` → 应为 `layer`）。

这意味着 R48（gRPC 不能建多边形）有了**明确的替代路径**：
把建模会话切到 COM，用 `create_polygon(layer=..., point_list=..., name=..., net=...)` 写入
golden 的多边形轮廓；过孔与端口同理（COM 下也有对应 API）。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| COM 会话 | 能打开 | PASS |
| 多边形 API | `create_polygon` 存在 | PASS |
| 调用签名 | 已获取 | PASS |
| 实际写入 | 需按签名重试 | 未验证（下一步） |

## 5. 偏差与残余

| # | 残余 | 状态 |
|---|---|---|
| R48 | 建模写入 | **路径已找到**（COM + 正确签名），待验证 |
| R47 | 端口方向假设 | OPEN |
| R30 | 求解与校准 | OPEN |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 证据 | 本轮 COM 打开成功 + `create_polygon` 签名 |

## 7. 下一步

1. 在 `layout_ops` 增加 COM 写入器：`create_polygon(layer=…, point_list=…, name=…, net=…)`；
2. 用 TX1 golden 试写 4 个多边形 + 4 个过孔 + 4 个端口；
3. 成功后批量 8 条 → 求解 → Zdiff → 校准。

## 8. 收口清单

- R48 从"不可用"变为"路径已找到"（COM + 正确签名）
- 签名有据可查，不是猜测
- 下一步是一条具体的实现动作