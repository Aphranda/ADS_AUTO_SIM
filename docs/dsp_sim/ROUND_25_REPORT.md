# ROUND 25 汇报（按 `docs/REPORT_TEMPLATE.md`）

Status: Draft v1.0
Domain: DSP_SIM
Canonical: `docs/dsp_sim/ROUND_25_REPORT.md`
Related: `ROUND_24_REPORT.md`、`src/simads/hfss/solve_once.py`
Date: 2026-12-12

---

## 0. 上轮“下一步”复议

| 上轮推荐 | 前提变化 | 结论 | 处置 |
|---|---|---|---|
| R27：solve 拆子进程，父进程按 wall-clock kill | 无 | 采纳 | 已完成并验证 |

## 1. 目标与范围

- 目标：让“求解超时”真正可执行（线程超时被 GIL 饿死）。
- 不做：不改模型/端口。

## 2. 做了什么

| 项 | 实现 | 结果 |
|---|---|---|
| 子进程入口 | `src/simads/hfss/solve_once.py`（打开工程 → analyze → save → export，逐步写证据） | ✅ |
| 父进程管理 | `layout_ops.solve_isolated(...)`：`subprocess.run(timeout)`；超时用 `taskkill /F /T /PID <child>`（**不能** `/IM python.exe`，会把父进程一起杀） | ✅ |
| CLI | `run_baseline_auto --isolated-solve [--solve-timeout-s N]`：先建模型并退出会话，再跑子进程 | ✅ |

## 3. 验证（两种情形都测了）

| 情形 | 结果 |
|---|---|
| `--solve-timeout-s 5`（直接调 `solve_isolated`） | `status=solve_timeout`，**wall_s=5.0**，进程被杀（elapsed 5.2 s） |
| `--solve-timeout-s 600`（正常求解） | `status=exported`，**solve_s=60.8 s**，s4p 已生成（wall 78.8 s） |
| CLI 端到端（`--isolated-solve --solve-timeout-s 5`） | 25.2 s 完成，`status=solve_timeout`，`solve_timeout_s=5` |

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 超时可执行 | 5 s 内返回且记录正确 | ✅ |
| 正常路径 | solve > 30 s 且导出 | ✅ 60.8 s |
| 副作用 | 不误杀父进程 | ✅（用 PID 限定） |

## 5. 偏差与残余

| # | 残余 | 状态 | 复验判据 |
|---|---|---|---|
| R27 | 线程超时被 GIL 饿死 | **关闭** | 子进程方案两种情形均验证 |
| R26 | 求解挂起 | 缓解（有硬上限），但 20 mm 模型仍未见成功 | 20 mm 在 600 s 内 exported |
| R19/R21/R16/R15 | 同前 | OPEN | — |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 子进程入口 | `src/simads/hfss/solve_once.py` |
| 父进程管理 | `src/simads/hfss/layout_ops.py`（`solve_isolated`） |
| CLI | `tools/hfss/run_baseline_auto.py`（`--isolated-solve`） |
| 证据 | `runs/iso_solve.json`（timeout 5 s）、`runs/iso_solve_ok.json`（60.8 s + s4p）、`runs/iso2_*.json`（CLI 端到端） |

## 7. 下一步

1. R26：用 `--isolated-solve --solve-timeout-s 600` 跑 20 mm 差分模型，确认能完成。
2. 把 `--isolated-solve` 设为 W2 的默认（`config/workflows.json` 的 args 加上该开关）。
3. 冒烟入口也切到子进程（当前冒烟是进程内求解，超时会重演 GIL 问题）。

## 8. 收口清单

- ☑ 超时方案有正反两种证据
- ☑ 误杀父进程的坑已记录并修正（PID 限定）
- ☑ R27 关闭，R26 降级为“有上限但待验证”
- ☑ 下一步指向“设为默认 + 冒烟切换”
