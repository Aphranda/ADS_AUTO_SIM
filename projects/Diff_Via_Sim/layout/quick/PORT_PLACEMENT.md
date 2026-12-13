# 端口放置单 / 交接说明（HFSS 3D Layout）

## 0. 最新状态（2026-12-13）

生成器已修掉一个**根因级 bug**：5 个介质盒（`diel_1..5`）曾被当成铜皮输出、且因名字不以 `_a` 结尾被赋成 `SIG_B` 网络
——整块板被"铜"覆盖，这既是 AEDT 报 `ambiguous net assignment` 的来源，也可能造成短路。

修复后（`layout.json` 34 个图元、nets = GND 24 / SIG_A 5 / SIG_B 5）重新导入得到干净工程：

**`projects/Diff_Via_Sim/layout/quick/dv_channel_clean.aedt`** —— 40 个图元、**4 个端口已建好并持久保存**
（`P1_T1/P2_T1` → SIG_A，`P1_T2/P2_T2` → SIG_B；重开 EDB 可见）。

所以现在**不需要手工建端口**，直接打开该工程 → Validate → Analyze → 导出 `.s4p` 即可。
下面的坐标表仍保留，用于核对端口是否落在正确位置。

工程：`projects/Diff_Via_Sim/layout/quick/dv_geo2.aedt`
（几何已导入完成：45 个图元、L1..L6 六层、6 个过孔、4 层平面含反焊盘避让；**没有任何端口**）

设计里已有 setup `Setup_4to10G` + sweep `Sweep_4to10G_40pt`（0.05–10 GHz）。

## 1. 四个端口的坐标（均为 mm，工程坐标原点 = 板左端中心线）

| Port | 信号层 | x | y | 参考层 | 走线图元 | 边 |
|---|---|---|---|---|---|---|
| P1_T1 | L1 | 0.0000 | −0.3785 | L2 | `trace_L1_a` | 3（左） |
| P1_T2 | L1 | 0.0000 | +0.3785 | L2 | `trace_L1_b` | 3（左） |
| P2_T1 | L6 | 20.0000 | −0.3785 | L5 | `trace_L6_a` | 1（右） |
| P2_T2 | L6 | 20.0000 | +0.3785 | L5 | `trace_L6_b` | 1（右） |

- 走线宽 0.463 mm，差分间距 0.294 mm，中心距 0.757 mm。
- AEDT 3D Layout 矩形边编号：**0=下、1=右、2=上、3=左**（与 `build_diff_via_pcb.py` 一致）。
- L6 是底面走线，参考平面在**上方**（L5）：若做 gap/wave 端口，`Layer Alignment` 需要 **Lower**（L1 用 Upper）。

## 2. 推荐建法（两种，任选）

**A. 双导体波端口（最稳，和 `pcb/cmp_B` 同一套）**

1. 在参考层（L2/L5）对应端口位置各放一个参考焊盘 `ref_pad_P1_T1` 等（生成器已输出，坐标见 `layout.json` 的 `ref_pad_*` 图元；若工程里没有，就是这批图元被跳过，需要在 HFSS 里补 4 个小方块 0.463×0.463 mm）。
2. `HFSS 3D Layout → Excitations → Wave Port`，选 **两导体**：信号走线边 + 参考焊盘对应边（边号同上）。

**B. Edge/Gap 端口**

- 选中走线端边（P1_* 选左端、P2_* 选右端），`Assign Excitation → Gap Port`，参考层选 L2 / L5。

## 3. 差分对

| 差分对 | 正 | 负 | 差分参考 | 共模参考 |
|---|---|---|---|---|
| DIFF_P1 | P1_T1 | P1_T2 | 100 Ω | 25 Ω |
| DIFF_P2 | P2_T1 | P2_T2 | 100 Ω | 25 Ω |

## 4. 求解与导出（人工做完端口后）

1. `Validate` 应无 error（"No excitations" 消失即端口认到了）；
2. `Analyze Setup_4to10G`；
3. 导出 Touchstone 时**只能选 4 个 terminal**，文件名请存成 **`.s4p`**（工具默认会写成 `.s2p`，那样 `skrf` 和评分器会按 2 端口解析）。

## 5. 导出后我这边做什么

你只要把 `.s4p` 放到 `projects/Diff_Via_Sim/layout/quick/` 下（或告诉我路径），我立刻：

1. 用 `tools/score_channel_mixed_mode.py` 算 SDD11/SDD21/SCD21/Zdiff；
2. 和现有 modeler 模型基线（`projects/Diff_Via_Sim/rebuild/baseline50/score.json`）按验收口径对比：
   `|ΔSDD21| ≤ 1 dB`、`|ΔZdiff| ≤ 3 Ω`、`|ΔSCD21| ≤ 6 dB`；
3. 出对照表 + 差异归因，写进方案阶段 B。

## 6. 需要我出的东西

- 若你希望**打开就有端口**：我已验证 EDB 建端口能持久保存（`bind_layout_ports_edb.py`，4 个端口 net=SIG_A/SIG_B，重开工程可见），可以给你一个"带端口的 EDB"版本；
- 若你打算在 GUI 里手工建：按上表做即可，我这边准备好后处理脚本等你的 `.s4p`。
