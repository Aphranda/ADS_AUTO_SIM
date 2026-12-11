# ROUND 24 汇报（按 `docs/REPORT_TEMPLATE.md`）

Status: Draft v1.0
Domain: DSP_SIM
Canonical: `docs/dsp_sim/ROUND_24_REPORT.md`
Related: `ROUND_23_REPORT.md`、`src/simads/hfss/layout_ops.py`
Date: 2026-12-12

---

## 0. 上轮“下一步”复议

| 上轮推荐 | 前提变化 | 结论 | 处置 |
|---|---|---|---|
| R27：超时改成显式参数并记录生效值 | 无 | 采纳 | 已完成（但暴露更深原因） |
| 环境清理脚本化 | 无 | 采纳 | `clean_environment()` + `--preclean` |

## 1. 目标与范围

- 目标：让超时可预期，并把“杀 AEDT + 清锁”变成一次调用。
- 不做：不改模型/端口。

## 2. 做了什么

| 项 | 实现 | 结果 |
|---|---|---|
| 显式超时 | `--solve-timeout-s`，并把“实际生效值”写进 `solve_timeout_s` | ✅ |
| 环境清理 | `layout_ops.clean_environment()`（杀 AEDT、删 `.simads` 锁）+ `--preclean` | ✅ |
| 修复 | 一次补丁把 `@contextmanager` 错放到 `clean_environment` 上，已改回 | ✅ 语法/装饰器验证 |

## 3. 关键发现：线程超时在 pyaedt 上失效（R27 的真因）

实测（`--solve-timeout-s 5`）：

| 期望 | 实际 |
|---|---|
| 5 s 后 `join` 返回、杀 AEDT、~10 s 退出 | **69.7 s 才退出**；pyaedt 日志显示 `solved correctly in 54.0s` |
| run 证据 `status=solve_timeout` | 写的是 `solve_timeout`，但求解**实际完成了**（记录与事实矛盾） |

**原因**：`app.analyze()` 在 C 扩展里长时间运行并**持有 GIL**，主线程连 `thread.join(timeout)` 都得不到调度，所以“线程 + join 超时”无法打断它。这也解释了上一轮“同样设置一次触发、一次不触发”的不一致。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 超时可预期 | 同设置每次都在 limit 附近返回 | ❌ |
| 证据自洽 | `status=solve_timeout` 时不应已求解 | ❌（本轮发现记录矛盾） |
| 环境清理 | `--preclean` 可用 | ✅ |

## 5. 偏差与残余

| # | 残余 | 状态 | 复验判据 |
|---|---|---|---|
| **R27** | 线程超时被 GIL 饿死，不可预期；且超时记录可能与实际矛盾 | **根因已定位** | 改为**子进程隔离**：solve 在独立 python 子进程里跑，父进程按 wall-clock kill |
| R26 | 求解挂起 | PARTIAL | 子进程超时生效后关闭 |
| R19/R21/R16/R15 | 同前 | OPEN | — |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 代码 | `tools/hfss/run_baseline_auto.py`（`--solve-timeout-s`、`--preclean`）、`src/simads/hfss/layout_ops.py`（`clean_environment`、超时线程） |
| 证据 | `runs/r27c_*.json`（`status=solve_timeout` 但 `solve_s=53.7`，证明记录矛盾） |

## 7. 下一步

1. **R27 结构性修复**：把 solve 拆成子进程（`python -m simads.hfss.solve_once --project ... --setup ...`），父进程 `subprocess.wait(timeout)` + `kill`；这样 GIL 不再是障碍。
2. 超时记录改为“以子进程退出码为准”，不再由线程状态推断。
3. 修好后用 20 mm 模型验证 R26。

## 8. 收口清单

- ☑ 显式超时参数与环境清理已落地
- ☑ 超时失效的根因（GIL）有实测证据，不是猜测
- ☑ 记录矛盾如实暴露（R27）
- ☑ 下一步给出子进程隔离方案
