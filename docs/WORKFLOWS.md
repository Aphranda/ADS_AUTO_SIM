# 工作流目录（SIM 项目通用）

## 参数化建模迁移决策（W5 → W8 → W2）

对应的[三平台架构评审稿](arch/ARCH_CADENCE_ADS_ANSYS_PROPOSAL.md)列出 W0–W18 迁移位置、数据交接和切换条件。当前执行入口仍以工作流注册表为准。

后续板级参数化建模统一以 **Cadence Allegro 原生设计对象** 为几何基准。当前处于迁移期。下文 W5 的 EDB 导入和 W8 的轮廓反推仍可运行，供历史复现、差异定位和求解交接使用。新模型未通过对应阶段验收前，不得标为原板等效。脚本中的 `--corner-style allegro` 仅控制转角外观。

| 阶段 | 实施内容 | 切换条件 |
|---|---|---|
| A 原生读取 | 用本地只读副本验证 Allegro SKILL 和 Extracta 可获取的字段。先选一对含直线、圆弧、变宽和换层的差分线，记录源版本、数据库单位与精度、原点、层、网络和对象标识 | 对照 Allegro 对象逐项核实线段端点、线宽、弧心、半径、扫向及连接顺序。缺失字段明确报错，不自动用轮廓拟合补齐 |
| B 参数化重建 | 在 Allegro 独立工作副本重建原生直线与圆弧，零参数改动时禁用平滑、合并及短段过滤。回读实际生成对象 | 在源数据库精度下核对坐标和拓扑，检查两侧边界、弯角、端点和局部线宽。原生对象与重建对象双向覆盖，漏段、多段、无有效样本均阻止通过。合成用例中 0.2 mm 等宽线单侧局部内缩 50 µm 必须检出 |
| C 扩展对象 | 逐步覆盖 TOP、L4、过孔、焊盘、颈缩、背钻、参考平面及开窗 | 按层和网络核对对象数量、连接关系、层跨及尺寸。区分焊盘实例与过孔，未知字段不能当作零值 |
| D 求解交接 | 原板和重建板分别转入 EDB，在一致的叠层、端口、求解条件下进行 HFSS 对比 | 先验证转换后的几何，再按预先确定的电气容差核对 S 参数。分批切换默认入口，保留旧版结果供追溯 |

阶段 A–C 的原板、工程副本、原生对象导出及可还原设计的中间数据仅保存在本地。入库测试使用合成几何。现有 profile 报告仅作历史记录，不能证明局部精度。后续报告须记录实际比较对象、单位、覆盖率、最大误差位置和全部排除项。

Status: Active v1.0
Domain: WORKFLOW
Canonical: `docs/WORKFLOWS.md`
Related: `docs/REPORT_TEMPLATE.md`、`docs/TOOL_REGISTRY.md`、`docs/dsp_sim/PROJECT_SYSTEM.md`
Last updated: 2026-12-11

> 每个工作流 = **输入 → 步骤 → 状态机 → 产物 → 门禁 → 失败处置**。
> 脚本只是工作流的实现；工作流定义才是契约。改脚本不改定义，等于没改。

## 0c. 工作流的含义与形式（本仓库的定义）

**含义**：工作流 = 一个可复跑、可判定、可追责的“动作单元”。它不是一个脚本，而是
**输入 → 步骤 → 状态机 → 产物 → 门禁 → 失败处置** 的完整契约；脚本只是它的实现。

**形式**（`config/workflows.json` 的每个条目）：

| 字段 | 作用 | 例 |
|---|---|---|
| `title` | 人读含义 | “建模 + 求解 + 导出” |
| `entry` | 唯一入口脚本 | `tools/hfss/run_baseline_auto.py` |
| `args` | 参数模板（`{mode}` `{s4p}` …） | 由调度器填充 |
| `inputs` | 依赖的输入文件/数据 | 叠层配置、板卡 aedb |
| `artifacts` | 必须产出的文件 | `results/*.s4p`、`runs/*.json` |
| `checks` | **机读**门禁（eq/ge/le/in/len_eq/size_gt/policy_*） | `solve_s >= 30` |
| `timeout_s` | 硬超时 | 2400 |
| 运行记录 | 调度器写 `runs/wf_<id>_<stamp>.json` | 含 verdict、耗时、产物、失败项 |

**状态机**：`starting → built → solved/exported`（W2）；`planned → running → scored`（W4）；
任何一步失败即 FAIL 并保留现场。

**门禁原则**：门禁必须“失败关闭”——没有证据（缺字段/缺文件）一律判 FAIL，不默认通过。

**索引**：全部工作流自动登记在 `docs/dsp_sim/EVIDENCE_INDEX.md` §6（含义/入口/checks/最近判定）。

## 0. 每轮收口命令

`powershell
="D:\Work\ADS_AUTO_SIM\.deps;D:\Work\ADS_AUTO_SIM\src"
python tools/workflows/check_all.py            # W0 契约 + W1 冒烟 + W7 自检，约 75 s
python tools/workflows/check_all.py --no-smoke # 快速版（不启 AEDT），约 2 s
`

