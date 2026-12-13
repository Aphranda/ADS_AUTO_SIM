# Python 脚本管理方案

Status: Draft
Domain: PY
Canonical: `docs/arch/PYTHON_SCRIPT_MANAGEMENT.md`
Related: `docs/arch/ADS版图自动仿真项目框架设计.md`, `docs/env/ENV_ADS_API_CAPABILITY_MATRIX.md`, `projects/bfp_6_8g_i7_fr4/docs/ADS自动仿真流程说明.md`
Last updated: 2026-08-07
Owner: ADS Automation

本文档用于管理 SIM 项目中的 Python 脚本。目标不是立即重构目录，而是先把脚本分层、可复用模块、运行环境和输入输出契约固定下来。

## 1. 管理原则

```text
模块保存能力。
CLI 编排流程。
配置表达差异。
数据文件记录实验。
文档登记状态。
```

后续新增脚本前必须先判断：是否可以扩展已有模块，是否只是新增配置，是否会变成一次性 round 脚本。

## 2. 当前脚本状态

| 脚本 | Runtime | 状态 | 定位 | 可复用处理 |
|---|---|---|---|---|
| `ads_profiles.py` | host/ads | candidate | ADS profile 配置 | 提升为配置模块。 |
| `check_ads_python_env.py` | ads/both | stable | ADS Python 环境检查 | 纳入 smoke test。 |
| `ads_probe_ael_words.py` | ads | experimental | AEL 探测 | 登记到 API 能力矩阵。 |
| `check_editable_install.py` | host | stable | 检查 `sim-ads-automation` editable 安装和常用依赖 | 纳入 host 环境 smoke，不执行安装。 |
| `check_round_script_migration.py` | host | stable | 检查历史 round 脚本迁移索引、状态枚举和脚本覆盖 | 纳入 optimizer/script governance gate，不启动 ADS/FEM。 |
| `check_pipeline_contract.py` | host | stable | 检查标准 pipeline contract、项目/sweep/profile 一致性、固定模板、层、单位、端口、频段和评分规则 | 纳入 round 执行前 gate，不启动 ADS/FEM。 |
| `check_layout_contract.py` | host | stable | 检查 `_layout.json` 的单位、层、端口落铜、过孔落点、layer map 版本和拓扑专项 DRC | 纳入 sweep 生成后、ADS 导入前 gate，不启动 ADS/FEM；pixel QR 分支自动检查 mask/source_map/min spacing/feed coupling/island count。 |
| `ads_import_dxf_add_ports.py` | ads | stable | DXF 导入和端口放置 | 抽成 `ads.layout`。 |
| `ads_clone_emsetup_template.py` | ads | stable | emSetup 克隆 | 抽成 `ads.emsetup`。 |
| `ads_run_rfpro_fem.py` | ads | stable | RFPro/FEM 运行 | 抽成 `ads.rfpro`，增加阶段日志。 |
| `export_ads_fem_dataset.py` | ads/both | stable | 结果导出 | 抽成 `ads.dataset`。 |
| `run_ads_filter_candidate.py` | host | stable | 单候选流程入口 | 保持 CLI，内部调用 workflow。 |
| `run_ads_filter_sweep.py` | host | stable | 批量 sweep 入口 | 保持 CLI，内部调用 scheduler。 |
| `generate_interdigital_filter_layout.py` | host | stable | 交指滤波器版图生成 | 抽出几何 primitive。 |
| `generate_folded_sir_bpf_layout.py` | host | experimental | 折叠 SIR 版图生成 | 复用几何 primitive。 |
| `generate_hilo_sir_bpf_layout.py` | host | experimental | 高低阻抗 SIR 版图生成 | 复用几何 primitive。 |
| `generate_stub_bpf_layout.py` | host | experimental | stub BPF 版图生成 | 复用几何 primitive。 |
| `generate_paper_mixed_sir_bpf_layout.py` | host | experimental | 论文 mixed SIR 复现 | 保留论文假设，复用几何 primitive。 |
| `generate_filter_sweep.py` | host | candidate | 批量生成 sweep 版图 | 改为调用器件生成器。 |
| `analyze_ads_dataset.py` | host/both | candidate | ADS dataset 分析 | 抽成 dataset reader。 |
| `analyze_filter_s2p.py` | host | stable | S 参数评分 | 抽成通用 scoring。 |
| `build_i7_fr4_optimization_dataset.py` | host | candidate | I7 FR4 训练集构建 | 参数字段配置化。 |
| `propose_i7_fr4_surrogate_candidates.py` | host | candidate | 代理模型候选生成 | 抽成 optimizer。 |
| `propose_filter_candidates.py` | host | candidate | 统一候选生成入口，当前支持 deterministic variants 配置迁移探针 | 后续承接 deterministic/surrogate 多策略入口。 |
| `tools/attic/round_candidates/make_filter_round*.py` | host | **archived** | 历史候选生成 | 2026-12-13 迁入 attic，`production_allowed=false`；能力收敛为 optimizer 配置。 |
| `tools/attic/round_candidates/make_i7_fr4_round*.py` | host | **archived** | 历史候选生成 | 同上。 |
| `tools/attic/round_candidates/make_pixel_qr_r*_candidates.py`（21 个） | host | **archived** | 历史候选生成 | 同上。 |
| `make_next_filter_candidates.py` | host | experimental | 下一轮候选生成 | 与 optimizer 合并。 |
| `patch_ads_substrate_pcvia.py` | ads | maintenance | substrate/via 修补 | 默认禁用，保留审计日志。 |
| `tools/layout/generate_microstrip_connector_layout.py` | host | stable | 生成 50R CPWG、单端/双端 SMA launch、L2 cutout、L3 reference plane 的连接器候选版图 | 支持 `--project-config` + `--layout-candidate` 从 `config/projects/hfss_sma_connector.json` 读取候选参数；当前单端优化必须让 `fixture_type=microstrip_single_connector_50r` 从配置或 params 继承，避免 CLI 漏参退回双端。 |
| `tools/hfss/audit_connector_parameters.py` | host/pyaedt | candidate | HFSS 连接器 source/project/instance 参数审计和工程 `$sma_` 变量同步 | 保留为 HFSS connector gate；禁止文本写 `.aedt`，写入只能通过 PyAEDT/API 的 `--sync-project-variables --execute --save`。 |
| `tools/hfss/replace_hfss3dlayout_layout_primitives.py` | host/pyaedt | stable | 在既有 HFSS 3D Layout 工程中统一删除并重绘 PCB 源版图，不触碰 schematic connector instance 和连接器 pin IPort | 当前用于 `SINGLE_END_SMA_CPW_30MM` 连接器 launch 优化；默认 dry-run，真实写入需 `--execute --save`，只允许 `delete source layout -> draw new layout -> recreate PCB output port`；删除生命周期包含常见 `clip/cut/crop frame` 临时裁切框，避免裁切板子后残留对象叠加参与求解；额外对象名用 `--delete-extra-name`，额外前缀用 `--delete-extra-prefix`；禁止候选级增量 cutout/direct void/局部布尔补丁，`reference_ground_cutout` 只作为旧对象清理名或评审元数据，新缺口必须由 layout generator 输出真实参考地几何，并必须使用 PyAEDT/API，不允许文本修改 `.aedt`。 |
| `tools/hfss/run_existing_hfss3dlayout_verdict.py` | host/pyaedt | stable | 对既有 HFSS 3D Layout design 执行 solve/export/postprocess，不重建版图 | 当前连接器仿真使用 `Setup_0p5to10G` / `Sweep_0p5to10G_96pt` 和 `connector_fullband_v1`；使用 `OperationLifecycle` 记录 ready/solve/export/postprocess/release 耗时，后处理 Python 子进程使用隐藏启动参数；失败时输出 AEDT messages 和诊断 JSON。 |
| `tools/hfss/reap_aedt_processes.py` | host | stable | 监控并回收本脚本启动的 non-graphical AEDT 生命周期 | 自动化入口通过 `start_aedt_reaper()` 写入 owner record，按本脚本登记的目标 PID、父 PID 和 create time 拉起隐藏生命周期监控，Windows 优先 `pythonw.exe` 防止 cmd 弹窗；脚本结束后只回收 owner record 中登记且 create time 匹配的无窗口 AEDT，未登记的 AEDT、用户 GUI 和 attach-existing 会话一律不处理，输出 summary JSON 和 JSONL event log，`--keep-open/--keep-attached` 场景不执行回收。 |
| `tools/hfss/check_aedt_non_graphical_startup.py` | host/pyaedt | stable | 检查 AEDT non-graphical gRPC 启动、版本和项目/design 加载 | 使用 `aedt_startup.py` 的 gRPC 兼容入口和 reaper；输出启动参数、进程前后状态和错误栈。 |
| `tools/hfss/check_hfss_script_classes.py` | host | stable | 检查 HFSS tool 脚本分类登记 | 读取 `tools/hfss/script_classes.json`，要求所有 `tools/hfss/*.py` 登记 runtime/class，禁止 `try_*`、`probe_*`、`scan_*` 进入 production，禁止 text unsafe 脚本作为生产路径。 |
| `tools/hfss/create_hfss3dlayout_smoke_project.py` | host/pyaedt | stable | HFSS 代码修改后的真实 AEDT API smoke gate | 使用 `hfss.session` 默认 non-graphical/new desktop，在 `.simads/aedt_smoke/` 创建独立最小 HFSS 3D Layout 工程、setup/sweep 并保存；不触碰业务工程，不直接编辑 `.aedt/.aedb` 文本。 |
| `tools/hfss/delete_hfss3dlayout_layout_primitives.py` | host/pyaedt | maintenance | 只删除 HFSS 3D Layout PCB source primitives，不重建版图 | 已登记为非 production 维护脚本；正常候选重建应使用 `replace_hfss3dlayout_layout_primitives.py`，且必须通过 PyAEDT/API 和生命周期管控。 |
| `tools/hfss/extract_hfss3dlayout_parameterized_layout.py` | host/pyaedt | diagnostic | 通过 AEDT/PyAEDT API 只读提取 HFSS 3D Layout 几何、component、pin、layer 和 distilled 版图信息 | 不解析或修改 `.aedt/.aedb`；后续纯单位转换、bbox、distill 逻辑应下沉到 `src/simads.hfss.layout_extraction`。 |
| `tools/hfss/render_hfss3dlayout_api_layout_svg.py` | host | diagnostic | 将 API 提取的 HFSS 3D Layout JSON 离线渲染为 SVG 叠层预览 | 不启动 AEDT，不读取 AEDT 数据库；后续 SVG 逻辑应下沉到 `src/simads.hfss.layout_svg` 或通用 exporter。 |
| `tools/hfss/run_hfss_quality_gate.py` | host/pyaedt | stable | HFSS 代码修改统一 gate | 按 HFSS profile 选择 host Python，串联 py_compile、HFSS pytest、AEDT API smoke；pytest 临时目录和 gate/smoke 输出固定在 `.simads/`，作为每次 HFSS 修改后的默认实测入口。 |
| `tools/hfss/rebuild_connector_pin_iports.py` | host/pyaedt | stable | 批量重建 connector pin IPort | 作为 `hfss.port_plans.ConnectorPinPortPlan` 的多端口 wrapper，默认 non-graphical/new desktop；支持从 schematic component instance 推导 component/raw/pin，执行 delete old IPort、CreatePortsOnComponents、schematic connect、validate，统一保存。 |
| `tools/hfss/inspect_aedt_project.py` | host/pyaedt | stable | 只读审计 AEDT project/design/port/object 信息 | `--backend file` 只读解析已保存 `.aedt`；`--backend pyaedt` 可非图形读取 live project，不得写回工程。 |
| `tools/reports/build_report_manifest.py` | host | stable | 生成并校验 HTML 报告资产 manifest | 读取报告目录内 HTML，抽取本地 `src`/`href`/CSS `url(...)` 依赖，生成 `report_manifest.json`；缺失 assets 或目录外引用默认失败，避免报告文件和依赖散落。 |
| `tools/plot_connector_s_curves_svg.py` | host | stable | 绘制连接器全频带 S11/S21/S22 SVG | 使用连接器 0.5-10 GHz 全频带口径，不再标注滤波器 6-8 GHz passband。 |
| `tools/plot_connector_smith_svg.py` | host | stable | 绘制连接器 S11/S22 Smith 圆图 SVG | 使用 Touchstone 复数 S 参数生成 50 ohm 归一化阻抗轨迹，用于判断 L2 cutout 长度/宽度、pad 电容和串联补偿方向。 |
| `tools/plot_connector_before_after_svg.py` | host | candidate | 生成未优化/已优化 S 参数叠加 SVG | 未优化曲线使用淡色虚线，优化曲线使用实线；用于连接器报告，不用于滤波器报告。 |
| `tools/analyze_connector_s2p.py` | host | stable | 连接器 S2P 独立评分和 Smith 指标提取 | 输出 `connector_fullband_v1`、`optimization_cost`、`connector_score`、`smith_z_*` 和 `smith_tuning_hint`，作为后续参数优化器主输入。 |
| `tools/analyze_sparams.py` | host | stable | 统一 S 参数评分 CLI | 当前支持 filter、connector 和 sp8t profile；SP8T 四端口使用 `.s4p` 和 `sp8t_four_port_connector_isolation_0p5_10g_v2` baseline-relative 评分。 |
| `tools/plot_sp8t_sparams_svg.py` | host | stable | 绘制 SP8T 四端口 through/return/isolation SVG | 输入 `sp8t` trace CSV，显示 S21、S43、四端口最差回损和输入/输出最差隔离，横轴固定 0.5-10 GHz，用于实板四端口报告页。 |

