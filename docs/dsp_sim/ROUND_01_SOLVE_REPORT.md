# 攻坚目标 ROUND 01 汇报（子代理复核：R60 撤回，真因是端口几何/网格）

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| setup 不请求端口（R60） | **子代理证伪：R60 撤回** | 改用"端口几何无效" |

## 1. 子代理 agent-5 的核心结论（有源码位置 + 实跑）

1. **`Ports Requested: None` 是 `validate_full_design(ports=None)` 的入参回显**，
   3D Layout 的 setup **没有**"端口列表"这一概念（setup 模板 60+ 键无任何 port 键）。
   → 我之前按 R60 去写 `Ports/PortsToSolve/SolvePorts` 必然"写不报错但无效果"。
2. **真正的阻塞是端口几何**，`ValidateCircuit()` 返回 0 并实时产生 4 条错误：
   - `P1_N: failed to collect the port geometry needed for meshing`
   - `An error occurred during the mesh generation`
   - `The edge port geometry is no longer valid or is incompatible with the port type : P1_N`
   → 网格失败 → 无解 → `No Data Available` → 导出为空。
3. **`validate_full_design` 的第二个返回值恒为 True**（源码 L959-964 只打印不置 False）——
   我之前还把它当判据，属于用错基准。
4. 端口属性回读：`HFSS Type='Gap'`、`Reference=''`、`.aedt` 里 `ZReferences()` 为空。

## 2. 我自己的修复尝试（失败，原因明确）

`fix_ports_solve.py`：复制工程 → 删端口 → 在端点**内缩 50 µm** 处重建 pin port → 校验 → 求解。

失败于第一步：只复制了 `.aedt`，**没复制 `.aedb` 目录**，导致
`GrpcApiError: OpenProject` 失败。这是复制方式错误，不是修复思路错。

## 3. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 根因复核 | 有第三方独立复现 | PASS（agent-5） |
| R60 结论 | 是否成立 | **撤回** |
| 修复尝试 | 端口重建后网格通过 | 未完成（复制工程的方式错了） |

## 4. 偏差与残余

| # | 残余 | 状态 |
|---|---|---|
| R60 | setup 不请求端口 | **撤回（不存在该属性）** |
| **R61** | 端口几何无效导致网格失败 | OPEN（真因，已独立复核） |
| **R62** | `validate_full_design` 第二返回值恒 True，不可作判据 | 记录（改用 `ValidateCircuit()` + `GetMessages`） |
| R30 | Zdiff 与校准 | OPEN |

## 5. 下一步

1. 复制工程时**连同 `.aedb` 目录**一起复制（或直接用 `app.save_project(新路径)` 另存）；
2. 删掉旧端口 → 用 `create_edge_port`（edge 类型，贴合金属边缘）重建，而不是 pin port；
3. 判据改为：`ValidateCircuit()` + `GetMessages` 中**无 `[error]`**；
4. 通过后 `analyze_setup` → 导出 s4p → Zdiff。

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 子代理报告 | agent-5（源码位置 + 实跑输出，已并入本文） |
| 工具 | `tools/workflows/fix_ports_solve.py`（复制方式待修） |

## 7. 下一步

见 §5。

## 8. 收口清单

- **R60 被独立复核证伪并撤回**（这是本轮最大价值）
- 真因定位为端口几何/网格（R61），有源码与错误文本支撑
- 发现工具判据本身有 bug（R62），避免继续误判