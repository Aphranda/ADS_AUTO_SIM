# ROUND 40 汇报（按 `docs/REPORT_TEMPLATE.md`）

Status: Draft v1.0
Domain: ADS_AUTO_SIM（体系）
Canonical: `docs/dsp_sim/ROUND_40_REPORT.md`
Related: `ROUND_39_REPORT.md`、`docs/dsp_sim/EVIDENCE_INDEX.md`
Date: 2026-12-12

---

## 0. 上轮“下一步”复议

| 上轮推荐 | 前提变化 | 结论 | 处置 |
|---|---|---|---|
| 旧口径评分移到 `results/legacy/` | 无 | 采纳 | 已移 5 个 |
| 冒烟 + W2 端到端复跑 | 无 | 采纳 | 冒烟已复跑（PASS） |

## 1. 目标与范围

- 目标：让 `results/` 只放“当前有效证据”，历史数据可追溯但不干扰。
- 不做：不跑新模型。

## 2. 做了什么

| 项 | 动作 | 结果 |
|---|---|---|
| 归档 | 5 个 G7 之前的评分移入 `results/legacy/`（`diff_10mil`、`diff_67g_w8p5`、`diff_ds005`、`diff_e2e`、`launch_2mm`） | ✅ |
| 索引 | 增加 §4b“历史评分（不作为当前结论）” | ✅ |
| 重建 | 当前 **7 个** score（全部带 G7），54 runs，4 receipts | ✅ |
| 冒烟 | 全链路复跑 | ✅ **PASS**（solve 56.8 s，s2p 2312 B） |

## 3. 证据

```
OK    start aedt         2026.1
OK    stackup            id=TU933P_2L_TOP missing=[]
OK    geometry           gnd(L2) + line(TOP)
OK    ports              ['P0', 'P1']
OK    setup+sweep        SMOKE / SwSMOKE
OK    solve              56.8 s
OK    export touchstone  results/smoke.s2p (2312 B)
verdict: PASS
```

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 工具门 | 冒烟五步 PASS | ✅ |
| 证据整洁 | `results/` 下 score 均带 G7 | ✅ 7/7 |
| 体系自检 | W7 84 项 0 失败 | ✅ |

## 5. 偏差与残余

| # | 残余 | 状态 | 复验判据 |
|---|---|---|---|
| R31/R32 | 短线去嵌 | OPEN（降级） | 时域拟合误差 <1 Ω |
| R29/R30 | 弯折几何需 EDB | OPEN | se_s11 ≤ −10 dB |
| R15 | 板卡数据丢失 | OPEN | — |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 归档 | `projects/dsp_cpwg_baseline/results/legacy/`（5 个） |
| 索引 | `docs/dsp_sim/EVIDENCE_INDEX.md`（含 §4b） |
| 证据 | `runs/smoke.json`（PASS，56.8 s） |

## 7. 下一步

1. W2 端到端（通过调度器）复跑一次，确认 `--isolated-solve` 默认路径可用。
2. 若 W2 也通过，把“每轮收口 = W0 + 冒烟 + W7”写成一个 `make check` 式脚本（`tools/workflows/check_all.py`）。
3. R32/R30 按 ROI 择一继续。

## 8. 收口清单

- ☑ 当前证据与历史证据分离
- ☑ 冒烟端到端 PASS（40 轮改动后仍可用）
- ☑ 索引与目录一致