## 3. 可复用模块清单

| 模块 | 优先级 | 来源脚本 | 职责 |
|---|---|---|---|
| `simads.config` | P0 | `ads_profiles.py` | profile、路径、workspace、library、template、substrate。 |
| `simads.config.pipelines` | P1 | `check_pipeline_contract.py`、`run_ads_filter_candidate.py`、`run_ads_filter_sweep.py` | pipeline contract、脚本绑定、单位、层、端口、频段和评分配置。 |
| `simads.logging` | P0 | `run_ads_filter_candidate.py`、`run_ads_filter_sweep.py`、`ads_run_rfpro_fem.py` | 阶段日志、耗时、错误分类。 |
| `simads.scoring` | P0 | `analyze_filter_s2p.py`、`analyze_sparams.py` | S 参数指标、目标函数、评分权重；`touchstone.SParameterNetwork` 统一抽象 S2P/S3P/S4P/S5P/S6P 解析，`systems.ScoringSystemSpec` 固化不同评分系统的 Touchstone 端口数、profile 目录、baseline 能力和核心指标族，例如 filter/connector=S2P、SP8T=S4P。 |
| `simads.data` | P0 | `analyze_ads_dataset.py`、`export_ads_fem_dataset.py` | CSV、dataset、Touchstone、summary。 |
| `simads.geometry` | P1 | `generate_*_layout.py`、`check_layout_contract.py` | Point、BBox、Rect、Path、Polygon、Via、Port、Transform、通用 layout contract 和拓扑专项 layout gate。 |
| `simads.exporters` | P1 | `generate_*_layout.py` | DXF、SVG、params.json、DRC、dimension check。 |
| `simads.ads.workspace` | P1 | `ads_import_dxf_add_ports.py`、`ads_profiles.py` | workspace/library/cell/view 门禁。 |
| `simads.ads.layout` | P1 | `ads_import_dxf_add_ports.py` | DXF/GDS 导入、端口、pin、layer、unit。 |
| `simads.ads.emsetup` | P2 | `ads_clone_emsetup_template.py` | emSetup 模板复用。 |
| `simads.ads.rfpro` | P2 | `ads_run_rfpro_fem.py` | RFPro/FEM 启动、等待、超时、结果定位。 |
| `simads.optimizer` | P2 | `propose_i7_fr4_surrogate_candidates.py`、`make_*` | 参数空间、候选生成、代理模型、EI。 |
| `simads.optimizer.variants` | P2 | `make_i7_fr4_round*.py` | deterministic variant 配置读取、seed 参数更新和 plan CSV 行生成。 |
| `simads.reports` | P2 | 报告生成脚本和模板 | HTML/PDF 报告、图片资产、公式表。 |
| `simads.common.jsonio` | P2 | `tools/hfss/*`、report/plot/scoring CLI | UTF-8 JSON object 读取、JSON 写入和 API 对象默认序列化；CLI 不再复制 `_json_default`。 |

