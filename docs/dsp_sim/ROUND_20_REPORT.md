# ROUND 20 汇报（按 `docs/REPORT_TEMPLATE.md`）

Status: Draft v1.0
Domain: DSP_SIM
Canonical: `docs/dsp_sim/ROUND_20_REPORT.md`
Related: `ROUND_19_REPORT.md`、`config/workflows.json`、
Date: 2026-12-12

---

## 0. 上轮“下一步”复议

| 上轮推荐 | 前提变化 | 结论 | 处置 |
|---|---|---|---|
| R20：把端口-频段约束做成 W2 机读检查 | 无 | 采纳 | 已完成（含单元自测） |

## 1. 目标与范围

- 目标：让“pin port 只用于 ≤30 GHz”成为机器能拦住的规则。
- 不做：不做端口改造（R21 仍在）。

## 2. 做了什么

| 项 | 动作 | 结果 |
|---|---|---|
| 证据字段 | run JSON 增加 `port_type`、`fmax_ghz`、`points` | ✅ |
| 新操作符 | `run_workflow.evaluate` 增加 `policy_port_freq`（fmax > limit 且 port 不在白名单 → FAIL） | ✅ |
| 注册门禁 | W2 checks 增加该策略；W2 args 增加 `--delta-s`，默认 0.005 | ✅ |
| 单元自测 | 三种组合 | ✅ 见 §3 |
| 端到端 | 通过 W2 调度器跑 10 mm SE | ❌ gRPC `GetAllPortsList`（R22） |

## 3. 单元自测（策略本身是确定的）

| 用例 | fmax | port | 判定 | 说明 |
|---|---|---|---|---|
| low_pin | 20 GHz | pin | **pass** | 限内 |
| high_pin | 67 GHz | pin | **FAIL** | 正是要拦的组合 |
| high_edge | 67 GHz | edge | pass | 高频端口白名单 |

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 规则正确性 | 三用例符合预期 | ✅ |
| 端到端 | W2 通过调度器跑通 | ❌ R22 |

## 5. 偏差与残余

| # | 残余 | 状态 | 复验判据 |
|---|---|---|---|
| R22 | 通过调度器跑 W2 时 `analyze` 仅 4 s 并抛 gRPC `GetAllPortsList`；直接跑同一脚本通常正常 | **新** | W2 端到端 PASS（含 s4p） |
| R19 | 端口不守恒 | OPEN | 换端口后功率和 ≥0.95 |
| R21 | edge port + 参考地创建失败 | OPEN | 4 端口全部建成 |
| R16/R18/R15 | 同前 | OPEN | — |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 代码 | `tools/workflows/run_workflow.py`（policy_port_freq）、`tools/hfss/run_baseline_auto.py`（fmax/port_type 记录、sweeps 容错） |
| 配置 | `config/workflows.json`（W2 checks + `--delta-s`） |
| 失败证据 | `runs/w2_policy_probe.json`（status=failed，solve 4.0 s） |

## 7. 下一步

1. R22：定位“调度器启动 vs 直接启动”的差异——怀疑是子进程环境（PYTHONPATH 覆盖）导致 pyaedt 以不同模式启动 gRPC。
2. 修通后再验证策略端到端，并把 `policy_port_freq` 也用到 W6（凭证阶段）。
3. R21/R19 按既定顺序：先端口，后损耗结论。

## 8. 收口清单

- ☑ 策略有单元自测（三用例）
- ☑ 端到端失败如实记录（R22）
- ☑ 未把失败包装成成功
- ☑ 提交范围清晰
