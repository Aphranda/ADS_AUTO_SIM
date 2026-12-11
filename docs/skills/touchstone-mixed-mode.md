# Skill：4 端口 Touchstone → 混合模 + TDR

Status: Active v1.0
Domain: SKILL
Canonical: `docs/skills/touchstone-mixed-mode.md`
Related: `tools/score_diff_cpwg_skrf.py`、`config/scoring/diff_cpwg/diff_cpwg_launch_v1.json`
Last updated: 2026-12-12

## 何时用

拿到 4 端口 s4p，要出 Zdiff / SDD11 / SDD21 / SCD21 时。

## 端口顺序（必须先确认）

我们的 pin port 导出顺序是：

```
[1] P1_1 = x=0, y=+yc      [2] P1_2 = x=0, y=-yc
[3] P2_1 = x=L, y=+yc      [4] P2_2 = x=L, y=-yc
```

**判定方法**：看低频（0.05 GHz）的直通项——`S31 ≈ 0 dB`、`S42 ≈ 0 dB` 说明 1↔3、2↔4 是同一条线的两端。

## 混合模（显式公式，别用库的默认排序）

```
Sdd11 = 0.5*(S11 - S12 - S21 + S22)
Sdd21 = 0.5*(S31 - S32 - S41 + S42)
Scd21 = 0.5*(S31 + S32 - S41 - S42)
```

**为什么要显式写**：scikit-rf 2.3.0 的 `se2gmm(p=2)` 输出排序与直觉不同（实测把 SDD21 读成 −76 dB，实际是 −3 dB）。除非先验证排序，否则不要直接取 `s[2,0]`。

## TDR

1. 必须 **DC 外推**：`net.extrapolate_to_dc(kind="linear")`。不做会出现 “Frequency doesn't begin from 0”，Zdiff 从 99 Ω 跑成 79 Ω。
2. 外推要用**全频段**（0.05–20 GHz），不能先用评分 profile 的 0.1–40 GHz 截断（会再偏 ~6%）。
3. 取窗口：线的中段 `0.25·t_line … 0.75·t_line`，`t_line ≈ length_mm/150 ns`（TU-933+ 约 6.7 ps/mm）。50 mm → 0.083–0.25 ns。
4. 窗口要写进证据 JSON（`tdr_window_ns`），否则数字不可复核。

## 参考结果（50 mm，w=10/8.5 mil，gap 10.5，Dk 3.07）

| w (mil) | Zdiff | SDD11 | SDD21 |
|---|---|---|---|
| 8.5 | 100.9 Ω | −27.7 dB | −1.29 dB |
| 10.0 | 98.1 Ω | −19.6 dB | −1.37 dB |

证据：`projects/dsp_cpwg_baseline/candidates/comparison.json`
## 收敛阈值会影响 SCD21（实测）

同一 50 mm 模型，只改 `MaxDeltaS`：

| MaxDeltaS | Zdiff | SDD11 | SCD21 |
|---|---|---|---|
| 0.02 | 98.1 Ω | −19.6 dB | **−33.4 dB** |
| 0.005 | 99.1 Ω | −19.0 dB | **−41.2 dB** |

结论：**SCD21 对收敛阈值敏感（8 dB）**，Zdiff/SDD11 基本不敏感。
做共模转换结论时必须用 `--delta-s 0.005`（或更严），否则会把数值误差当成物理不对称。