## 3.1 2026-08-07 独立评审结论

本轮评审以 `tools/` 与 `src/simads/` 的实际代码为准，结论如下：

| 类别 | 发现 | 处理策略 |
|---|---|---|
| HFSS 脚本治理 | 最近新增的 extractor/renderer/delete 工具未登记到 `script_classes.json`，导致脚本分类 gate 失败。 | 先修复 registry；之后新增 HFSS 脚本必须先登记 class/runtime/production_allowed。 |
| JSON/CSV/helper 重复 | `tools/hfss` 中 `_json_default` 大量复制，`tools` 中 `read_json/read_csv/repo_root` 也重复。 | 先下沉 JSON helper 到 `simads.common.jsonio`；后续分批收敛 CSV 和 repo root helper。 |
| HFSS 工程文件 helper 重复 | `_project_sidecars`、`_backup_project` 在多个维护脚本中重复。 | 下沉为 `simads.hfss.project_files`，并统一备份 `.aedt/.aedb/.aedtresults` 规则。 |
| HFSS port/component API 重复 | component instance、schematic port、port info 枚举在 probe/try/rebuild 脚本中重复。 | 下沉到 `simads.hfss.ports`，生产脚本禁止复制探索脚本片段。 |
| Layout extractor/renderer 过厚 | 新增 extractor/renderer 是可复用逻辑，但目前仍主要在 `tools/hfss`。 | 下一轮把纯解析、distill、SVG 渲染下沉到 `src`，工具保留薄 CLI。 |
| 历史 round 脚本扩散 | pixel QR 和 I7 round 脚本仍有大量重复变体 helper。 | 优先配置化迁移，完成后归档或删除 legacy 脚本。 |

