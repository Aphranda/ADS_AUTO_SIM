# 版图代码化约束（LAYOUT-CODE-01）

Status: Active v1.0
Domain: HFSS / LAYOUT
Canonical: `docs/arch/ARCH_LAYOUT_CODE_CONSTRAINT.md`
Related: `docs/arch/HFSS_LAYOUT_JSON_INTERFACE.md`、`docs/arch/PYTHON_SCRIPT_MANAGEMENT.md`、`docs/dsp_sim/LOG_CONVENTIONS.md`、`docs/dsp_sim/MANUAL_INTERVENTION_LOG.md`、`tools/script_registry.json`
Last updated: 2026-12-13
Owner: HFSS Automation

## 0. 约束（一句话）

> **所有版图操作都必须在进入仿真之前用代码完成；HFSS 只负责"打开/导入并求解导出"，不在 HFSS 里再做任何模型操作。**

这条是硬约束：它决定"模型从哪来"只有一个答案——**代码生成的版图文件**。
HFSS 工程里的几何因此永远是"某个版图文件 + 某次导入"的产物，可重建、可对比、可审计。

## 1. 为什么

| 理由 | 说明 |
|---|---|
| 可复现 | 几何来自文件（layout JSON / DXF / aedb），diff 可看；HFSS 里手改或脚本改工程都不可 diff |
| 可审计 | 每个结论都能追到"哪个版图 + 哪次导入 + 哪次求解"（见 `LOG_CONVENTIONS.md` 五类日志） |
| 可批量 | 参数扫描只需要重新生成版图文件，不需要打开工程改模型 |
| 防漂移 | HFSS 工程被就地改过之后，后续所有结论都无法归因（本项目已经踩过：端口落在走线中段、实体相交） |

## 2. 允许 / 禁止

| 操作 | 判定 | 说明 |
|---|---|---|
| 用代码生成 layout JSON / DXF / aedb（`tools/layout/**`、pyedb） | ✅ 允许 | 这是"版图操作"，必须在这里做完 |
| 代码把版图**导入** HFSS 3D Layout / HFSS 3D（一次性导入） | ✅ 允许 | 导入是仿真入口，不是建模 |
| 代码设置求解 setup / sweep / 端口**属性**（不新增几何） | ✅ 允许 | 属于求解配置 |
| 求解、导出 Touchstone、后处理 | ✅ 允许 | HFSS 的本职 |
| 在已存在的 HFSS 工程里用 `modeler.*` 增删改实体 | ❌ 禁止 | 违反本约束 |
| 在 HFSS 里用 API/GUI 删除或新建端口、改参考面、改叠层 | ❌ 禁止 | 端口/叠层也是版图的一部分，必须先在代码里定 |
| 手工 GUI 操作（拖拽、画图、改属性后保存） | ❌ 禁止 | 见 `MANUAL_INTERVENTION_LOG.md` §适用场景 |
| 用脚本"修"一个已经建好的工程（recreate/prev fix 之类） | ❌ 禁止 | 正确做法是修生成器，重新生成 + 重新导入 |

## 3. 例外（必须登记，否则门禁 FAIL）

历史遗留的"就地改模型"工具不能一夜删除，按下面方式过渡：**登记在 §5 表格里，写明原因、替代路径、期限**。
门禁规则（W7 审计 + W14 登记表）：

1. 登记表里带 `mutates_hfss_model: true` 的脚本，若 `production_allowed: true`，必须出现在 §5 的例外表；
2. 例外表每行必须有 `替代路径`（指向将要落地的 layout 生成器/导入器）与 `期限`；
3. 例外到期未迁移 → 把该脚本降级为 `maintenance`（`production_allowed: false`），不再作为生产路径；
4. 任何**新增**脚本不允许申请例外（只允许"生成版图"或"导入并求解"两类）。

## 4. 合规路径（新模型怎么建）

```text
spec/params (JSON)
   └─(代码)─> layout JSON / DXF / aedb        ← 所有版图操作在这一步完成（可 diff、可审计）
                └─(导入)─> HFSS 工程          ← 只导入，不再改模型
                             └─(求解/导出)─> sNp + score + receipt
```

对应实现：

| 环节 | 允许的工具 |
|---|---|
| 生成版图 | `tools/layout/**`、pyedb `cutout/*.aedb` 构建 |
| 导入 + 求解 | `tools/hfss/run_existing_hfss3dlayout_verdict.py`（对既有 design 求解导出）、`simads.hfss.layout_extraction` |
| 校验 | `tools/contracts/check_contracts.py`、`check_layout_contract.py` |

## 5. 现有例外（过渡期，逐项有替代路径）

