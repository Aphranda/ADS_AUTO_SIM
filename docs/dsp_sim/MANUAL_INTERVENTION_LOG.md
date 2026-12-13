# 人工介入记录（MANUAL INTERVENTION LOG）

Status: Active
Domain: DSP_SIM / LOG
Canonical: `docs/dsp_sim/MANUAL_INTERVENTION_LOG.md`
Related: `docs/dsp_sim/LOG_CONVENTIONS.md`、`docs/flow/FLOW_MANUAL_INTERVENTION_LOG.md`、`projects/Diff_Via_Sim/rebuild/*/run.aedt.log`
Last updated: 2026-12-13
Owner: DSP_SIM

> 依据 `ADS版图自动仿真项目框架设计.md` §8.11：任何**人工**改动工程、进程或文件的操作都必须留痕，
> 否则它就成了"隐性输入"。等级：`L0_readonly_review` / `L1_manual_export` / `L2_manual_patch` /
> `L3_destructive_cleanup`（定义见 `docs/flow/FLOW_MANUAL_INTERVENTION_LOG.md` §2）。

## 记录表

| intervention_id | time | operator | level | action | reason | scope | reproducibility_impact | script_update_needed |
|---|---|---|---|---|---|---|---|---|
| MI-20261212-AEDT-LOCK | 2026-12-12 23:36 | lead | L3_destructive_cleanup | 删除 `rebuild/base/diff_via_channel.aedt.lock` | 前一次求解会话异常退出留下 stale lock，导致 `Project is locked` 无法导出 | 仅该工程锁文件，无工程内容改动 | 无（锁文件不参与求解） | 已加 `run_param_channel.py --preclean` |
| MI-20261213-AEDT-KILL | 2026-12-13 00:05 | lead | L3_destructive_cleanup | `Stop-Process` 杀掉 4 个残留 `ansysedt`（PID 16680/9476/12356/12216） | 失败构建遗留会话，每个占许可并抢核；保留正在求解的 4700 | 只杀未在用的会话；当时在跑的 base60 未受影响（hf3d CPU 随即恢复） | 无（未触及工程文件）；但当时 base60 求解状态需重新确认 | 已加 `--preclean`：起跑前统一 taskkill |
| MI-20261213-60MM-ABORT | 2026-12-13 00:26 | lead | L3_destructive_cleanup | 终止 60 mm / 0–38 GHz / 401 点求解作业 | MPI 分频 6×hf3d×4 GB ≈ 24 GB，超出本机 32 GB 合理余量，预计数十分钟 | 仅终止本次运行，未删工程 | **有**：该 60 mm 基线结论作废，改用 50 mm / 41 点基线（`rebuild/baseline50/`） | 已在 W12 文档记录资源上限 |
| MI-20261213-SCRATCH-DEL | 2026-12-13 09:30 | lead | L3_destructive_cleanup | 删除 `.simads/*.py` 共 34 个一次性脚本 | 违反 `PYTHON_SCRIPT_MANAGEMENT.md`（一次性脚本不入库）；内容不可复核 | 仅未跟踪的临时脚本；其用途已记入 `PARAM_ATTEMPT_LOG.md` §3 | **有**：复现步骤从"脚本"改为"日志中的用途 + 已提交的 spec/命令" | 已登记 12 个正式工具进 `PYTHON_SCRIPT_MANAGEMENT.md` §3.2 |
| MI-20261213-STALE-JSON | 2026-12-13 09:35 | lead | L2_manual_patch | 恢复被误清的 `tools/hfss/script_classes.json`（`git checkout --`） | 一次批量改写脚本把 52 条登记全删了（路径分隔符不匹配） | 仅该 JSON；随后按 56 个实际脚本重建 | 无（git 可恢复，已复核 56/56） | 已加审计检查 "script class registry" 防再犯 |

## 说明

- 本文件是**项目级索引**；run 级明细按体系文件 §8.11 §3 放在
  `projects/<id>/runs/<run_id>/manual_intervention.md|json`（当前项目尚未建 run 目录，见 D-RUNID-01）。
- 每次介入必须写 `reproducibility_impact`：无影响写"无"，有影响必须写清楚哪条结论作废、由哪条替代。

| MI-20261213-EVENTS-BACKFILL | 2026-12-13 09:35 | lead | L1_manual_export | 把 ebuild/logdemo/diff_via_channel.events.jsonl 复制进 uns/<run_id>/logs/events.jsonl | 该 run 在"W12 复制事件流"补丁之前产生，run 目录缺阶段事件 | 仅该 run 目录，未改工程 | 无（内容来自同一次构建，未编辑） | 已在 W12 里加自动复制，后续 run 不需手工 |

| MI-20261213-AEDT-CRASH | 2026-12-13 15:00 | lead | L3_destructive_cleanup | AEDT 崩溃后 taskkill ansysedt、删除残留 `.simads/aedt_automation.lock` | 双导体波端口（`create_wave_port_from_two_conductors`）触发 pyaedt `create_via` 叠层查询异常，AEDT 2026 R1 崩溃 | 仅杀崩溃进程与清锁，未改工程 | **有**：本轮 6 层通道求解验证未完成，结论作废需重跑 | 已记录候选绕行（EDB via API / 拆两步验证） |
