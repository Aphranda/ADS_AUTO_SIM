# ROUND 06 汇报（按 `docs/REPORT_TEMPLATE.md`）

Status: Draft v1.0
Domain: DSP_SIM
Canonical: `docs/dsp_sim/ROUND_06_REPORT.md`
Related: `ROUND_05_REPORT.md`、`docs/WORKFLOWS.md`、`docs/skills/roi-next-step.md`
Date: 2026-12-12

---

## 0. 上轮“下一步”复议

| 上轮推荐 | 前提是否变化 | 结论 | 处置 | 影响 |
|---|---|---|---|---|
| 换对称差分端口降低 SDD11 | 否，但 W4 候选扫描能独立回答“供应商 8.5 mil 是否 100 Ω” | 修改（先做扫描） | 新增 W4 工作流并跑 8.5/9.0/10 mil | 供应商表得到验证 |

## 1. 目标与范围

- 目标：把“候选扫描”从文档变成可跑工作流，并用它验证供应商阻抗表。
- 不做：不改端口形状、不上 67 GHz。

## 2. 做了什么

| 工作流 | 动作 | 产物 | 结果 |
|---|---|---|---|
| W4（新增） | `tools/workflows/run_candidates.py`：对每个候选跑 W2+W3，汇总对比 | `projects/dsp_cpwg_baseline/candidates/comparison.json` | ✅ 3 个候选全部完成 |
| W2 | 8.5 / 9.0 / 10 mil 各建一次 50 mm 差分模型（pin port，10 GHz/5 点） | `candidates/w*/sparams.s4p`、`run.json` | ✅ solve 233 / 155 / 149 s |
| W3 | 逐候选 skrf 评分 | `candidates/w*/score.json` | ✅ 三闸门 PASS |

## 3. 结论（本轮核心）

| w (mil) | Zdiff (Ω) | Zdiff min | SDD11 (dB) | SDD21 (dB) | 判定 |
|---|---|---|---|---|---|
| **8.5** | **100.9** | 99.7 | −27.7 | −1.29 | PASS |
| 9.0 | 100.6 | 97.6 | −24.1 | −1.31 | PASS |
| 10.0 | 98.1 | 91.9 | −19.6 | −1.37 | PASS |

**结论一：供应商表得到全波确认。** 表给 “8.5 mil / 10.5 gap → 100 Ω”，全波给 **100.9 Ω**（差 0.9%）。
**结论二：板上 10 mil 的实际差分阻抗约 98 Ω**（比 100 Ω 低 2%），不是此前二维解推断的“偏高 10%”。
**结论三：线宽灵敏度约 1.9 Ω/mil**（1.5 mil 对应 2.8 Ω），因此“重排到 12 mil”完全不需要，此前建议正式作废。
**结论四：SDD11 随线宽变窄而改善**（−19.6 → −27.7 dB），说明反射主要来自端口/launch，而不是线本身。

## 4. 质量门

| 门 | 判据 | 结论 | 证据 |
|---|---|---|---|
| 工具门 | 冒烟 PASS | ✅ | `runs/smoke.json` |
| 输入门 | W0 契约 PASS | ✅ | `runs/contracts.json` |
| 数值门 | 每个候选 solve ≥ 30 s | ✅ 233/155/149 s | `candidates/*/run.json` |
| 指标门 | Zdiff/SDD11/SDD21/SCD21 | ✅ 三个候选全部 PASS | `candidates/*/score.json` |
| 证据门 | 每候选 s4p + run + score | ✅ | `candidates/comparison.json` |

## 5. 偏差与残余

| # | 残余 | 状态 | 复验判据 |
|---|---|---|---|
| R11 | 端口为竖直 pin port，SDD11 最差 −19.6 dB（10 mil） | OPEN | 换对称差分端口后 SDD11 ≤ −25 dB |
| R12 | 只跑到 10 GHz（候选扫描口径）；20 GHz 只有 10 mil 一档 | OPEN | 67 GHz 第二遍 |
| R7 | 二维解偏高 9% | WORKAROUND | 已用全波替代二维做结论 |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 工作流 | `tools/workflows/run_candidates.py` |
| 候选证据 | `projects/dsp_cpwg_baseline/candidates/{w8.5,w9,w10}_s10.5/` |
| 对比表 | `projects/dsp_cpwg_baseline/candidates/comparison.json` |
| 报告 | 本文件 |

## 7. 下一步

1. 在 `config/workflows.json` 注册 `w4_candidates`（含机读 checks：候选数 ≥1、每个 verdict ∈ {PASS, FAIL}）。
2. 端口改造：pin port → 对称差分 edge port 或 2 模波端口，目标 SDD11 ≤ −25 dB。
3. 用改造后的端口复核 8.5 mil 的 100 Ω，再上 67 GHz。

## 8. 收口清单

- ☑ 三候选均有 s4p/run/score 证据
- ☑ 供应商表结论有全波支撑
- ☑ 残余 R11/R12 有复验判据
- ☑ 提交范围清晰
