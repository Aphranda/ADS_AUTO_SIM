# ROUND 23 汇报（按 `docs/REPORT_TEMPLATE.md`）

Status: Draft v1.0
Domain: DSP_SIM
Canonical: `docs/dsp_sim/ROUND_23_REPORT.md`
Related: `ROUND_22_REPORT.md`、`src/simads/hfss/layout_ops.py`
Date: 2026-12-12

---

## 0. 上轮“下一步”复议

| 上轮推荐 | 前提变化 | 结论 | 处置 |
|---|---|---|---|
| R26：给 solve 加总时长上限 | 无 | 采纳 | 已实现（线程 + 超时杀 AEDT + 短接） |

## 1. 目标与范围

- 目标：任何一次求解都不能无限挂起；超时要有证据。
- 不做：不追物理结论（当前端口/求解仍不稳）。

## 2. 做了什么

| 项 | 实现 | 结果 |
|---|---|---|
| 超时机制 | `layout_ops.solve` 把 `analyze` 放进工作线程，`join(limit)`；超时杀 `ansysedt.exe`，返回 `timeout=True` 并记录 `limit_s` | ✅ |
| 短接 | `run_baseline_auto` 在超时后**跳过导出**、写 `status=solve_timeout`、`os._exit(0)`（避免在死会话上 release 挂死） | ✅ |
| 证据 | `runs/tt_011650.json`：`timeout after 5s`、`timeout=True`、`limit_s=5` | ✅ |

## 3. 结论与证据

| 结论 | 证据 |
|---|---|
| 超时路径能触发、能记录、能杀掉 AEDT | `runs/tt_011650.json`（attempts[0].error = "timeout after 5s"） |
| 短接后不再卡在导出 | 代码 `os._exit(0)`（本轮） |
| **同一设置下次运行却完整求解了 56 s**（未触发超时） | pyaedt 日志 `solved correctly in 56.0s`，`elapsed=68.1 s` |

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 超时有效性 | 到点即返回 + 杀进程 | ✅（tt_011650） |
| 超时一致性 | 同一 `SIMADS_SOLVE_TIMEOUT_S=5` 每次都应触发 | ❌ 不稳定（R27） |
| 正常路径 | 不设超时时可求解 | ✅ 56.0 s |

## 5. 偏差与残余

| # | 残余 | 状态 | 复验判据 |
|---|---|---|---|
| **R27** | `SIMADS_SOLVE_TIMEOUT_S` 的行为不稳定：一次 5 s 触发、另一次同设置却跑了 56 s | **新** | 连续 3 次同设置均按预期触发 |
| R26 | 求解挂起 | PARTIAL（有超时兜底，但触发不稳定） | 20 mm 模型 ≤10 min 返回 |
| R19/R21/R16/R15 | 同前 | OPEN | — |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 代码 | `src/simads/hfss/layout_ops.py`（线程超时 + `limit_s`）、`tools/hfss/run_baseline_auto.py`（短接 + `os._exit`） |
| 证据 | `runs/tt_011650.json`（超时触发）、`runs/tt3_*.json`（同设置却正常求解） |

## 7. 下一步

1. R27：把超时参数改成**显式 CLI 参数**（`--solve-timeout-s`）而不是只靠环境变量，并在 run 证据里记录“实际生效值”，消除隐式差异。
2. 用 20 mm 模型在 `--solve-timeout-s 600` 下跑一次，确认 R26 是否仍挂。
3. 环境层面：每次运行前统一 `taskkill ansysedt` + 删锁 + 检查残留 python（本轮已手工执行多次，应脚本化）。

## 8. 收口清单

- ☑ 超时机制有触发证据
- ☑ 短接避免二次挂死
- ☑ 不一致行为如实记录为 R27
- ☑ 下一步给出“显式参数 + 环境脚本化”
