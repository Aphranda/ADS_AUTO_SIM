# 待办（TODO）

Status: Active
Domain: DSP_SIM / TODO
Canonical: `docs/dsp_sim/TODO.md`
Related: `docs/dsp_sim/LOG_CONVENTIONS.md`、`docs/dsp_sim/HANDOVER.md`、`docs/arch/PYTHON_SCRIPT_MANAGEMENT.md`、`docs/WORKFLOWS.md`
Last updated: 2026-12-13
Owner: DSP_SIM

> 规则：每条待办要有**触发条件 + 复验判据**，完成即在此打勾并写明证据路径。
> 门禁相关项不允许"口头完成"。

## 1. 复核点（上一轮日志收敛时留下的三条，作为待办）

| # | 待办 | 触发条件 | 复验判据 | 状态 |
|---|---|---|---|---|
| T1 | 决定 130 份旧 `ROUND_*` 报告是否补齐 `REPORT_TEMPLATE` 分节 | 若需要按模板检索/引用旧报告 | 补齐后 `check_log_conventions` 的 legacy 数为 0；或明确接受豁免（则关闭本项） | ☐ 待决策 |
| T2 | 确认 `.gitignore` 放行比例（`manifest.json` + `runs/*.json` 入库、`*.log` 本地）是否合适 | 仓库体积或复现需求变化 | `git ls-files projects/*/runs | wc -l` 与 `git count-objects -vH` 可接受；原始日志仍可从 W12 重跑获得 | ☐ 待确认 |
| T4 | HFSS 运行过程文件（`.aedtresults/`、`.lock`、`.pyaedt`）定期清理 | 工作树体积变大或出现 stale lock | 跑 `tools/workflows/clean_aedt_runtime.py --apply`；剩余 14 个 `rebuild/**` 结果目录（774 MB）是否清由本项决定 | ☐ 定期 |
| T3 | 是否收紧"任何新 JSON 必须带 schema_version/kind/verdict" | 出现新的记录类型 | `check_script_registry` / `check_log_conventions` 的 STRICT 列表覆盖全部新产出 | ☐ 待决策 |

## 2. 脚本收敛（本轮新增）

| # | 待办 | 现状 | 判据 | 状态 |
|---|---|---|---|---|
| **L-01** | **版图代码化改造（LAYOUT-CODE-01）**：几何在代码里生成 layout → 导入 → HFSS 只建端口 + 求解 | 复核（按"端口在 HFSS 内生成"口径）：**几何违规只剩 5 个** —— `src/simads/hfss/layout.py`（根因）、`layout_ops.py` 的几何部分、`build_diff_via_channel.py`、`run_param_pair.py`、`write_golden_com.py`（maintenance）；端口类工具全部合规 | `src/simads/hfss/layout.py` 不再 `modeler.create_*`；`build_diff_via_channel` 输出 layout JSON 后导入；审计 "layout-code-01 exceptions" 例外表为空 | ☐ **最高优先** |
| S1 | 11 个"round 时代"一次性脚本：折叠进工作流或删除 | `tools/workflows/` 下 `ablate_golden.py`、`build_golden_model.py`、`edb_ports_make.py`、`fix_ports_solve.py`、`port_readback.py`、`rebuild_ports_v2.py`、`rebuild_ports_validate.py`、`solve_golden_gui.py`、`solve_golden_wait.py`、`write_golden_com.py`、`try_edge_port.py`（登记表里已标 `production_allowed=false`） | 删除或改造成 W 系列入口；脚本登记表无 leftover | ☐ |
| S2 | ~~`tools/` 根目录脚本分流~~ | 已从 113 降到 **70**：14 个项目专用脚本 → `tools/attic/`，29 个 round 时代候选生成器 → `tools/attic/round_candidates/`；地图见 `tools/README.md` | 剩余 70 个按域再分流（可选） | ☑ 部分完成 |
| S3 | 脚本登记表的启发式分类需要人工复核（267 条里 `production_allowed=true` 的一批可能含一次性脚本） | 本轮用 `check_script_registry --emit` 生成 | 逐个目录复核后 `notes` 写清用途 | ☐ |

## 3. 工作流收敛（本轮新增）

| # | 待办 | 现状 | 判据 | 状态 |
|---|---|---|---|---|
| W1 | `w11_golden_solve` 未被执行过（声明的 `runs/golden_solve.json` 从未产生） | 门禁给 WARN | 跑一次 w11 并产出该文件，WARN 消失 | ☐ |
| W2 | `tools/workflows/` 里 9 个 standalone 工具（check_all、run_workflow、build_evidence_index、build_round_index、log_env_snapshot、param_objective_status、check_script_registry、check_workflow_registry、summarize_ads_hfss_verdict）是否要注册成 w 系列 | 登记表标 `standalone` | 决定后 `check_workflow_registry` 无 WARN | ☐ |
| W3 | `w12_param_channel` 的 60 mm / 401 点配置在本机不可行（MPI 6×4 GB） | 基线已改 50 mm | 文档/参数里不再出现 60 mm 默认 | ☐ |

## 4. 日志与证据

| # | 待办 | 判据 | 状态 |
|---|---|---|---|
| L1 | 新轮次的 `ROUND_<NN>_REPORT.md` 按模板写（≥ROUND_43 强制） | `check_log_conventions` 的 "(new) non-conformant" 为 0 | ☐ |
| L2 | 每次换版本重跑 `log_env_snapshot.py` | `env_snapshot.json` 的 age ≤ 90 天且与 `TOOL_REGISTRY.md` 一致 | ☐ |
| L3 | `runs/<run_id>/logs/` 只保留最近 N 次（体积控制） | 目录总量可接受；manifest 永久保留 | ☐ |

## 5. 本轮已完成（留档）

- ✅ 全仓脚本登记表 `tools/script_registry.json`（267 条）+ **W14 门禁**
- ✅ 工作流登记门 `check_workflow_registry.py`（16 个工作流自洽性检查）+ **W15 门禁**
- ✅ `check_all` 现在跑 **5 关**：w0 → w14 → w15 → w13 → w7
