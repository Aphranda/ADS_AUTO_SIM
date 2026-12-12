# 攻坚目标 ROUND 11 汇报（体系化：把攻坚路径固化成 W11 工作流）

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| EDB 建端口已通过校验 | 已通过（ValidateCircuit=1，0 错误） | 本轮把它固化成工作流 |

## 1. 本轮做了什么（体系/日志/工作流）

按"每轮收口要进体系"的要求，把这条攻坚路径写成**工作流 W11**：

| 项 | 内容 |
|---|---|
| 入口 | `tools/workflows/golden_solve.py` |
| 阶段 | `cutout`（EDB 裁切，源只读）→ `ports`（`create_edge_port_on_polygon` + 参考多边形）→ `validate`（`ValidateCircuit()` + `GetMessages`）→ `solve` → `export` |
| 日志 | `projects/dsp_cpwg_baseline/runs/golden_solve.json`（每阶段 ok/错误/耗时） |
| 门禁 | `verdict == PASS`（**以 s4p 存在且有字节数为准**，不以 analyze 返回值为准） |
| 注册 | `config/workflows.json` 0.10.0 增加 `w11_golden_solve`，checks 1 条 |

关键设计：**门禁不看 `analyze=True`**（前几轮已证明它不可靠），只看 `s4p` 是否真的产出了文件与大小。

## 2. 已有的可复现证据（本目标累计）

| 阶段 | 证据 |
|---|---|
| EDB 裁切 | `golden/run/cutout/TX1.aedb`，图元 **1252 → 24** |
| EDB 建端口 | `ports: ['P_-','P_+','P_minus','P_plus']`，`created=True` |
| AEDT 校验 | **`ValidateCircuit: 1`、`errors: 0`** |
| 求解 | 正在后台运行（单点 5 GHz/3 点），作业 `pwsh-a3ef3ac3afd04466` |

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 工作流注册 | W11 有入口/产物/checks | PASS |
| 体系自检 | W7 **169 项 0 失败** | PASS |
| 出 s4p | `runs/golden_solve.json` verdict=PASS | 待后台求解结束后验证 |

## 5. 偏差与残余

| # | 残余 | 状态 |
|---|---|---|
| R68 | 整板 EDB 过重 | **已解决**（裁切后 24 图元） |
| **R69** | 裁切模型求解耗时未定，s4p 尚未产出 | OPEN（后台运行中） |
| R30 | Zdiff 与校准 | OPEN |

## 5. 下一步

1. 等后台求解结束 → 若有 s4p：`score_diff_cpwg_skrf.py` 提 Zdiff → 与 95 Ω 对照；
2. 若超时/失败 → 降频段与点数、或进一步减小裁切范围（`expansion_size`）；
3. 成功后用 W11 批量跑 8 条 lane。

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 工作流 | `tools/workflows/golden_solve.py` |
| 配置 | `config/workflows.json`（w11_golden_solve） |
| 裁切模型 | `golden/run/cutout/TX1.aedb`（24 图元，含 4 端口，待去重） |

## 7. 下一步

见 §5。

## 8. 收口清单

- 攻坚路径已固化为 W11（有入口、有日志、有门禁）
- 门禁判据已从"analyze 返回值"改为"真的产出 s4p"
- 裁切把模型从 1252 图元降到 24，具备可求解规模