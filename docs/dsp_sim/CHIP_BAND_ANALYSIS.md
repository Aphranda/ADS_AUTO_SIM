# 芯片型号与仿真频带要求（BCM87803 / 56 GBaud → 需要到 67 GHz）

Status: Active v0.1
Domain: DSP_SIM
Date: 2026-12-12
Related: `docs/dsp_sim/PROJECT_SYSTEM.md`、`docs/dsp_sim/ACCEPTANCE.md`（DSP-T07）、
`config/scoring/diff_cpwg/diff_cpwg_launch_v1.json`

## 1. 芯片

| 项 | 值 | 出处 |
|---|---|---|
| 型号 | **Broadcom BCM87803**（BCM8780X 系列，7 nm 800GbE PAM-4 PHY） | 仓库 `PROJECT_SYSTEM.md §0`；[Broadcom 87803 产品页](https://docs.broadcom.com/doc/87803-PB) |
| 通道 | **8 × 112 Gb/s PAM-4 @ 56 GBaud**（另有 8×106 Gb/s @ 53 GBaud 模式） | 同上，[HSSL 产品页](https://hssl.us/broadcom-7nm-8x106g-pam-4-duplex-front-panel-low-power-phy-bcm87803/) |
| 应用 | 800G DR8 / 2×400G FR4，OSFP/QSFP-DD | 同上 |

## 2. 频带推导

| 量 | 值 | 说明 |
|---|---|---|
| 符号率 | 56 GBaud | 每 lane 112 Gb/s ÷ 2 bit/symbol |
| **Nyquist** | **28 GHz** | PAM-4 基波 |
| PAM-4 主瓣 | 0–56 GHz | 频谱零点在 1×Baud |
| 112G 链路 COM/合规常用带 | **60–67 GHz** | ≈2.1–2.4× Nyquist；本仓库历史也用过 0.1–67 GHz |
| 本仓库打分口径 | **0.1–40 GHz** | `diff_cpwg_launch_v1.json` 的 `band_ghz` |

**结论：仿真带至少 40 GHz（仓库打分口径），要回答 112G PAM-4 的真问题应到 67 GHz。**
当前 `TX1_4p` 的 0.05–3 GHz 只有目标带宽的 **4.5%**，Nyquist 都没到——这也是为什么
Zdiff(f)/TDR 曲线不可用的根本原因（见 ROUND_24）。

## 3. 在本机上能不能跑到 67 GHz

| 模型 | 1 GHz 参考成本 | 67 GHz 预估 | 可行性 |
|---|---|---|---|
| 8 层裁切（24 图元 + 462 过孔） | 702k 四面体 / 7.5 GB / 22 min | 网格按 ~λ/10 细化约 6× → 四面体 ~10⁸ 量级 | **不可行**（32 GB 内存） |
| 3 层精简（`TX1_2L`） | 22k 四面体 | 网格 ×50–200 | 40 GHz 可能，67 GHz 需再裁 |
| 参数化 2L 差分对（`TU933P_2L`） | 数万四面体 / 分钟级 | 分钟–小时级 | **可行**（仓库历史 0.1–40 GHz 均在此模型） |
| 发射端局部（≤5 mm）裁切 | 更小 | 可行 | **67 GHz 首选** |

另外两条硬约束：

- **DSP-T07：>30 GHz 只用波端口**。当前 `TX1_4p` 是 4 个 gap 边端口，直接扫到 67 GHz 会复现
  ROUND_17 的"端口伪影"——>30 GHz 的 SDD21/SCD21 不可引用。
- `delta_s ≤ 0.005`（DSP-T06）在高频下更难收敛，需要配合自适应频率取在带顶。

## 4. 决策建议

| 目的 | 模型 | 频带 | 端口 | 预估 |
|---|---|---|---|---|
| 满足仓库验收口径 | 参数化 2L 差分对（长度 ≥45 mm） | 0.1–40 GHz，≥41 点 | 波端口 | 数十分钟–2 h |
| 回答 112G PAM-4 | 发射端局部（≤5 mm）或 2L | 0.1–67 GHz，≥101 点 | 波端口 | 数小时 |
| 实物 1:1 复核 | 现有 `TX1_4p` 裁切 | 0.05–3 GHz | gap 端口 | 已完成（准静态 99.8 Ω） |

**不建议**把 8 层 462 过孔的整段裁切硬拉到 67 GHz：内存不够，且 gap 端口在该带不可信。

## 5. 待核实

- BCM87803 的确切 lane 模式（8×112G@56 GBaud 与 8×106G@53 GBaud）对应哪一档板卡配置，
  需以 `D:\Work\DSP\Data` 的 net 命名与 `evidence/highspeed_nets.json` 的 93/95/100 Ω 分组为准（R83）。
