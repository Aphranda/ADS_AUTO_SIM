# 工作流目录（SIM 项目通用）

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
- **输入**：docs/dsp_sim/LOG_CONVENTIONS.md、LOG_INDEX.md、PARAM_ATTEMPT_LOG.md、MANUAL_INTERVENTION_LOG.md、
uns/*.json
- **产物**：projects/dsp_cpwg_baseline/runs/log_conventions.json
- **门禁**：erdict == PASS 且 ailed == 0；已接进 check_all.py（--no-smoke 也会跑）
- **检查项**：四份日志文档存在且头部 5 键齐全；新运行记录带 schema_version/kind/verdict；证据索引引用不失效；尝试日志列与"别再做"清单；介入日志字段；旧报告/旧记录按 D-LOG-01 祖父级 WARN
- **失败处置**：缺文档或新记录缺字段直接 FAIL；旧档案只 WARN，不重写历史

## W19–W21｜Allegro 核心走线 GND 重铺与 DRC 增量审核

在仓库根目录运行。依赖 Windows、Allegro 24.1、Extracta 和 Shapely 2。

```powershell
python tools/workflows/run_workflow.py w19_gnd_rect
python tools/workflows/run_workflow.py w20_gnd_conformal
python tools/workflows/run_workflow.py w21_gnd_both --set margin_mm=10
```

- 输入为 [DSP 核心板](../projects/dsp_cpwg_baseline/allegro_core/README.md) 中的八层全地铜副本、原始信号清单、过孔表、叠层和原板颈缩 DRC 摘录。默认外扩 10 mm，三条命令均可用 margin_mm 指定其他正数。固定使用该板现有的六种圆形孔盘尺寸。
- 过程为复制输入板、提取信号、计算外边界、筛选地孔、恢复原生网名、裁去 L6 至 L8 及下部三层介质、生成五层动态地铜、保存并重开、运行 Allegro DRC、检查信号图元、过孔、叠层和避让。随形外扩必须构成连续外框，内部围合空区填充为地。若外扩后分离则报错，请增大余量。
- 产物在 allegro_core/workflows/时间戳 下。summary.json 指向本次运行，rect 和 conformal 各自含 model.brd、outline.geojson、readback.csv、stackup.csv、details.txt 及 audit.json。details.txt 坐标采用 mil，readback.csv 坐标采用 mm。
- 调度器 PASS 仅表示生成完成且没有新增违规。逐板状态 PASS 表示 DRC 为零，REVIEW 表示存在原板遗留项，FAIL 表示出现新增 DRC 或生成、回读、几何校验失败。按规则、层、坐标、限值、实际值、网络和数量与原板 17 条 Minimum Neck Width 比较。失败时保留日志和副本，检查工作目录下的 audit.json、allegro.jrl 和 pour.log。
- 输出保留 L1 至 L5，Allegro 的 BOTTOM 对应 L5_GND，叠层厚度 1.037 mm。工作流生成 HFSS 前处理用 BRD，不创建端口、求解域或运行求解器。

## W22–W24｜HFSS 全板、服务器交付和两对端口核查

[分步流程、脚本顺序和失败排查](HFSS_BOARD_WORKFLOW.md) 涵盖 W19–W21 后的装配与求解。W22 检查矩形基线和已导出的几何证据，W23 验证服务器 ZIP 内容与映射，W24 检查真实 RX1 S4P 和收敛文件。各步骤独立产生 runs 下的 JSON，缺证据或超限为 FAIL。前两项通过仍需单独运行求解和 W24。

## W25–W26｜Allegro 原生参数化

[使用方法、参数与实例](ALLEGRO_NATIVE.md) 说明如何精确选取直线、Neck、圆弧和过孔。W25 输出命中清单和 Neck 修正候选，W26 修改副本并重新执行 DRC、对象回读和 Extracta 铜层检查。失败时保留独立目录供排查。