## 4. 运行时规则

每个脚本必须声明运行时：

| Runtime | 说明 |
|---|---|
| `host` | 使用 uv venv，适合生成器、评分、优化、报告。 |
| `ads` | 使用 ADS Python，适合 `keysight.ads.de`、AEL、RFPro/FEM。 |
| `both` | 两边都可运行，但必须说明功能差异。 |

脚本登记模板：

```text
script:
runtime:
status:
inputs:
outputs:
profile fields:
writes workspace: yes/no
safe to rerun: yes/no
log path:
failure classes:
replacement plan:
```

## 5. 禁止继续扩散的模式

```text
禁止把 round 编号写成新的长期脚本。
禁止在生成器里写死 ADS 安装路径或 workspace 路径。
禁止在 ADS API 脚本里静默 patch 工程文件。
禁止评分脚本只服务于某一个候选文件名。
禁止没有日志阶段的长时间仿真脚本。
禁止新增脚本但不登记 runtime/status/input/output。
```

## 6. 近期动作

```text
P0 给现有 tools/*.py 建立脚本登记表。
P0 给 ADS 相关脚本补阶段日志和错误分类。
P0 把评分函数从 analyze_filter_s2p.py 中抽成通用 scoring 模块。
P1 把 generate_*_layout.py 中重复的 DXF/SVG/几何函数抽出。
P1 把 round 专用候选脚本改为配置驱动。
P1 新增 round 脚本迁移索引检查 gate，迁移或归档前必须通过。
P2 建立 src/simads 包和兼容 CLI。
```
## 7. 已落地的第一批重构