失败即停，并写出 projects/dsp_cpwg_baseline/runs/check_all.json（含每关 verdict 与耗时）。
每轮汇报的 §4 质量门直接引用这份结果。

## 0b. 新项目接入（五步）

1. config/stackups/<id>.json：层叠与材料（layers_bottom_to_top + materials）；
2. config/projects/<id>.json：stackup_config、requency、layout.defaults；
3. config/scoring/<family>/<id>.json：指标与门限（含 loss_ratio、power_sum_max）；
4. W2 跑一次基线 → W3 评分 → W6 出 receipt；
5. python tools/workflows/build_evidence_index.py 更新证据索引，check_all.py 收口。

## 0. 共同约定

| 项 | 约定 |
|---|---|
| 会话 | 一律经 `simads.hfss.session`（锁 + reaper + ready 超时）；禁止裸 `Hfss3dLayout(...)` |
| 状态文件 | 每次运行写 `runs/<workflow>_<stamp>.json`，含 `status`、`tool`、`inputs`、`steps`、`wall_s` |
| 退出码 | 0 成功 / 2 参数或契约错 / 3 环境不可用 / 4 门禁未过 / 5 证据不全 |
| 失败 | 先写证据再抛错；不允许“静默失败” |
| 幂等 | 同一输入重跑结论一致；不一致必须能归因到版本或输入 |

## 1. W1 建模（build）

| 项 | 内容 |
|---|---|
| 输入 | 项目配置 `config/projects/*.json`、叠层 `config/stackups/*.json`、布局 JSON |
| 步骤 | 叠层 → 材料 → 铜/介质几何 → 端口 → setup/sweep → 保存 |
| 状态机 | `starting → stackup_ok → geometry_ok → ports_ok → setup_ok → built`；失败停在最后一步 |
| 产物 | `.aedt` 工程、`runs/build_*.json` |
| 门禁 | 层集合与配置一致；端口数量/位置符合契约；工程可保存 |
| 失败处置 | 层不符：查 `reset_stackup_from_config`；端口不符：查 edge 编号与参考地；几何报错：查重叠/单位 |

实现：`tools/hfss/run_baseline_auto.py`（基线）、`tools/hfss/build_diff_cpwg_hfss_layout.py`（simads 管线）。

## 2. W2 求解与导出（solve & export）

| 项 | 内容 |
|---|---|
| 输入 | W1 的工程、setup/sweep 名 |
| 步骤 | `analyze` → 判定是否真求解 → `export_touchstone` |
| 状态机 | `built → solving → solved → exported`；`solved` 需要 wall_s ≥ 阈值（50 mm/20 GHz 参考 ≥ 30 s） |
| 产物 | `.sNp`、`runs/solve_*.json` |
| 门禁 | 求解时间合理（异常短视为端口无效）；导出文件存在且端口数正确 |
| 失败处置 | 时间过短：查端口参考地/重叠；导出报 `ExportNetworkData`：先减小模型（2 端口冒烟）确认导出路径，再查端口 |

实现：`tools/hfss/run_baseline_auto.py`；导出稳定性参考 `simads.hfss.aedt_startup.stable_export_touchstone`。

## 3. W3 评分（score）

| 项 | 内容 |
|---|---|
| 输入 | `.s4p` + `config/scoring/*.json` |
| 步骤 | 单端→混合模（skrf `se2gmm`）→ TDR（`step_response`）→ 指标 → 门禁 |
| 状态机 | `s4p → mixed_mode → metrics → gated → score.json` |
| 产物 | `results/<candidate>/score.json` |
| 门禁 | Zdiff / SDD11 / SDD21 / SCD21 / 偏斜 按 profile |
| 失败处置 | 数据异常：先查端口顺序与 `se2gmm(p=2)` 的端口分组；单位：Touchstone 头需为 GHz |

实现：`tools/score_diff_cpwg_skrf.py`。

## 4. W4 候选扫描（candidates）

| 项 | 内容 |
|---|---|
| 输入 | 参数空间（线宽/间距/间隙/半径） |
| 步骤 | 生成 candidate.json → 复用 W1–W3 → 汇总对比 |
| 状态机 | `planned → running(n/N) → scored → ranked` |
| 产物 | `candidates/<id>/candidate.json`、对比表 |
| 门禁 | 每个候选必须有同口径 setup（否则不得对比） |
| 失败处置 | 不收敛：记录并降级为“未评分”，不参与排序 |

## 5. W5 板卡导入与测量（board intake）

| 项 | 内容 |
|---|---|
| 输入 | `.brd`、叠层表、阻抗表 |
| 步骤 | Extracta 转换 → EDB 打开 → 层/网络/线宽/长度测量 → 证据 |
| 状态机 | `brd → aedb → measured → evidence` |
| 产物 | `evidence/board_widths.json`、`evidence/highspeed_nets.json` |
| 门禁 | 转换 0 error；测量覆盖全部高速网络 |
| 失败处置 | `Extracta version could not be identified`：把 Cadence bin 放 PATH（见 `03_M1` F1） |

