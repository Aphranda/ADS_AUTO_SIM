# ROUND 03 汇报（按 `docs/REPORT_TEMPLATE.md`）

Status: Draft v1.0
Domain: DSP_SIM
Canonical: `docs/dsp_sim/ROUND_03_REPORT.md`
Related: `docs/dsp_sim/ROUND_02_REPORT.md`、`docs/WORKFLOWS.md`、`docs/skills/roi-next-step.md`
Date: 2026-12-11

---

## 0. 上轮“下一步”复议

| 上轮推荐 | 前提是否变化（本轮新证据） | 结论 | 本轮处置 | 影响 |
|---|---|---|---|---|
| 原生 AEDT 脚本路径（ROI 6.5） | 是：`-runscriptandexit` 下脚本在 `import ScriptEnv` 处即失败，无结果文件；同时发现**单端 2 端口路径本来就是通的** | 修改 | 放弃原生路径的当轮验证，改用已验证的 2 端口单端路径拿真实全波数 | 本轮拿到第一个 HFSS 全波结论 |

## 1. 本轮目标与范围

- 目标：用可复跑的路径拿到一个全波阻抗数，校准“供应商表 vs 二维解”的分歧。
- 不做：不做差分耦合模型（R1 仍在）、不改线宽。
- 进入条件：冒烟 PASS（`runs/smoke.json`）。

## 2. 做了什么

| 工作流 | 动作 | 产物 | 结果 |
|---|---|---|---|
| W1b（新） | 原生 AEDT 脚本 `tools/hfss/native/hfss_se_line.py` 首版 | — | ❌ `import ScriptEnv` 处失败，无结果文件（R7） |
| W1 | `run_baseline_auto.py` 增加 `--mode se`（单线 2 端口） | `tools/hfss/run_baseline_auto.py` | ✅ |
| W2 | 50 mm / 10 mil / 0.05–20 GHz 求解并导出 | `results/se_10mil.s2p`、`runs/auto_se.json` | ✅ solve **344.8 s** |
| W3 | skrf 由 S11 求 TDR 阻抗 | 本轮结论 | ✅ |

## 3. 证据与结论

| 结论 | 数值 | 证据 |
|---|---|---|
| 10 mil 单端 CPWG（h 0.127，Dk 3.07）全波 Z0 | **50.4 Ω**（49.4–52.2），S11 最差 −10.3 dB | `results/se_10mil.s2p`（41 点，0.05–20 GHz） |
| 同几何二维准静态解 | 55.3 Ω | `projects/dsp_cpwg_baseline/evidence/verify_baseline_2d.json` |
| 供应商表（L1 单端 10 mil） | 50 Ω | `TU-933+材料-叠层和阻抗表1208.xlsx` |

**结论**：全波结果与**供应商表一致（≈50 Ω）**，二维解偏高约 **9%**。即此前的“供应商表按 Dk≈4.5 算”的推断不成立；偏差来自二维模型在薄介质上的系统误差（R7），不是材料参数。

## 4. 质量门

| 门 | 判据 | 结论 | 证据 |
|---|---|---|---|
| 工具门 | 冒烟 PASS | ✅ | `runs/smoke.json` |
| 输入门 | 叠层/几何与 config 一致 | ✅ | `config/stackups/TU933P_2L_TOP.json` |
| 数值门 | solve ≥ 30 s | ✅ 344.8 s | `runs/auto_se.json` |
| 指标门 | Z0 = 50 ± 10% | ✅ 50.4 Ω | `se_10mil.s2p` |
| 证据门 | run + sNp | ✅（缺独立复核） | `runs/auto_se.json` |

## 5. 偏差与残余

**偏差**

| # | 原计划 | 实际 | 理由 | 影响 |
|---|---|---|---|---|
| D1 | 本轮走原生脚本 | 原生脚本失败，改走已验证路径 | 原生 `ScriptEnv` 在 `-runscriptandexit` 下不可用 | 原生路径降级为待验证 |

**残余**

| # | 残余 | 状态 | 复验判据 | 闭环 |
|---|---|---|---|---|
| R1 | 4 端口差分模型求解退化 | OPEN | 4 端口 s4p 且 solve ≥ 30 s | M3 |
| R6 | pyaedt gRPC 在多对象/多次调用下不稳 | OPEN | 冒烟 + 4 端口均稳定 | M2 |
| **R7** | 二维准静态在薄介质上偏高约 9%（55.3 vs 50.4） | **新** | 二维 vs 全波 ≤3% | M4 |
| R8 | 供应商 100 Ω 差分（8.5/10.5）尚未用全波验证 | **新** | 差分耦合模型给出 Zdiff | M3 |
| R3/R4/R5 | 同前 | OPEN | — | M4/M5 |

## 6. 提交与凭证

| 类型 | 文件 | 凭证 |
|---|---|---|
| 工具 | `tools/hfss/run_baseline_auto.py`（`--mode se`） | 本轮 |
| 原生脚本 | `tools/hfss/native/hfss_se_line.py`（首版，待验证） | 本轮 |
| 结果 | `results/se_10mil.s2p` | 41 点 |
| 证据 | `runs/auto_se.json`、`runs/native_se.json`（无文件） | 本轮 |

## 7. 下一步（ROI）

| 候选 | U | C | R | B | ROI |
|---|---|---|---|---|---|
| **用同一 SE 路径扫线宽，反解 50 Ω 的正确 w**（校准二维误差） | 4 | 4 | 5 | 5 | **4.9** |
| 差分耦合模型（4 端口）——复用 SE 的成功写法 | 5 | 2 | 3 | 5 | 5.3 |
| 修二维求解器（薄介质网格/端口） | 3 | 2 | 3 | 5 | 4.0 |
| 原生脚本调试 | 2 | 2 | 2 | 5 | 3.5 |

执行顺序：先做差分耦合模型（复用 SE 的成功写法：单端 → 双线 + 4 端口 + 相同 setup），再决定是否重排线宽。

## 8. 收口清单

- ☑ 结论有 s2p + run 证据
- ☑ ❌/⚠️ 有归属与复验判据（R1/R6/R7/R8）
- ☑ 契约照录
- ☑ 工具版本一致，冒烟已跑
- ☑ 下一步已打分
