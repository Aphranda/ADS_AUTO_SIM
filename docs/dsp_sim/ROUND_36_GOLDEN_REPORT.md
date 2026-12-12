# 长期目标 ROUND 36 汇报（新建 setup 仍报 Ports Requested: None）

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| 在 setup 里纳入端口 | 三种写法均无效 | 需 GUI 确认 |

## 1. 本轮尝试（全部失败）

1. `setup.props['Ports'] = 'All'` / `'PortsToSolve'` / `'SolvePorts'` —— 写入不报错但无效果；
2. 删除旧 setup、**重新创建**（此时端口已存在）→ 新的 `GOLD2` 校验**仍然**：
   ```
   Ports Requested: None
   Ports Defined: 4
   **** ERRORS Present
   ```

即：**新建的 setup 也不请求端口**，不是旧 setup 的残留问题。

## 2. 判读

这更像是"我们的创建方式（`app.create_setup`）没有走 3D Layout 的端口绑定流程"，
而不是设计本身有问题——因为端口定义（4 个）始终在。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 端口属性写入 | 生效 | **FAIL**（写入无效） |
| 新建 setup | Ports Requested 非空 | **FAIL** |
| 数据层/建模层 1:1 | 不受影响 | PASS |

## 5. 偏差与残余

| # | 残余 | 状态 |
|---|---|---|
| R60 | setup 不请求端口 | OPEN（创建方式问题） |
| R30 | Zdiff 与校准 | OPEN |

## 5. 下一步（需要一次 GUI 确认）

请在 GUI 打开 `golden/run/TX1_port.aedt` → 右键 `Setups/GOLD` → Properties →
看 **Ports 选项卡**里显示什么（All / None / 具体列表），并截图或告知。
这条能一锤定音：

- 若是 `None` → 说明需要在该对话框里选 "All"，我把等价 API 找出来；
- 若是 `All` 却仍无数据 → 问题转移到求解器其它设置（例如 mesh/engine 选项）。

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 工程 | `golden/run/TX1_port.aedt`（含 GOLD、GOLD2） |
| 证据 | 本轮校验输出（两次均为 Ports Requested: None） |

## 7. 下一步

见 §5。

## 8. 收口清单

- 排除了"旧 setup 残留"这一可能（新建也一样）
- 明确了需要 GUI 的一次确认
- 未把写入 props 当成功（写入无效已记录）