Last updated: 2026-08-04

本轮开始按框架执行 P0 级重构，但不移动旧目录、不删除旧脚本，先建立兼容模块和可追溯运行产物。

已完成：

| 项 | 内容 |
|---|---|
| `src/simads/config` | 新增 profile 配置模块，集中管理 home/company ADS 路径、workspace、library、template cell、substrate、ADS Python 和 host Python。 |
| `tools/ads_profiles.py` | 改为兼容转发层，旧脚本继续使用原导入方式。 |
| `src/simads/runtime` | 新增 run id、state、run manifest、artifact manifest、文件 hash 和错误分类 helper。 |
| `tools/run_ads_filter_candidate.py` | 保持旧 CLI 兼容，新增 `--project-id`、`--round-id`、`--run-id`、`--run-dir`，并输出 `run_manifest.json`、`artifact_manifest.json`、`state.json`。 |
| `tools/run_ads_filter_sweep.py` | 保持旧 CLI 兼容，向单候选入口传递 project/round，并在 summary 中规划 `status/error_class/failed_step/elapsed_s/run_id/profile_id/score_version` 字段。 |
| `tools/check_ads_profile.py` | 新增 profile 快速校验入口，不启动 ADS/FEM。 |
| `tools/check_ads_python_env.py` | 增加 `--profile`，作为 ADS API import smoke test 入口。 |
| `pyproject.toml` | 新增 `sim-ads-automation` 包配置，支持后续 uv/pip editable 管理。 |

