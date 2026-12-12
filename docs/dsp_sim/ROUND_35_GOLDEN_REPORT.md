# 长期目标 ROUND 35 汇报（设计校验给出根因：Ports Requested: None）

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| 阻塞等待 + 轮询解数据 | 轮询 4 分钟仍无解 | 改用设计校验 |

## 1. 本轮关键证据（`validate_full_design`）

```
#### Design Validation Checks ###
**** ERRORS Present - please check and confirm
Ports Requested: None
Ports Defined: 4
Excitation name: P1_N / P1_P / P2_N / P2_P
```

**根因找到：setup 里 "Ports Requested = None"** —— 也就是**这个 setup 没有请求任何端口参与求解**。
端口确实定义了 4 个，但 setup 没把它们纳入分析，所以：

- `analyze_setup` 返回 True（分析确实"跑"了，只是没有端口）；
- 后处理 `No Data Available`（没有 S 参数可算）；
- 导出报 `NoneType has no len()`。

这解释了前几轮所有"求解成功但没有数据"的现象。

## 2. 尝试与限制

想通过属性树设置端口列表（`Setups/GOLD` 的 `Ports` 属性）：

```
GrpcApiError: Failed to execute gRPC AEDT command: GetChildObject
```

即使 `settings.use_grpc_api = False`，该设计对象仍是 gRPC 包装，**属性树不可访问**（与之前
`CreatePolygon`/`CreateRectangle` 同类限制）。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 校验执行 | 拿到 Validation 消息 | PASS |
| 根因 | Ports Requested: None | **已定位** |
| 修复 | setup 纳入 4 个端口 | 受阻（属性树不可访问） |

## 5. 偏差与残余

| # | 残余 | 状态 |
|---|---|---|
| R59 | 求解未触发 | **更正为：setup 未请求端口（R60）** |
| **R60** | setup 的 Ports Requested 为空 | OPEN（需在创建 setup 时指定端口） |
| R30 | Zdiff 与校准 | OPEN |

## 5. 下一步（明确）

1. 查 `add_setup_sweep` 是否支持传入端口列表（`ports=[...]`）——这是最干净的修法；
2. 若不支持，改用 `app.create_setup(name, ...)` 并在 props 里写 `Ports`；
3. 修好后重跑：校验应显示 `Ports Requested: P1_P,P1_N,P2_P,P2_N`，然后求解应产出 S 参数。

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 证据 | 本轮 `validate_full_design` 输出（Ports Requested: None） |
| 工程 | `golden/run/TX1_port.aedt` |

## 7. 下一步

见 §5。

## 8. 收口清单

- **找到并验证了根因**（setup 未请求端口），不是几何/引擎/端口创建问题
- 属性树不可访问这一限制已记录
- 修复方向明确：创建 setup 时指定端口