| # | 脚本 | 现状 | 替代路径 | 期限 |
|---|---|---|---|---|
| L-01 | `tools/hfss/build_diff_via_channel.py` | 用 pyaedt modeler 直接建差分通道（37 变量） | 改为输出 layout JSON → 走 HFSS_LAYOUT_JSON_INTERFACE 导入；`spec→layout` 的变量体系保留 | 2026-12-31 |
| L-02 | `tools/hfss/build_diff_via_pcb.py` | 同上（6 层 PCB 版） | 同上 | 2026-12-31 |
| L-03 | `tools/hfss/build_diff_cpwg_hfss_layout.py` | 同上（CPWG 版） | 同上 | 2026-12-31 |
| L-04 | `tools/hfss/replace_hfss3dlayout_layout_primitives.py` | 在既有 3D Layout 工程里删旧版图/画新版图 | 版图生成器 + 重新导入 | 2026-12-31 |
| L-05 | `tools/hfss/rebuild_connector_pin_iports.py` | 就地重建 connector pin IPort | 端口信息写进 layout JSON，导入时一次生成 | 2026-12-31 |
| L-06 | `tools/hfss/recreate_connector_component_pin_port.py` | 就地重建 connector pin 端口 | 同上 | 2026-12-31 |
| L-07 | `tools/hfss/run_baseline_3dlayout.py` | 内部会改端口/工程 | 只保留"导入 + 求解"部分 | 2026-12-31 |
| L-08 | `tools/hfss/run_cpwg_baseline.py` | 同上 | 同上 | 2026-12-31 |
| L-09 | `tools/workflows/golden_solve.py` | 求解前会修端口 | 端口由生成器决定，脚本只求解 | 2026-12-31 |
| L-10 | `tools/hfss/create_gcpw_ports_edges.py` | 用 oeditor 在 HFSS 里建/改 edge port | 端口写进 layout JSON，导入时一次生成 | 2026-12-31 |
| L-11 | `tools/hfss/run_param_pair.py` | `modeler.create_rectangle` 直接建折线对 | 改为生成 layout JSON + 导入（顺带修掉 45° 折线导出开路的问题） | 2026-12-31 |

> `tools/attic/**` 与 `production_allowed: false` 的脚本不受此表约束（只读留档，不作为生产路径）。

### 5.1 库层（根因，比工具层更关键）

下面三个模块是所有"在 HFSS 里建模"的公共实现——只要它们还调用 `modeler.create_*` / `create_*_port`，
任何调用它们的脚本都必然违反本约束。迁移顺序应在工具层之前。

| # | 模块 | 现状 | 替代路径 | 期限 |
|---|---|---|---|---|
| L-12 | `src/simads/hfss/layout.py` | `modeler.create_rectangle/polygon/circle` 直接建模 | 改为**输出 layout JSON**（与 `HFSS_LAYOUT_JSON_INTERFACE.md` 对齐） | 2026-12-31 |
| L-13 | `src/simads/hfss/ports.py` | `create_edge_port/create_wave_port` 在 HFSS 里建端口 | 端口定义写进 layout JSON 的 `ports` 段 | 2026-12-31 |
| L-14 | `src/simads/hfss/layout_ops.py` | `create_rectangle` + `create_edge_port` 混用 | 拆成"生成"（layout.py）与"导入后求解"（无模型操作） | 2026-12-31 |

## 6. 验证（怎么证明没违反）

| 检查 | 手段 |
|---|---|
| 生产脚本是否就地改模型 | 登记表 `mutates_hfss_model` 字段 + W7 审计比对 §5 例外表 |
| 是否有人工改模型 | `MANUAL_INTERVENTION_LOG.md` 的 `level`：`L2_manual_patch` 若涉及几何/端口，视为违反本约束，必须写迁移计划 |
| 模型能否只由代码重建 | 删掉 `.aedt` 后，用 laytou 文件 + 导入脚本能重建（写入 run manifest 的 `artifacts`） |
| 结论可追溯 | 每个 s4p 的 manifest 里 `artifacts` 必须含 layout 文件与导入命令 |

## 7. 与既有文档的关系

- `HFSS_LAYOUT_JSON_INTERFACE.md` 定义版图文件格式（本约束要求几何只从这个格式来）；
- `PYTHON_SCRIPT_MANAGEMENT.md` 管脚本登记（本约束新增 `mutates_hfss_model` 字段）；
- `LOG_CONVENTIONS.md` 管记录（本约束要求 manifest 里能追到版图文件）；
- `MANUAL_INTERVENTION_LOG.md` 管人工操作（本约束禁止人工改模型）。