已验证：

```text
py_compile tools/*.py + src/simads/*.py 通过。
run_ads_filter_candidate.py --dry-run 通过。
run_ads_filter_sweep.py --dry-run 通过。
check_ads_profile.py --profile home --require-template 通过；layer_map 缺失为 WARN，导入脚本已有 generated-DXF fallback。
ADS Python check_ads_python_env.py --profile home 通过，keysight.ads.de/ael/dataset、keysight.edatoolbox、keysight.pwdatatools 均可导入。
```

后续动作：

```text
1. 把 run manifest 中的 run_id 回填到 score.csv 和 sweep_summary.csv。
2. 把 manifest/state 输出扩展到失败候选和 prepare-only/skip-fem 场景的完整 artifact 记录。
3. 建立 DATA_SCHEMA_REGISTRY.md，固定 profile/candidate/run/artifact/score/training dataset 字段。
4. 再抽 geometry/exporters/scoring 模块，不急于移动 ADS API 子脚本。
```



### 3.2 2026-12-13 参数化通道新增脚本登记

| 脚本 | Runtime | 状态 | 定位 | 可复用处理 |
|---|---|---|---|---|
| `tools/hfss/build_diff_via_channel.py` | host/pyaedt | production | 由 spec 生成差分过孔通道 HFSS 3D 模型（37 变量；`--plan-only` 只出几何计划） | 保持 CLI；几何逻辑在 `simads.hfss.via_channel` |
| `tools/hfss/solve_param_channel.py` | host/pyaedt | production | 求解 + 导出 s4p + 写 run.json（变量快照） | 保持 CLI |
| `tools/hfss/export_param_channel.py` | host/pyaedt | production | 对已求解工程只做 Touchstone 导出（不重解） | 保持 CLI |
| `tools/workflows/run_param_channel.py` | host | production | W12：按变体重建→求解→导出→打分，出扫描表（含 `--preclean`） | 保持 CLI，内部调用上面三个 + 打分器 |
| `tools/workflows/param_objective_status.py` | host | diagnostic | 从磁盘产物生成目标达成矩阵 | 只读，不产生新数据 |
| `tools/score_channel_mixed_mode.py` | host | stable | 通道 s4p 打分：自动识别混合模导出（Diff/Comm）或单端端子 | 与 `analyze_sparams.py` 并列，后续可并入 `simads.scoring` |
| `tools/plot_channel_svg.py` | host | diagnostic | 通道 plan/侧视/连接器放大 SVG（优先用 `plan_solids`） | 只读 |
| `tools/plot_corner_table_svg.py` | host | diagnostic | 参数角点表 SVG（Zdiff/SDD11/SCD21 + 门限线） | 只读 |
| `tools/plot_stub_compare_svg.py` | host | diagnostic | 两个混合模 s4p 的 SDD21/SCD21 对比 SVG | 只读 |
| `tools/extract/extract_lane_params.py` | host | diagnostic | 从 lane golden JSON 提取真实参数（端口/路径/焊盘/过孔） | 供 S2 建模使用 |
| `tools/extract/trace_centerline.py` | host | diagnostic | 走线中心线提取（line+arc 拟合，合成线条自测 PASS） | R91 未关，残差 1.06 mm |
| `tools/hfss/check_port_placement.py` | host | diagnostic | 端口位置门禁（历史遗留，本轮登记） | 只读 |

