# ROUND 10 汇报（按 `docs/REPORT_TEMPLATE.md`）

Status: Draft v1.0
Domain: DSP_SIM
Canonical: `docs/dsp_sim/ROUND_10_REPORT.md`
Related: `ROUND_09_REPORT.md`、`docs/REFACTOR_PLAN.md`、
Date: 2026-12-12

---

## 0. 上轮“下一步”复议

| 上轮推荐 | 前提变化（本轮证据） | 结论 | 处置 |
|---|---|---|---|
| R11：换端口降低 SDD11（假设 launch 主导） | 2 mm 模型 SDD11 已达 **−26.3 dB**，50 mm 才是 **−19.6 dB** → 退化的部分来自 50 mm 线本身，不是端口 | 修改 | 先做 2 mm 对照（本轮已完成），端口改造优先级下调 |

## 1. 目标与范围

- 目标：B2 归档 3D Modeler 脚本；用 2 mm 模型量化 launch 对 SDD11 的贡献。
- 不做：不换端口（证据表明不是主要矛盾）、不上 67 GHz。

## 2. 做了什么

| 项 | 动作 | 产物 | 结果 |
|---|---|---|---|
| B2 | `build_cpwg_baseline_3d.py`（CreateBox 反复失败的 3D Modeler 路径）`git mv` → attic | `tools/hfss/attic/` | ✅ |
| R11 诊断 | 2 mm 差分模型（同叠层/同端口/同口径），求解 40.7 s | `results/launch_2mm.s4p` | ✅ |
| 评分 | 2 mm 与 50 mm 同口径对比 | `results/launch_2mm_score.json` | ✅ |

## 3. 结论（本轮核心）

| 指标 | 2 mm | 50 mm |
|---|---|---|
| Zdiff | 97.9 Ω | 98.1 Ω |
| **SDD11 最差** | **−26.3 dB** | **−19.6 dB** |
| SDD21 | −0.05 dB | −1.37 dB |
| SCD21 | −56.7 dB | −33.4 dB |

**结论一：launch 不是主要限制。** 2 mm（几乎是纯 launch）已有 −26 dB；50 mm 退化到 −19.6 dB，说明退化发生在 50 mm 的线体上（介质损耗/阻抗波纹/铜箔），换端口收益有限。
**结论二：R11 的前提被证伪**，端口改造降为“可选优化”，不再列为下一步的首要项。
**结论三：SCD21 从 −56.7 dB 恶化到 −33.4 dB**，说明 50 mm 长度上存在共模转换（几何/材料不对称或端口不完全对称），这条比 SDD11 更值得追。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 工具门 | 冒烟 PASS（上轮） | ✅ |
| 数值门 | 2 mm solve 40.7 s（>30 s） | ✅ |
| 指标门 | 2 mm 三闸门 PASS | ✅ |
| 证据门 | s4p + score + run | ✅ |

## 5. 残余

| # | 残余 | 状态 | 复验判据 |
|---|---|---|---|
| R11 | 端口非对称，SDD11 −19.6 dB | **降级**（非主要限制） | 换端口后改善 ≤ 3 dB 即证实 |
| **R13** | 50 mm 上 SCD21 从 −56.7 恶化到 −33.4 dB（共模转换） | **新** | 定位为几何不对称或材料各向异性 |
| R12 | 只到 10/20 GHz | OPEN | 67 GHz |
| B4 | `run_existing_hfss3dlayout_verdict.py` 与 `run_baseline_auto` 职责重叠 | OPEN | 合并评估 |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 归档 | `tools/hfss/attic/build_cpwg_baseline_3d.py` |
| 结果 | `results/launch_2mm.s4p`、`results/launch_2mm_score.json` |
| 运行 | `runs/launch_2mm.json`（solve 40.7 s） |

## 7. 下一步

1. 追 R13：SCD21 随长度恶化的来源（先看 TDR 上两条线的时延差，再看叠层/材料对称性）。
2. 67 GHz 第二遍（R12），同时观察 SDD11/SCD21 是否继续恶化。
3. 端口改造只作为“若 R13 指向端口”时的备选。

## 8. 收口清单

- ☑ 结论有 2 mm/50 mm 同口径证据
- ☑ 被证伪的假设已降级（R11）
- ☑ 新残余 R13 有复验判据
- ☑ 提交范围清晰
