# Diff_Via_Sim — M9 六层差分过孔通道

60 mm 差分链路（L1 走线 → 差分过孔 → L6 走线）的参数化建模、几何自检与（进行中的）端口/仿真。
所有几何都由 `model/diff_via_channel_spec.json` 与 `config/stackups/M9_6L_1P6MM.json` 驱动，
没有手工在 AEDT 里画的对象。

## 目录

```
model/                      3D Modeler 版（早期，作几何对照）
  diff_via_channel_spec.json      参数单一真源（层叠/过孔/线宽/端口）
  diff_via_channel.aedt           3D Modeler 工程
  diff_via_channel_build.json     建模报告（实体回读 + Validation）
  diff_via_channel_audit.json     解析审计（30 项）
  REVIEW_diff_via_channel.md      该版的建模与审查报告

pcb/                        HFSS 3D Layout 版（当前主线）
  README_diff_via_pcb.md          层叠/图元/构建说明
  CMP_relief_A_vs_B.md            A/B 挖空方案对比
  PORT_REVIEW.md                  端口建立与审查（当前：不通过，S 参数待重跑）
  cmp_A/                          方案 A：L1/L6 挖空 = 内层 28.5 mil（讲义口径）
  cmp_B/                          方案 B：L1/L6 挖空 = 焊盘 + 共面间隙（业界口径，含 4 个端口）
  cmp_AB.png                      两方案局部对比图
  layout*.json                    版图数据（每层图元，可读、可 diff）

literature/                 参考论文摘要（EPEPS 2026 差分 Tab 结构）
```

## 参数与命令

层叠 `config/stackups/M9_6L_1P6MM.json`：M9，Dk 3.1 / Df 0.002，六层 1.6 mm，
L1→INNER1 介质 0.105 mm；差分对线区 w = 0.2272 mm、gap = 0.2 mm（100 Ω 差分，解析），
过孔 pitch 0.7569 mm（29.8 mil），反焊盘 28.5 mil 长圆槽，斜角收拢，地孔 + 缝合孔阵列。

```powershell
# 1. 生成 3D Layout 工程（--relief cpw | uniform）
python tools/hfss/build_diff_via_pcb.py `
  --spec projects/Diff_Via_Sim/model/diff_via_channel_spec.json `
  --stackup config/stackups/M9_6L_1P6MM.json `
  --project projects/Diff_Via_Sim/pcb/cmp_B/diff_via_pcb_b.aedt `
  --layout-out projects/Diff_Via_Sim/pcb/cmp_B/layout_b.json `
  --out projects/Diff_Via_Sim/pcb/cmp_B/build.json --skip-ports --relief cpw

# 2. 40 项几何自检
python tools/hfss/audit_diff_via_pcb_layout.py --spec ... --stackup ... --layout ...

# 3. 出逐层版图（SVG + PNG）
python tools/hfss/render_diff_via_layout_svg.py --layout ... --stackup ... --out ....svg

# 4. 建 4 个 GCPW 端口（并可选求解）
python tools/hfss/create_gcpw_ports_edges.py --project ... --out ... --solve

# 5. 4 端口 s4p → 混合模 + SVG
python tools/hfss/plot_diff_via_pcb_sparams.py --touchstone ....s4p --out-dir ...
```

辅助脚本：`calc_diff_coupling.py`（奇偶模/耦合系数）、`calc_gcpw_impedance.py`（GCPW 阻抗）、
`check_gcpw_layers.py`（逐 x 站检查共面间隙与焊盘净距）、`compare_relief_variants.py`（A/B 拼图）。

## 状态

| 项 | 状态 |
|---|---|
| 层叠 / 图元 / 反焊盘 / 斜角 / 地孔 | 完成，40 项自检通过 |
| 100 Ω 差分 | 解析值 100.0 Ω，**未经 TDR 验证** |
| 4 个 GCPW 端口 | 已建、已挂参考、可求解；S 参数开路 → 见 `pcb/PORT_REVIEW.md` |
| 求解收敛 | 上次仅 2 次自适应（ΔS 0.08），需 6 次 / 0.02 重跑 |

## 历史脚本

早期探索用的一次性脚本（EDB 建端口、探测、旧求解流程等）已移到
`archive/diff_via_sim_2026-11/tools/`，只作记录，不再维护。