| `tools/workflows/log_env_snapshot.py` | host | stable | 环境快照（Python/pyaedt/AEDT/许可/核数/Git）→ runs/env_snapshot.json + docs/dsp_sim/ENV_LOG.md | 版本变化后必须重跑 |
| `tools/workflows/build_round_index.py` | host | diagnostic | 轮次报告索引（130 份 → ROUND_INDEX.md），只读扫描 | 新增报告后重跑 |
| `tools/workflows/check_log_conventions.py` | host | stable | W13 日志规范门：五类日志存在/字段/新鲜度/索引覆盖 | 已接 check_all |

## 3.3 2026-12-13 脚本/工作流登记收敛（W14 / W15）

**背景**：`tools/**/*.py` 共 267 个（根目录 113 个），此前只有 `tools/hfss/*.py` 有登记表，
`tools/workflows/*.py` 有 20 个既不被任何工作流引用、也没标用途的脚本。

**统一为一张表**：`tools/script_registry.json`（267 条，继承 hfss 的 56 条策展分类），
字段 `class / runtime / production_allowed / notes`；分类取值见 `classes`。

**两道新门禁**：

| 工作流 | 入口 | 检查 |
|---|---|---|
| `w14_script_registry` | `tools/workflows/check_script_registry.py` | 磁盘上每个脚本都登记；登记表无失效条目；class 合法 |
| `w15_workflow_registry` | `tools/workflows/check_workflow_registry.py` | 每个工作流 7 个字段齐全；entry 存在且已登记且非 legacy；checks 结构合法（允许 `{placeholder}` 形式）；artifact 未产出只 WARN；`tools/workflows/*.py` 无孤儿（须被引用或标 diagnostic/maintenance/probe/helper） |

`check_all.py` 现在是 **5 关**：`w0 → w14 → w15 → w13 → w7`。

**本轮处置的孤儿脚本**：

| 类别 | 脚本 | 处置 |
|---|---|---|
| standalone 工具 | `check_all`、`run_workflow`、`build_evidence_index`、`build_round_index`、`log_env_snapshot`、`param_objective_status`、`check_script_registry`、`check_workflow_registry`、`summarize_ads_hfss_verdict` | 登记为 diagnostic/maintenance + `notes="standalone"` |
| round 时代一次性 | `ablate_golden`、`build_golden_model`、`edb_ports_make`、`fix_ports_solve`、`port_readback`、`rebuild_ports_v2`、`rebuild_ports_validate`、`solve_golden_gui`、`solve_golden_wait`、`write_golden_com`、`try_edge_port` | `production_allowed=false` + notes 指向 `TODO.md` 的 S1 |

**遗留**：`w11_golden_solve` 声明的 `runs/golden_solve.json` 从未产生（WARN，见 TODO W1）。

### 3.4 2026-12-13 根目录收敛（tools/ 只放跨域 CLI）

**问题**：`tools/` 根目录 113 个脚本，其中 round 时代候选生成器（`make_*_r<NN>_*`、`make_*_round*`）29 个、
项目专用一次性脚本 14 个，全部堆在根目录。

