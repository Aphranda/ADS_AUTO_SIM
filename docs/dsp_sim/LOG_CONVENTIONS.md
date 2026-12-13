# 日志规范（LOG CONVENTIONS）

Status: Active v1.0
Domain: DSP_SIM / LOG
Canonical: `docs/dsp_sim/LOG_CONVENTIONS.md`
Related: `docs/REPORT_TEMPLATE.md`、`docs/arch/ADS版图自动仿真项目框架设计.md` §8.3 / §8.11 / §10.4、`docs/flow/FLOW_MANUAL_INTERVENTION_LOG.md`、`docs/dsp_sim/PARAM_ATTEMPT_LOG.md`、`docs/dsp_sim/EVIDENCE_INDEX.md`
Last updated: 2026-12-13
Owner: DSP_SIM

> 本文把体系文件里分散的日志规定落成本项目唯一口径。
> 依据（逐条可追）：
> - **§8.3 日志与可观测性**：每阶段记录时间、输入、命令、环境、stdout/stderr、产物路径、退出码、异常类型与栈；
> - **§8.11 人工介入记录**：人工操作必须留 run_id/operator/time/动作/原因/前后证据/对复现性的影响；
> - **§10.4 进度记录路由**：layout/结果/运行日志/manifest/tmp 落盘位置与 `run_id` 命名；
> - **`docs/REPORT_TEMPLATE.md`**：每轮交付的报告骨架（§0–§7）；
> - **`docs/arch/PYTHON_SCRIPT_MANAGEMENT.md`**：脚本必须先登记再进生产。

## 1. 日志分五类（缺一不可）

| 类别 | 回答什么 | 唯一位置 | 必需字段（缺一即不通过） |
|---|---|---|---|
| **运行日志** run log | 这次跑的是什么、怎么跑的 | `projects/<id>/runs/<run_id>/logs/run.log` + `manifest.json` | `run_id`、`timestamp`、`backend`、`route`、`command`、`env`(python/AEDT 版本)、`status`、`artifacts[]`、`metrics{}`、`exit_code`、`duration_s` |
| **轮次报告** round report | 这一轮交付了什么、结论与证据 | `docs/dsp_sim/ROUND_<NN>_REPORT.md` | 头部 5 键（Status/Domain/Canonical/Related/Last updated）+ §1–§6 节 |
| **尝试日志** attempt log | 试过什么、为什么失败 | `docs/dsp_sim/PARAM_ATTEMPT_LOG.md`（参数化专项） | 每行：`#`、时间、尝试、结果、证据路径、结论；并有"别再做"清单 |
| **人工介入** intervention | 人手动过什么（GUI/进程/文件） | `docs/dsp_sim/MANUAL_INTERVENTION_LOG.md`（项目级索引）+ run 目录明细 | `intervention_id`、`time`、`operator`、`level`(L0–L3)、`action`、`reason`、`scope`、`reproducibility_impact`、`script_update_needed` |
| **决策记录** decision | 为什么改成现在这样 | `docs/dsp_sim/PARAM_MODELING.md` 对应章节 + 本文件 §4 的 ID | 决策 ID、日期、背景、选项、结论、作废了哪条旧结论 |

## 2. `run_id` 与落盘（照抄 §10.4）

```text
<backend>_<project-short>_<candidate-or-sweep>_<route>_<YYYYMMDD_HHMMSS>
例：hfss_paramchannel_quick_base_diffport_20261213_000312
```

| 内容 | 位置 | Git |
|---|---|---|
| manifest（可引用记录） | `projects/<id>/runs/<run_id>/manifest.json` | **提交**（.gitignore 已放行） |
| 阶段原始日志 | `projects/<id>/runs/<run_id>/logs/*.log`、`events.jsonl` | 本地（可复现，体积大，忽略） |
| 汇总/裁决 JSON | `projects/dsp_cpwg_baseline/runs/*.json` | **提交**（审计与证据索引直接读） |
| 结果（sNp/score/图） | `projects/<id>/results/<run_id>/` | 提交（小文件） |
| 中间文件 | `projects/<id>/runs/<run_id>/tmp/` | 忽略 |
| 外部工程（.aedt/.aedb/.aedtresults） | `D:\Work\ADS\...` 或项目下 `rebuild/` | 忽略（除 spec/build/run/score 记录） |