实现：Edb（pyedb）脚本 + `tools/analyze_diff_cpwg_baselines.py`。

## 6. W6 收口（closeout）

| 项 | 内容 |
|---|---|
| 输入 | 前五个工作流的产物 |
| 步骤 | 按 `docs/REPORT_TEMPLATE.md` 写汇报 → 独立复核 → `receipt.json` |
| 状态机 | `draft → reviewed → approved / rejected` |
| 门禁 | 证据齐全、结论可追、复核签字 |
| 失败处置 | 复核 REJECT：回到对应工作流，不允许“改结论不改证据” |

## 7. 工作流之间的依赖

```
W5(板卡事实) ─┐
              ├─► W1 建模 ─► W2 求解导出 ─► W3 评分 ─► W4 候选 ─► W6 收口
config/*  ────┘                                   ▲
docs/TOOL_REGISTRY + smoke  ──────────────────────┘（工具门前置）
```

## W8 参数化布局建模（新增，2026-12-12）

**含义**：把仓库里原本散落的"参数化布局"脚本串成一条可判定链路，而不是只靠 `run_baseline_auto` 的矩形直段。

**能力清单（全部是既有代码，本轮只是编排）**

| 阶段 | 脚本 | 作用 |
|---|---|---|
| 1 generate | `tools/layout/generate_diff_cpwg_layout.py` | 参数 → layout JSON（多边形轨迹 `trace_polygon` + 过孔围栏 + 端口），内置 `geometry_validation` |
| 2 validation | 同上产物的 `metadata.geometry_validation` | 平面几何自检（多边形数、最小间距、过孔围栏） |
| 3 dxf | `tools/layout/export_layout_dxf.py` | layout JSON → DXF（mm） |
| 4（可选）build | `tools/hfss/build_diff_cpwg_hfss_layout.py` | layout JSON + 叠层 → AEDT 3D Layout 工程 |

**入口**：`tools/workflows/run_layout_build.py`
**产物**：`runs/layout_build.json`（verdict / 各阶段 / 失败点）
**机读 checks**：`verdict == PASS`

**关键点（本轮教训）**

- 生成器自带 `geometry_validation`（`status: passed`、`simple_polygon_count`、最小间距、过孔数），
  **上轮用 `check_layout_contract.py` 是走错了**：该工具依赖 `config/pipelines/<id>.json`，
  而 diff_cpwg 项目从来没有这个配置，硬造一个只会得到 6 条伪失败；
- 编排必须**复用既有校验**，不要另造配置。

## W5 板卡参数化 + 可视化（已扩展，2026-12-12）

`tools/workflows/run_board_intake.py` 现在是一条完整链路，六个阶段：

| 阶段 | 脚本 | 产物 |
|---|---|---|
| extract | `tools/extract/extract_board_pairs.py` | `evidence/diff_pairs_params.json`（52 对） |
| stats | `tools/extract/pairs_stats.py` | `evidence/diff_pairs_stats.json`（分层统计 + 异常剔除） |
| schema | `tools/extract/params_to_layout.py` | `evidence/board_param_layout.json`（仓库 layout schema） |
| dxf | `tools/extract/edb_to_dxf.py` | `evidence/board.dxf`（853 折线，中心线 + 线宽） |
| svg_top | `tools/extract/render_dxf_svg.py --layers TOP` | `evidence/board_top.svg`（669 折线） |
| svg_l4 | 同上 `--layers L4_ART` | `evidence/board_l4.svg`（142 折线） |

**门禁**：`verdict == PASS` 且 `pair_count >= 10`，另外代码内要求 dxf 与两张 SVG 均生成。
**入口**：`python tools/workflows/run_board_intake.py` 或 `run_workflow.py w5_board_intake`。
**注意**：SVG 用 2–98 百分位自动取窗（少数退化图元带异常坐标），需要局部细节时用
`render_dxf_svg.py --bbox xmin ymin xmax ymax`。
## W13 日志规范门（新增，2026-12-13）

- **入口**：	ools/workflows/check_log_conventions.py（config/workflows.json 里 id 为 w13_log_conventions）
- **输入**：docs/dsp_sim/LOG_CONVENTIONS.md、LOG_INDEX.md、PARAM_ATTEMPT_LOG.md、MANUAL_INTERVENTION_LOG.md、uns/*.json
- **产物**：projects/dsp_cpwg_baseline/runs/log_conventions.json
- **门禁**：erdict == PASS 且 ailed == 0；已接进 check_all.py（--no-smoke 也会跑）
- **检查项**：四份日志文档存在且头部 5 键齐全；新运行记录带 schema_version/kind/verdict；证据索引引用不失效；尝试日志列与"别再做"清单；介入日志字段；旧报告/旧记录按 D-LOG-01 祖父级 WARN
- **失败处置**：缺文档或新记录缺字段直接 FAIL；旧档案只 WARN，不重写历史
