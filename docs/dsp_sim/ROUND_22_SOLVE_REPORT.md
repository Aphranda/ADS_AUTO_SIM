# 攻坚目标 ROUND 22 汇报（s2p 有了但端口不合格：P_plus 在走线中段；新增端口门禁）

## 0. 上轮下一步复议

| 上轮建议 | 结论 | 处置 |
|---|---|---|
| 补远端一对端口凑 4 端口 | 先查了现有端口，发现更根本的问题 | 本轮先做端口体检，再谈补端口 |
| 2L 用无端口几何先减层再建端口 | 该几何（`TX1_HTX1_golden_layout.aedb`）**没有地铜**，端口建不起来 | 记为 R74，改为"重建带地母版" |

## 1. 本轮实测

| 测试 | 结果 |
|---|---|
| `TX1.aedb` 端口体检（新工具） | **FAIL**：`P_minus` t=0.000（端面，合格）；**`P_plus` t=0.794（走线中段）** |
| `P_plus` 位置 | (0.04517, 0.02792)，走线 y 跨度 0.00935–0.03270 → 距端头 **4.8 mm** |
| `TX1_port.aedb`（4 端口参数化）求解 | FAIL：`ValidateCircuit=0`，4 个端口 `failed to collect the port geometry needed for meshing` |
| 全部 golden/baseline EDB 盘点（56 个） | 有地铜的只有 `cutout/TX1`(2 端口)、`solve/TX1`(2 端口)；`PP_*/BL_*` 是 component/wave 4 端口，结构不同；`TX1_port/TX1_gui/TX1_ports2` 4 端口但**零地铜** |
| 删端口尝试（副本上，逐个 API） | pyedb：`EdgeTerminal` 无 `delete`，`Modeler/Layout` 无 `delete`；pyaedt/AEDT gRPC：无 `DeleteExcitations/DeleteObjects/Delete/ ClearExcitations` |
| 从 layout JSON 重铺无端口母版 | FAIL：`CreatePolygon` 报错（`GND_0` 164 点起，最大的 GND 多边形 4438/5425 点；net 被映射成 `SIG`） |

## 2. 判读

1. `ValidateCircuit=1` 只验连通性，**验不出端口在不在端面**。`P_plus` 挂在中段，等于在走线中间接
   一个 50 Ω 负载：S11≈1、S21 只有耦合量级——上一轮那份 788 B 的 s2p 因此**不是通道测量**。
2. 4 端口的"参数化模型"其实也不可用：`TX1_port/TX1_gui/TX1_ports2` 只有 4 个信号图元、没有任何地铜，
   端口找不到参考面，一求解就 `failed to collect the port geometry`。所以仓库里目前**没有任何一个
   4 端口、端面、带地的 TX1 lane 模型**。
3. 端口删不掉不是脚本问题，是 API 缺口：pyedb 0.88(gRPC) 与 pyaedt 1.10 这个 build 都没有删端口入口。
   所以"把坏端口删掉再建 4 个"这条路不存在，只能**先在无端口母版上建 4 个端口**。

## 3. 结论

- 求解/导出链路仍然成立（22 m 39 s、788 B），但**产物不能当通道数据用**；R71 重开。
- 新增门禁 `tools/hfss/check_port_placement.py`：把端口端点投影到走线主轴，t 落在中段
  (0.15–0.85) 即判 `MID_TRACE`；component/wave 端口判 `INCONCLUSIVE`（不误判为通过）。
  TX1 判 **FAIL**（复现了本轮发现），这是门禁该做的事——先拦 20 分钟的无效求解。
- 下一步必须走"重建母版"：`layout/cutout_TX1_both_layout.json` + `config/stackups/TU933P_8L.json`
  → 新工程（13 多边形 + 354 过孔 + 地铜）→ 建 4 个端面端口 → 门禁 PASS → 求解 → Zdiff。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 环境 | 冒烟模型 | PASS（108.1 s） |
| cutout 求解 | 出 sNp | PASS（788 B），但见下一行 |
| **端口位置** | 端口在端面 | **FAIL**（`P_plus` t=0.794 中段） |
| 4 端口模型 | `ValidateCircuit=1` + 4 端口 | FAIL（参数化模型零地铜；裁切模型只有 2 端口） |
| Zdiff | 4 端口 s4p + 打分 | FAIL（结构性缺口，见 R75/R76） |

## 5. 偏差与残余

| # | 残余 | 状态 |
|---|---|---|
| **R75** | 裁切模型端口不合格：`P_plus` 中段 t=0.79，缺远端一对 | OPEN（首要） |
| **R76** | 已建端口删不掉（无 API） | OPEN（须重建无端口母版） |
| R77 | 端口位置无门禁 | **关闭**（新增 `check_port_placement.py`） |
| R78 | 从 layout JSON 重铺工程失败（`CreatePolygon`） | OPEN（改走 GUI 删端口 / AEDT cutout） |
| R71 | 裁切模型出 sNp | **重开**（文件有了但不是通道测量） |
| R74 | 3 层精简模型端口失效 | OPEN |
| R73/R72/R70 | 见上一轮 | 关闭 |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 端口体检 | `results/portcheck_TX1.json`（FAIL，t=0.794）；`results/portcheck_TX1_port.json`（INCONCLUSIVE） |
| 4 端口模型失败证据 | `runs/solve_TX1_port.json`（ValidateCircuit=0） |
| 求解证据 | `runs/solve_TX1_full.json`、`results/golden_TX1.s2p` |
| 新工具 | `tools/hfss/check_port_placement.py` |

## 7. 下一步

1. 用布局 JSON + TU933P_8L 叠层重建无端口母版（带地铜、354 过孔）；
   **注**：这条已试，`CreatePolygon` 失败（多边形点数过大、net 映射错误），改用
   "AEDT GUI 删掉现有 2 个端口 → 存成无端口母版"或"AEDT 自带 cutout 重新裁切"。
2. 建 4 个端面端口（近端 TOP 焊盘外缘、远端 L4_ART 切面），`create_edge_port_vertical` 的
   `point_on_edge` 取在边上、不在两端；
3. 端口门禁 PASS → `ValidateCircuit=1` → 1 GHz 求解 → 打分出 Zdiff。

## 8. 收口清单

- 用可复现的门禁把"中段端口"钉死（TX1 判 FAIL，复现 t=0.794）
- 盘点 56 个 EDB，证明仓库里没有可用的 4 端口 TX1 模型（不是没跑，是没有）
- 证明端口删不掉是 API 缺口（两条路线逐个试过），因此必须重建母版
- 把 R71 从"关闭"改回"重开"，避免把 788 B 的 s2p 当成通道数据继续往下算