> 当前实况（2026-12-13）：本项目 `runs/` 还是**扁平 JSON**（如 `runs/param_channel_sweep.json`），
> **已对齐**（D-RUNID-01 关闭）：W12 现在每个变体先建
> `projects/Diff_Via_Sim/runs/<run_id>/`，内含 `manifest.json`（14 个标准字段）与
> `logs/{build,solve,score}.log`；汇总仍写 `runs/param_channel_*.json` 供对比表使用。
> 首个实例：`runs/hfss_paramchannel_logdemo_diffdiff_20261213_091930/`。

## 3. 强制规则（会被门禁检查）

1. 每轮交付必须有 `ROUND_<NN>_REPORT.md`，头部 5 键齐全、§1–§6 存在；
2. 每份运行记录 JSON 必须有 `schema_version`、`kind`、`verdict`（或 `status`）、`generated_at`；
3. 每条结论必须能在 `EVIDENCE_INDEX.md` 找到对应证据文件；
4. 任何人工介入（kill 进程、删 lock、删临时脚本、手改工程）必须当天进 `MANUAL_INTERVENTION_LOG.md`；
5. 结论变化时必须：改 `PARAM_MODELING.md` + 在 `PARAM_ATTEMPT_LOG.md` 记一行"更正"，并标注作废的旧结论；
6. 一次性脚本一律不留：要么删（用途记入尝试日志 §3），要么提升进 `tools/` 并登记 `script_classes.json`。

## 4. 决策与欠账台账

| ID | 日期 | 决策/欠账 | 状态 | 影响 |
|---|---|---|---|---|
| D-LOG-01 | 2026-12-13 | 日志按五类收敛，旧 130 份 `ROUND_*` 报告**祖父级豁免**（grandfathered），新报告严格执行 | active | 门禁对旧报告只 WARN |
| D-LOG-02 | 2026-12-13 | 尝试日志单列 `PARAM_ATTEMPT_LOG.md`，不混进轮次报告 | active | — |
| D-RUNID-01 | 2026-12-13 | `runs/` 扁平 JSON → `runs/<run_id>/` + manifest/logs | **closed**（W12 已实现；`check_log_conventions` 校验 14 字段 + logs/） | 可复现性从"覆盖写"变为"按 run_id 归档" |
| D-MIX-01 | 2026-12-13 | 打分口径以"导出即混合模"为准（R92），旧-11 dB 结论作废 | active | 见 `PARAM_MODELING.md` §11 |

## 5. 与旧文档的关系

- `docs/REPORT_TEMPLATE.md` 仍是**报告骨架**的唯一来源，本文件只补充"字段与门禁"；
- `docs/flow/FLOW_MANUAL_INTERVENTION_LOG.md` 是**跨项目**模版，本项目用 `MANUAL_INTERVENTION_LOG.md` 落实例；
- `docs/dsp_sim/PARAM_ATTEMPT_LOG.md` 是**尝试**的实例，本文件规定它的列；
- `docs/arch/PYTHON_SCRIPT_MANAGEMENT.md` 管脚本，本文件管记录，二者在"一次性脚本"处交叉（§3.6）。

## 6. 阶段事件流 `events.jsonl` 的字段

构建/求解脚本用 `OperationLifecycle` 逐阶段写一行 JSON（`*.events.jsonl`），
W12 会把它复制进 `runs/<run_id>/logs/events.jsonl`。字段：

| 字段 | 必填 | 含义 |
|---|---|---|
| `label` | ✅ | 产生事件的工具（如 `build_diff_via_channel`） |
| `operation` | ✅ | 阶段名（`lifecycle_start`、`launch_hfss`、`geometry`、`booleans`、`save_project`…） |
| `status` | ✅ | `running` / `ok` / `failed` |
| `timestamp_epoch` | ✅ | Unix 时间戳（秒，浮点） |
| `elapsed_s` | ✅ | 相对本次运行开始的秒数 |
| `duration_s` | 仅 `ok`/`failed` | 该阶段耗时 |

规则：一行一个对象、UTF-8、不允许多行格式化；`status` 只允许上面三种；
`check_log_conventions.py` 会逐行校验（存在即校验，缺字段 FAIL）。

示例：

```json
{"label": "build_diff_via_channel", "operation": "launch_hfss", "status": "ok", "timestamp_epoch": 1797124797.394, "elapsed_s": 26.046, "duration_s": 25.671}
```
