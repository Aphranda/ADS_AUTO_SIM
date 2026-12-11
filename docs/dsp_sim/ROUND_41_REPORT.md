# ROUND 41 汇报（按 `docs/REPORT_TEMPLATE.md`）

Status: Draft v1.0
Domain: ADS_AUTO_SIM（体系）
Canonical: `docs/dsp_sim/ROUND_41_REPORT.md`
Related: `ROUND_40_REPORT.md`、`tools/workflows/check_all.py`
Date: 2026-12-12

---

## 0. 上轮“下一步”复议

| 上轮推荐 | 前提变化 | 结论 | 处置 |
|---|---|---|---|
| W2 端到端复跑（隔离路径） | 无 | 采纳 | 已跑通 |
| 把每轮收口固化成一条命令 | 无 | 采纳 | `check_all.py` 已落地并跑通 |

## 1. 目标与范围

- 目标：确认“调度器 + 隔离求解”的 W2 默认路径可用；把收口动作变成一条命令。
- 不做：不跑新物理模型。

## 2. 做了什么

| 项 | 动作 | 结果 |
|---|---|---|
| W2 端到端 | 通过调度器跑 SE 10 mm/5 GHz | solve **58.9 s**，s4p 1,262 B |
| 门禁修正 | W2 的 status 白名单漏了 `exported`（隔离路径的终态） | 已加 |
| 评估器加固 | `port_type`/`fmax_ghz` 缺失时抛 KeyError → 改为干净 FAIL | ✅ |
| 一键收口 | `tools/workflows/check_all.py`：W0 → W1 → W7，遇错即停 | ✅ |

## 3. 一键收口结果

```
OK    w0_contracts        契约门                PASS  (0.1 s)
OK    w1_smoke            冒烟门（启 AEDT）       PASS  (71.8 s)
OK    w7_system_audit     体系自检               PASS  (1.1 s)
verdict: PASS  -> runs/check_all.json
```

W2 的 6 项机读检查也全部通过（status/端口数/solve_s/s4p 大小/delta_s/端口-频段策略）。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| W2 端到端 | 出 s4p 且 6 项检查通过 | ✅ |
| 收口命令 | 三关串联、失败即停 | ✅ |
| 体系自检 | W7 85 项 0 失败 | ✅ |

## 5. 偏差与残余

| # | 残余 | 状态 | 复验判据 |
|---|---|---|---|
| R31/R32 | 短线去嵌 | OPEN（降级） | 时域拟合误差 <1 Ω |
| R29/R30 | 弯折几何需 EDB | OPEN | se_s11 ≤ −10 dB |
| R15 | 板卡数据丢失 | OPEN | — |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 工具 | `tools/workflows/check_all.py` |
| 配置 | `config/workflows.json`（status 白名单加 `exported`） |
| 代码 | `tools/workflows/run_workflow.py`（评估器加固） |
| 证据 | `runs/w2_e2e_*.json`、`runs/check_all.json` |

## 7. 下一步

1. 把 `check_all.py` 写进 `docs/WORKFLOWS.md` §0 作为“每轮收口命令”。
2. 在 CI/本地提交前钩子里调用 `check_all.py --no-smoke`（快速版，2 秒）。
3. R32/R30 按 ROI 择一继续（时域去嵌 / EDB 弯折）。

## 8. 收口清单

- ☑ W2 默认隔离路径端到端可用
- ☑ 每轮收口是一条命令（有证据）
- ☑ 门禁缺陷在端到端时暴露并修复
