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
- **输入**：docs/dsp_sim/LOG_CONVENTIONS.md、LOG_INDEX.md、PARAM_ATTEMPT_LOG.md、MANUAL_INTERVENTION_LOG.md、uns/*.json
- **产物**：projects/dsp_cpwg_baseline/runs/log_conventions.json
- **门禁**：erdict == PASS 且 ailed == 0；已接进 check_all.py（--no-smoke 也会跑）
- **检查项**：四份日志文档存在且头部 5 键齐全；新运行记录带 schema_version/kind/verdict；证据索引引用不失效；尝试日志列与"别再做"清单；介入日志字段；旧报告/旧记录按 D-LOG-01 祖父级 WARN
- **失败处置**：缺文档或新记录缺字段直接 FAIL；旧档案只 WARN，不重写历史

## W19 远程 HFSS 长跑：只读监视、重启续跑、完成后检（新增，2026-12-22）

**含义**：HFSS 求解在另一台 Windows 仿真机上跑数小时~数天。控制机与仿真机分离时，最危险的不是慢，而是把「还在跑 / 被重启打断 / 重跑回退」误判成进度。用 2026-12-21→22 J15_RX8_TOP 的 44 h 实际长跑（两轮、重启一次、最后 301 basis 上限结束）把这套经验固化成状态机 + 机读后检。

**入口**：`tools/workflows/remote_hfss_longrun.py`

**调用**：`python tools/workflows/run_workflow.py w19_remote_hfss_longrun --set out_dir=<out_dir> --set results_dir=<*.aedtresults\<design>.results>`；或直接 `python tools/workflows/remote_hfss_longrun.py --out <out_dir> [--results <results_dir>] [--s4p <s4p>] [--json <audit.json>]`。

**输入**

- `out` 目录：`solve.json`（远端 runner 写的契约）、`solve.log`、`raw/*.s4p`；
- 工程结果目录 `*.aedtresults\<design>.results`：`*.profile`（Basis Element / S Matrix Error）、`*.EMConvData`（自适应 IsConverged / PassNo）、`*_SU.txt`（采样数）。

**步骤**

1. **启动**：经 WMI `Win32_Process.Create` 在仿真机会话里跑 pyAEDT 无 GUI `analyze_setup(setup, cores=16, tasks=1, use_auto_settings=False)`；脚本只追加 `solve.log`，结束才写 `solve.json`。
2. **监视**（只读）：进程只读 `solve.log` / `solve.json` / `profile` / `EMConvData` / `ansysedt` 进程 / 锁文件；
   - 网格细化（adaptive）阶段：`EMConvData` 的 `PassNo`、`IsConverged`、overall `MaxMagDeltaS`、`SolvedElements`；
   - 插值扫频阶段：`profile` 的 `Basis Element #`，进度 = 当前 Basis / `InterpMaxSolns`（这里是 301）。
3. **快照**：只读复制 `.sd`（可含未完成态）为带时间戳的 zip + README（源、mtime、大小、SHA256、端口序），不动结果目录。
4. **异常处置**：重启/异常退出后先确认进程、读 Windows 事件、看 `solve.json` 是否缺；不拿 SU 文件数猜进度。
5. **完成后检**：`python tools/workflows/remote_hfss_longrun.py --out <out_dir> --results <results_dir> [--json <audit.json>]`，读 `solve.json` + `profile` + `EMConvData` + `s4p`，写审计 JSON。

**状态机**：`preflight → launched → adaptive → sweeping → exported → verified`

- 打断分支：`sweeping → interrupted`（无 solve.json、进程全无）→ `relicensed` → `resumed`。重启后 HFSS 只保证**已收敛的 adaptive 网格**还在；插值扫频回退到更早检查点（本次 #182 → #169），用「profile 中同一 Basis # 出现第二段」识别回滚。
- `exported` 后才是 `verified`；`solve.json.status == solved` 不等于 `target_met`：本次 #301 停在 **0.329%**（门限 0.25%），`completion=max_basis`。

**产物**：审计 `<run.json>`（`schema_version/kind/verdict/state/problems`；`run` / `s4p` / `profile` / `adaptive` 四块）。

**门禁（机读）**：`verdict == PASS` 当且仅当 `solve.json.status=solved`、`analyze_ok=true`、`s4p` 存在且 >1 kB、Touchstone 头为 `# GHz S MA`、端口数 = `--expect-ports`（默认 4）、≥2 个严格递增频点、`profile` 至少有一条 Basis 记录。点数（本次 896）、均匀性、频段端点与 `target_met`（末点 ≤0.25%，默认只报告；`--require-target` 才作为门禁）都写入审计 JSON。

**失败处置（踩过的坑）**

| 现象 | 根因 | 处置 |
|---|---|---|
| 重启后 pyAEDT 打不开/许可失败 | 1055 端口被旧 v231 `lmgrd` 占了（`switch_ansys_license.ps1 -Target 2026` 后才是 2026 PLE） | 切回 2026 许可再启动；重启后先查端口属主 |
| 重启后报锁/工程占用 | 上次残留 `*.aedt.lock`（进程已死） | 先查无 ansysedt/hf3d/python solve 进程，把锁移到 `stale/` 再启动 |
| 重启后 basis 误差从 1.2% 跳回 9.8% | 插值扫频进度回退 | 看 `profile` 是否出现重复 Basis # 段（`rollbacks`）；以最后一段为准，不能拿重启前高水位当进度 |
| `ExportNetworkData` gRPC 报 Failed | pyAEDT 2026 gRPC 接口失败 | 等 `export_touchstone` 回退（本次 626,383 B，896 点，成功） |
| 跑满 301 点仍 0.329% | `InterpTolerance=0.25%` 极严 + 高频谐振难拟合，达到 `InterpMaxSolns=301` 上限 | `solved` 但 `target_met=false`/`completion=max_basis`；要 0.25% 只能加 basis 预算或放宽门限，不要误报“达标” |
| 进度窗口/解析把重启前后混在一起 | profile 在重启后追加第二段（旧高水位仍在） | 分段：索引非递增即开新分支；SU 文件数 ≠ s4p 输出点数（896 是插值输出网格） |

**只读监视的约束**：求解中不另开 AEDT / 不再 pyAEDT 连接做 CPU 重活；状态全部来自 SMB 拷贝的文本（`solve.json`/`profile`/`EMConvData`/`*.sd`）与 `Get-Process` 只读查询。每 10 s 刷新不会影响求解。

**证据样例（2026-12-22）**：`J15_RX8_TOP`：12-20 13:21 启动，自适应 8 轮 16:10:30 收敛；扫频从 16:10:30 开始；12-21 16:14 机器意外重启（Event 41）→ 17:35 许可切回 2026 后重启求解；`profile` 出现重复 Basis # 段（rollbacks=1），以最后一段为准；12-22 09:36:40 `solved`，301 basis，0.329%，s4p 896 点。W19 后检 PASS（target_met=false，completion=max_basis）。

## W20 远程 HFSS 长跑启动：preflight → WMI 启动 → 回执（新增，2026-12-22）

**含义**：把 W19 状态机的 `preflight → launched` 段做成可执行入口，不再靠人工 SSH 拼命令。它只做启动前体检和创建已通过验证的 solve 脚本进程，不打开 AEDT，不做求解。

**入口**：`tools/workflows/remote_hfss_launch.py`

**调用**：`python tools/workflows/run_workflow.py w20_remote_hfss_launch --set launch_spec=<launch_spec.json>`；或直接 `python tools/workflows/remote_hfss_launch.py --spec <launch_spec.json> --json <launch_receipt.json>`（加 `--dry-run` 只做 preflight，不创建进程）。

**输入**：launch spec JSON 字段 `host / user / identity_file / remote_script / remote_python / remote_out / remote_results / remote_lock / expected_design`。

**步骤**

1. **preflight（只读，经 SSH → PowerShell）**：remote_script 与 remote_out 存在；`solve.json` 不存在（否则已完成或中断）；同名 solve python 进程不存在；`ansysedt` / `hf3d` / `HFSSCOMENGINE` 不存在；`*.aedt.lock` 不存在；1055 端口属主 lmgrd 路径含 `2026`（`license_owner_ok`）。
2. **launch**：`Invoke-CimMethod Win32_Process.Create` 执行 `"<remote_python>" "<remote_script>"`，3 s 后检查 PID 仍存活，返回 `pid / alive / return_code`。
3. **回执**：写 `launch_receipt.json`（`preflight / launch / verdict / state / problems`）；随后由 W19 从 `launched → adaptive → sweeping → exported → verified` 接手。

**状态机**：`preflight → preflight_ok`（dry-run，verdict PASS / state `preflight_ok`）；`preflight → preflight_failed`（verdict FAIL）；`preflight → launched`（verdict PASS）；`preflight → launch_failed`（verdict FAIL）。

**产物**：`{run_json}`（launch receipt，含 preflight 原始探针结果与 pid）。

**门禁（机读）**：`verdict == PASS` 且 `state == launched`（dry-run 的 `preflight_ok` 不通过该门禁）。

**失败处置**：preflight 报 solve.json 已存在 → 查 W19 后检/是否中断；lock 存在 → 确认无进程后移 `stale/`；有 ansysedt/hf3d/同名 python → 不重复启动；1055 不是 2026 PLE → 先跑 `switch_ansys_license.ps1 -Target 2026`；ssh/powershell 无 JSON → 查 SSH 密钥 / 连通性。**状态说明**：`remote_hfss_launch.py` 已 py_compile，未做实机启动验证（按 2026-12-22 指令暂不实测）；首次使用请先 `--dry-run`。