**处置**：

| 动作 | 数量 | 去向 |
|---|---|---|
| 退役（零引用、项目专用） | 14 | `tools/attic/`，`production_allowed=false` |
| 归档（round 时代候选生成，已被 optimizer 配置取代） | 29 | `tools/attic/round_candidates/` |
| 保留在根目录（跨域 CLI：评分/绘图/契约检查/环境/候选策略） | 70 | 不变，见 `tools/README.md` |

**新增规则（W14 脚本登记门强制）**：

1. 根目录不允许 `make_*_r<digits>_*` / `make_*round*` 这类 round 时代脚本；
2. 根目录每个脚本必须有模块 docstring（顺带修掉 5 个带 UTF-8 BOM、`ast.parse` 会报
   "invalid non-printable character U+FEFF" 的文件）；
3. 退役脚本一律 `git mv` 进 `tools/attic/` 并标 `maintenance` + `production_allowed=false`；
4. 地图由 `tools/workflows/build_tools_index.py` 生成到 `tools/README.md`（勿手改）。

**当前结构**：全仓 269 个脚本 = 根目录 70 + 子目录 156 + attic 43。

### 3.5 2026-12-13 仓库根目录清零（`D:\Work\ADS_AUTO_SIM\*.py`）

**问题**：根目录躺着 **14 个 `runs_*.py`**（2026-12-12 做 TX1 golden 模型时的探针/求解脚本）。
它们不在 `tools/` 下，**任何登记/门禁都看不到**——既没登记、也没人知道还算不算可用。

**处置**：全部 `git mv` 到 `tools/attic/golden_runs/`，附 `README.md`（原路径 → 现路径 + 当时用途），
登记为 `maintenance` + `production_allowed=false`。历史报告里的命令按该 README 换算，报告不重写。

**新增规则（W14 强制）**：**仓库根目录不允许出现 `*.py`**。脚本只能放 `tools/`（或 `src/`），
否则 `check_script_registry` FAIL（`repo_root_scripts` 字段会直接列出违规文件名）。

**当前结构**：全仓 283 个脚本 = `tools/` 根 70 + 子目录 156 + `attic/` 57（含 `golden_runs/` 14、`round_candidates/` 29、其余 14），根目录 0。

## 6. HFSS 运行过程文件（2026-12-13 清理，规则固化）

**问题**：仓库里散着 421 个 AEDT 运行过程文件（`.aedt`、`.aedtresults/`、`.lock`、`.pyaedt`），
约 1.5 GB；其中 **34 个 `.aedt/.asol` 还被 Git 跟踪**（违反 §10.4「外部工程文件不入库」）。

**处置**：

| 动作 | 内容 |
|---|---|
| 取消跟踪 | 34 个 `.aedt/.asol` → `git rm --cached`（文件仍在本地），`.gitignore` 增加 `*.aedt`、`*.asol`、`*.aedt.log`、`*.events.jsonl` |
| 清理 | `tools/workflows/clean_aedt_runtime.py --apply`：残留锁 5 个、`.simads` 临时结果 10 个（30 MB）、被取代的 `baseline/BL_*`/`PP_*` 结果 47 个（174 MB）、历史 `golden/**` 结果 21 个（542 MB）——共 **746 MB** |
| 保留 | `baseline/BL_1797086470*`（`BASELINE.md` 引用的 40 GHz 差分口基线）、`rebuild/**` 当前变体结果（重出 s4p 用） |
| 规则 | 运行过程文件一律可重建：`clean_aedt_runtime.py` 默认 dry-run，`--scopes` 选择范围，`--apply` 才删 |

**复跑**：

```powershell
python tools/workflows/clean_aedt_runtime.py                 # 先看
python tools/workflows/clean_aedt_runtime.py --apply --scopes locks,simads,baseline
```

**剩余**：14 个 `.aedtresults/`（约 774 MB）在 `rebuild/**` 下——属于当前变体，需要重出 s4p 时有用；
不再需要时用 `--scopes rebuild` 清理（TODO T4）。
