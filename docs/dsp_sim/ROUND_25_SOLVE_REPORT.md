# 攻坚目标 ROUND 25 汇报（40 GHz 波端口尝试：模型建成并通过 ValidateCircuit，但端口接法有缺陷）

> **更正（本轮追加）**：§2 里"50 MHz S31=0.995 → 两条线短在一起"是**读错端口序**。
> 该文件的导出顺序是 `1=W1_P, 2=W2_P, 3=W1_N, 4=W2_N`，所以 **S31 就是 P 线的插入损耗**（0.995 = 0 dB），
> 近端串扰是 S21（0.0088 ≈ -41 dB）。按 (1,3)(2,4) 配对重算：SDD11 -5～-8 dB、SDD21 -1.8～-3.7 dB、
> Zdiff_in 在 100→340 Ω 之间振荡——**真正的缺陷是端口面太宽导致失配**，不是"短接"。
> 文献口径见 `docs/dsp_sim/OPEN_SOURCE_REFERENCES.md` §2.4；修正后的曲线见
> `results/fig_TX1_wave_40g.svg`。
>
> 已改用**差分波端口**（`create_differential_wave_port`，一对线一个端口）：
> 0.05–1 GHz 实测 SDD11 **-49～-35 dB**、SDD21 **-0.03～-0.17 dB**、SCD21 -91～-65 dB
> （`results/fig_TX1_diffport_check.svg`），端口模型成立；40 GHz 全带正在求解。

## 0. 上轮下一步复议

| 上轮建议 | 结论 | 处置 |
|---|---|---|
| 2L 参数化 + 波端口，0.1–40 GHz | 已建、已解、已出 s4p | 但数据不可用，原因见 §3 |

## 1. 本轮实测

| 步骤 | 结果 |
|---|---|
| 2L 差分对建模型（50 mm，w 8.2 mil / s 8.8 mil / g 10 mil，TU933P_2L） | PASS，pin 端口 4 个 |
| AEDT 侧 edge(wave) 端口 | FAIL：`Failed to execute gRPC AEDT command: GetAllPortsList`（镜像走线只能建出 3/4，与代码注释一致） |
| EDB 侧 `create_bundle_wave_port` 4 个（极值因子 5 默认） | FAIL：`HFSS port geometry for W1_N:T1 intersects W1_P:T1`（端口面互相重叠） |
| 同上，`horizontal_extent_factor=1.2` | **ValidateCircuit=1**，4 端口 |
| 0.05–40 GHz 求解（自适应 40 GHz、δs=0.005、41 点） | PASS：23 m 25 s，s4p 29 121 B |
| 打分 | SDD11 最差 **-0.12 dB**、SDD21 最差 -30.17 dB、Zdiff 72/63 Ω |

## 2. 判读

原始 S 矩阵暴露问题：50 MHz 处 **S31 = 0.995**（近端 P↔N 几乎全通）、其余频点 S11 在 0.25–0.6 之间抖动。
一对本该互不直通的差分线，在低频就读成"短在一起"，说明波端口的参考面/端口面把两条线连起来了——
`create_bundle_wave_port` 的默认几何（横向极值因子 × 线宽 + 共面地）在这个间距（边缘 gap 0.22 mm）下
无法给出互不重叠、又各自覆盖到参考地的端口面。`horizontal_extent_factor=1.2` 只是让它们**不再相交**，
并没有让端口变成合法的"线对地"波端口。

**结论：40 GHz 波端口数据不可引用**；R84/D2 那条"2L + 波端口 40 GHz"需要先解决端口几何（每线一个
"线—地"波端口面，或改成 2 个差分波端口），不是换个参数就能过。

## 3. 结论

- 求解链路本身没问题（23 m 25 s、41 点、ValidateCircuit=1 都成立）；
- 问题在**端口模型**：与 ROUND_17 的老结论一致——>30 GHz 的端口建模是本项目的真卡点；
- 因此 40 GHz 的 SDD21/SCD21/Zdiff **仍然不可引用**，`TX1_wave_40g_score.json` 只作"端口缺陷"的证据保留；
- 下一轮要么（a）按 Ansys 手册的波端口几何手工构造"线—地"端口面，要么（b）用 2 个差分波端口 + 混合模导出。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 建模 | 4 端口 + ValidateCircuit=1 | PASS |
| 求解 | 0.05–40 GHz 出 s4p | PASS（23 m 25 s，29 kB） |
| 端口正确性 | 低频互不直通（S31 应很小） | **FAIL**（S31=0.995） |
| 数据可用性 | SDD11/SDD21 合理 | **FAIL**（-0.12 dB / -30 dB） |

## 5. 偏差与残余

| # | 残余 | 状态 |
|---|---|---|
| **R85** | 2L 波端口几何不成立（端口面重叠/互连），40 GHz 数据不可用 | OPEN（首要） |
| R84 | 8 层裁切到 67 GHz 内存不可行；>30 GHz 必须波端口 | OPEN |
| R83 | 芯片 56 GBaud → 需 60–67 GHz | OPEN |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 40 GHz 求解 | `runs/wave_40g.log`（23 m 25 s，41 点） |
| s4p（端口缺陷，仅供诊断） | `results/TX1_wave_40g.s4p` |
| 打分 | `results/TX1_wave_40g_score.json` |
| 端口脚本 | `runs_make_wave_ports.py`（含极值因子参数） |

## 7. 下一步

1. 按 Ansys 手册的"Gap/Wave port + reference surface"几何，为每条线单独构造覆盖到参考地的端口面
   （宽度 ≥ w + 2×间隙到地，且不跨越相邻线），再用 `validate` + 低频 S31 判定；
2. 或改用 2 个差分波端口（一对线一个端口），导出 2 端口差分 S 参数，再与打分器对接；
3. 判定标准先定死：**低频 S31 < -20 dB** 才允许相信这对端口，然后再谈 40 GHz。

## 8. 收口清单

- 证明 AEDT 侧 edge(wave) 端口在这对镜像走线上建不出 4 个（gRPC 直接失败）
- 证明 EDB 侧 bundle wave port 默认几何会重叠、缩小后又"互连"（S31=0.995）
- 把 40 GHz 数据明确标为不可用，避免下一轮误引
- 定下端口验收前置判据：低频 S31 < -20 dB
