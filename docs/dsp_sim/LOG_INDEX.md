# 日志索引（LOG INDEX）

Status: Active
Domain: DSP_SIM / LOG
Canonical: `docs/dsp_sim/LOG_INDEX.md`
Related: `docs/dsp_sim/LOG_CONVENTIONS.md`、`docs/dsp_sim/EVIDENCE_INDEX.md`、`docs/dsp_sim/PARAM_ATTEMPT_LOG.md`、`docs/dsp_sim/MANUAL_INTERVENTION_LOG.md`
Last updated: 2026-12-13
Owner: DSP_SIM

> 一句话：**要查什么，来这张表**。规范见 `LOG_CONVENTIONS.md`；结论在 `PARAM_MODELING.md`；
> 机器可核的证据在 `EVIDENCE_INDEX.md`。

## 1. 五类日志在哪

| 类别 | 文件 | 状态 | 说明 |
|---|---|---|---|
| 规范 | `docs/dsp_sim/LOG_CONVENTIONS.md` | ✅ 新建 | 五类日志的字段、落盘、门禁规则 |
| 索引 | `docs/dsp_sim/LOG_INDEX.md` | ✅ 本文件 | 全量清单与符合度 |
| 尝试 | `docs/dsp_sim/PARAM_ATTEMPT_LOG.md` | ✅ 22 条 | 每次尝试/失败/更正，含"别再做"清单 |
| 人工介入 | `docs/dsp_sim/MANUAL_INTERVENTION_LOG.md` | ✅ 5 条 | kill 进程、删锁、删脚本、误删恢复、终止长跑 |
| 轮次报告 | `docs/dsp_sim/ROUND_*.md` | ⚠️ 130 份祖先级豁免 | 见 §3；新报告从 ROUND_43 起严格执行 |
| 运行记录（新） | `projects/Diff_Via_Sim/runs/<run_id>/manifest.json` + `logs/` | ✅ 已按 §10.4 落地（首个：`hfss_paramchannel_logdemo_diffdiff_20261213_091930`） | 14 个字段 + 3 份阶段日志 + 产物 sha256 |
| 运行记录（汇总/旧） | `projects/dsp_cpwg_baseline/runs/*.json` | ⚠️ 146 份旧记录缺字段 | 见 §3；新记录必须带 schema_version/kind/verdict |
| 证据（评分/回执） | `docs/dsp_sim/EVIDENCE_INDEX.md` | ✅ 自动生成 | 由 `tools/workflows/build_evidence_index.py` 产出 |
| 证据（旧运行记录边车） | `projects/dsp_cpwg_baseline/runs/legacy_index.json` | ✅ 新增 | 162 份历史记录不改原文，统一给 schema/kind/status/generated_at/sha256 |
| 决策台账 | `docs/dsp_sim/LOG_CONVENTIONS.md` §4（D-*） | ✅ | D-LOG-01/02、D-RUNID-01（closed）、D-MIX-01 |
| 结论 | `docs/dsp_sim/PARAM_MODELING.md` | ✅ | §0–§16，含两次口径更正（§11、§14） |
| 交接 | `docs/dsp_sim/HANDOVER.md` | ✅ | R88–R94 残留与下一步 |

## 2. 每轮交付的最小日志集

```text
docs/dsp_sim/ROUND_<NN>_REPORT.md          报告（REPORT_TEMPLATE 7 节）
projects/.../runs/<run_id>/manifest.json   运行记录（或本轮 runs/*.json）
projects/.../results/<run_id>/*.sNp         结果
docs/dsp_sim/PARAM_ATTEMPT_LOG.md +1 行    本轮尝试（含失败）
docs/dsp_sim/MANUAL_INTERVENTION_LOG.md    仅当有人工介入时 +1 行
docs/dsp_sim/EVIDENCE_INDEX.md             重生成
```

## 3. 符合度（`tools/workflows/check_log_conventions.py` 实跑）

| 检查项 | 结果 |
|---|---|
| 规范/索引/尝试/介入四份文档存在且头部 5 键齐全 | ✅ |
| 新运行记录（2026-12-13 之后）字段完整 | ✅ |
| 旧运行记录（142 份，本次规范前产生） | ⚠️ 祖父级豁免（缺 schema_version/kind） |
| 轮次报告 ROUND_01–42（130 份） | ⚠️ 祖父级豁免（头部键/分节不全） |
| 尝试日志列齐全 + "别再做"清单 | ✅ |
| 介入日志字段齐全 | ✅ |
| 证据索引指向的文件都存在 | ✅（0 条断链；索引由脚本重新生成过） |

**为什么不改旧报告**：130 份历史报告是过程档案，重写会破坏"当时写了什么"的事实；
按 D-LOG-01 处理为祖父级豁免，门禁只 WARN。新报告（≥ROUND_43）严格执行模板。

## 4. 迁移欠账

| ID | 欠账 | 影响 | 计划 |
|---|---|---|---|
| D-RUNID-01 | ~~`runs/*.json` 扁平命名~~ | 已解决 | W12 已写 `runs/<run_id>/manifest.json + logs/`，检查器校验 14 字段 |
| D-LEGACY-01 | 130 份旧报告未按模板分节 | 检索困难 | 不重写；由本索引 + EVIDENCE_INDEX 提供导航 |
| D-EVID-01 | 旧证据索引有 3 条断链（已修 2 条，1 条指向已删变体） | 引用可能失效 | 重新生成索引时自动剔除失效项 |
