# 仿真基线（TX1 2L 差分对，0.05–40 GHz）

Status: Active v1.0
Last updated: 2026-12-12
Domain: DSP_SIM
Canonical: `docs/dsp_sim/BASELINE.md`
Related: `docs/dsp_sim/ROUND_26_SOLVE_REPORT.md`、`receipts/TX1_diffport_40g_baseline.receipt.json`

> 基线 = **一组固定设置跑出来的标称结果**。以后所有"极限/工艺角"仿真都以它为分母：
> 角点结果只报"相对基线的变化"，不另立标准。改任何设置（叠层、几何、端口、频带、δs）就不再是基线。

## 1. 基线设置（不可变）

| 项 | 值 |
|---|---|
| 模型 | 2L 差分对，长 50 mm，w 8.2 mil / s 8.8 mil / g 10 mil |
| 叠层 | `config/stackups/TU933P_2L_TOP.json`（TOP 18 µm / PP 127 µm Dk 3.07 Df 0.003 / L2_GND 35 µm） |
| 端口 | 2 个**差分波端口**（`create_differential_wave_port`），近端 DIFF1、远端 DIFF2 |
| 频带 | 0.05–40 GHz，41 点（interpolating） |
| 自适应 | 带顶 **40 GHz**，MaxDeltaS **0.005**，MaxPasses 12 |
| 求解 | 4 核，见 `runs/diffport_40g_r2.log`（20 m 21 s） |
| 工程 | `projects/dsp_cpwg_baseline/baseline/BL_1797086470.aedb` |

## 2. 基线结果（凭证已签）

| 指标 | 值 | 门 |
|---|---|---|
| **Zdiff（均值 / 最小）** | **99.57 / 98.49 Ω** | G3 PASS（100 Ω ±10%） |
| SDD11 最差 | -24.79 dB | G4 PASS（≤ -12） |
| SDD21 最差 | -1.94 dB @40 GHz | G4 PASS（≥ -3） |
| SCD21 最差 | -35.62 dB | G5 PASS（≤ -22） |
| power sum | 0.962 | G6 PASS（≤ 1.02） |
| loss_ratio（实测/解析） | 0.598 | **G7 FAIL**（0.8–1.4）→ R87 |

凭证：`results/TX1_diffport_40g.s4p`（29 235 B）、`results/TX1_diffport_40g_score.json`、
`receipts/TX1_diffport_40g_baseline.receipt.json`（13 项检查全过）、`results/fig_TX1_diffport_40g.svg`。

## 3. 角点计划（每个都是"基线 ± 一个偏差"）

| # | 角点 | 偏差 | 目的 |
|---|---|---|---|
| C1 | 线宽 −10% | w 8.2 → 7.38 mil | 板厂蚀刻下限，Zdiff 上偏多少 |
| C2 | 线宽 +10% | w 8.2 → 9.02 mil | 蚀刻上限，Zdiff 下偏多少 |
| C3 | 间距 ±10% | s 8.8 → 7.92 / 9.68 mil | 耦合变化对 Zdiff 与 SCD21 的影响 |
| C4 | Dk −5% / +5% | 3.07 → 2.92 / 3.22 | 板材批次波动 |
| C5 | Df ×2 | 0.003 → 0.006 | 低成本板材，看 SDD21 与 G7 |
| C6 | 67 GHz | 频带 0.05–67、自适应 67 | 112G 合规带顶（需 ≤5 mm 局部模型，见 R84） |

判据（统一）：角点 Zdiff 必须仍在 **95 Ω ±10%（85.5–104.5 Ω）**，
且相对基线的偏移 ≤ 3 Ω 视为"不敏感"、> 5 Ω 视为"需在设计中留余量"。

## 4. 已知偏差（不掩盖）

- G7（损耗预算）基线即 FAIL：`tools/loss_budget.py` 的解析预算比实测高 40%（ratio 0.598）。
  这是**预算口径**问题（R87），不影响 Zdiff/回损结论，但意味着"损耗对照"目前不可引用。
- 基线是**标称单点**：Dk/Df/线宽都取标称，未含工艺角 —— 这正是 §3 要补的。

## 5. 复跑命令

```powershell
cd D:\Work\ADS_AUTO_SIM
$env:PYTHONPATH="D:\Work\ADS_AUTO_SIM\.deps;D:\Work\ADS_AUTO_SIM\src"
$env:SIMADS_CORES="10"        # 可选，Workgroup 按核计费
& D:\Aphranda\Python\python.exe -u runs_conv_3g.py `
    projects\dsp_cpwg_baseline\baseline\BL_1797086470.aedb 40 40 41 `
    projects\dsp_cpwg_baseline\results\TX1_diffport_40g.s4p
& D:\Aphranda\Python\python.exe -u tools\score_diff_cpwg_skrf.py `
    --s4p projects\dsp_cpwg_baseline\results\TX1_diffport_40g.s4p `
    --candidate TX1_diffport_40g --length-mm 50 --w-mm 0.2083 `
    --out projects\dsp_cpwg_baseline\results\TX1_diffport_40g_score.json
```
