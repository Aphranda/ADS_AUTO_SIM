# 长期目标 ROUND 13 汇报（端口关闭后：参考地平面创建失败）

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| 用带端口的 golden 重试建模 | 端口问题已解，前进到下一步 | 新卡点：地平面 |

## 1. 本轮结果

`build_golden_model.py` 重跑：

- 8 层叠层施加 ✅
- 端口不再报 "P1 not found" ✅（R46 修复生效）
- 几何写入阶段失败：

```
CreateRectangle(vArg1)  -> GrpcApiError
  origin = ['43.1162mm', '7.334mm']
  sizes  = ['2.5975mm', '27.367mm']
  name   = hfss_ground_plane
  net    = GND
```

## 2. 判读

失败的是**建模器自动创建的默认参考地平面**（`hfss_ground_plane`），
不是我们的走线多边形。该矩形尺寸看起来合理（2.6 × 27.4 mm），
但 `CreateRectangle` 在 gRPC 上直接报错——与之前 R21 遇到的 3D Layout gRPC 图元创建问题同类。

可能的规避方式（下一轮逐一试）：
1. 用 `--gnd-boundary-mode` 关闭默认地平面创建；
2. 先由叠层工具创建同名地平面，再让建模器只写走线；
3. 改用 `--element-policy` 跳过地平面元素。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 叠层 | 8 层施加 | PASS |
| 端口 | 无 P1 not found | PASS |
| 几何写入 | 走线+过孔+地平面 | **FAIL**（地平面 CreateRectangle） |

## 4. 偏差与残余

| # | 残余 | 状态 |
|---|---|---|
| R48 | 默认地平面创建失败（gRPC CreateRectangle） | OPEN |
| R47 | 端口方向假设未验证 | OPEN |
| R30 | 求解与校准 | OPEN |

## 5. 下一步

按 §2 的三种规避方式逐一试（成本都很低），并用 `--execute --save` 后检查
`modeler.primitives` 里是否出现 trace_p / trace_n / via；
成功后再谈端口位置校验（R47）与求解。

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 工具 | `tools/workflows/build_golden_model.py` |
| 证据 | 本轮失败日志（`CreateRectangle` + 地平面参数） |

## 7. 下一步

见 §5。

## 8. 收口清单

- 端口问题确认已解决（错误信息已变化）
- 新卡点具体到"默认地平面 CreateRectangle"，参数已记录
- 规避方案列了三条，下一轮可直接试