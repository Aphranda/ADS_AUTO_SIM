# ROUND 02 汇报（按 `docs/REPORT_TEMPLATE.md`）

Status: Draft v1.0
Domain: DSP_SIM
Canonical: `docs/dsp_sim/ROUND_02_REPORT.md`
Related: `docs/dsp_sim/ROUND_01_REPORT.md`、`docs/WORKFLOWS.md`、`docs/skills/roi-next-step.md`、`docs/TOOL_REGISTRY.md`
Date: 2026-12-11

---

## 0. 上轮“下一步”复议

| 上轮推荐 | 前提是否变化（本轮新证据） | 结论 | 本轮处置 | 影响 |
|---|---|---|---|---|
| 修 4 端口基线（端口参考地 + 共面地条带），ROI 6.3 | 是：四种改法均失败，且失败点集中在 pyaedt gRPC 层（CreateBox / ExportNetworkData），不是几何本身 | 修改 | 保留该目标，但执行路径改为“绕开 gRPC”（原生 AEDT 脚本），下一轮做 | 本轮不产生 s4p，R1/R2 保持 OPEN |

## 1. 本轮目标与范围

- 目标：修 4 端口基线，拿到 s4p 与 Zdiff。
- 不做：不改线宽、不碰 Dk 争议（需 R1 的证据）。
- 进入条件：冒烟 PASS（上轮末）。

## 2. 做了什么（按工作流编号，含失败路径）

| 工作流 | 动作 | 产物 | 结果 |
|---|---|---|---|
| W1 | 冒烟门：叠层/几何/端口/求解/导出五步 | `runs/smoke.json` | ✅ PASS（solve 95.9 s，s2p 已导出） |
| W1 | 4 端口：地改到 L2 + 共面地条带（去重叠） | `runs/auto_solve.json` | ❌ solve 3.9 s，导出 `ExportNetworkData` |
| W1 | 探边：`GetEdgeIDsFromObject` 选正确端口边 | — | ❌ gRPC 不支持该方法 |
| W1 | 改走 3D Modeler（单端 50 mm，梯形截面 + 波端口） | `runs/build_se3d.json` | ❌ `CreateBox` gRPC 失败 |
| W1 | 加 `apply_grpc_startup_compat` + 材料后延迟（排除时序） | — | ❌ 同点失败 |

## 3. 证据

| 结论 | 证据 | 复跑 |
|---|---|---|
| 2 端口单线模型全链路可用（含导出） | `runs/smoke.json` | `python tools/hfss/smoke_hfss3dlayout.py` |
| 4 端口模型求解退化（3.9 s）且导出失败 | `runs/auto_solve.json` | `python tools/hfss/run_baseline_auto.py ...` |
| 3D Modeler 路径在建几何第一步即失败 | `runs/build_se3d.json` | `python tools/hfss/build_cpwg_baseline_3d.py --mode se ...` |
| 板卡与二维结论 | `evidence/*.json` | 见 ROUND_01 §3 |

## 4. 质量门

| 门 | 判据 | 结论 | 证据 |
|---|---|---|---|
| 工具门 | 冒烟 PASS | ✅ | `runs/smoke.json` |
| 输入门 | 叠层/几何/端口与 config 一致 | ✅ | `config/stackups/TU933P_2L_TOP.json` |
| 数值门 | solve ≥ 30 s 且收敛 | ❌ 4 端口 3.9 s | `runs/auto_solve.json` |
| 指标门 | Zdiff/SDD | ⬜ 无 s4p | — |
| 证据门 | run + 快照 + sNp + 复核 | ⚠️ 缺 sNp/复核 | — |

## 5. 偏差与残余

**偏差**

| # | 原计划 | 实际 | 理由 | 影响 |
|---|---|---|---|---|
| D1 | 本轮出 Zdiff | 未出 | gRPC 层不稳定，四种改法都撞同一堵墙 | 结论推迟一轮 |

**残余**

| # | 残余 | 状态 | 触发条件 | 复验判据 | 闭环 |
|---|---|---|---|---|---|
| R1 | 4 端口模型求解退化 | OPEN | 每次建模 | solve ≥ 30 s + 4 端口 s4p | M3 |
| R2 | 4 端口导出 `ExportNetworkData` | OPEN | 4 端口 | `results/base_10mil.s4p` | M3 |
| R6 | pyaedt gRPC 在多对象/多次调用下不稳定（CreateBox/CreatePolyline/ExportNetworkData/GetEdgeIDsFromObject） | **新** | 任意脚本 | 冒烟 + 4 端口均稳定 | M2 |
| R3/R4/R5 | 同 ROUND_01 | OPEN | — | — | M4/M5 |

## 6. 提交与凭证

| 类型 | 文件 | 凭证 |
|---|---|---|
| 工具 | `tools/hfss/run_baseline_auto.py`（L2 参考 + 共面条带 + solve 退化标记） | 本轮提交 |
| 工具 | `tools/hfss/build_cpwg_baseline_3d.py`（`--mode se|diff`、gRPC 兼容、材料后延迟） | 本轮提交 |
| 证据 | `runs/smoke.json`、`runs/auto_solve.json`、`runs/build_se3d.json` | 本轮提交 |
| 报告 | 本文件 | 本轮提交 |

## 7. 下一步（按 `docs/skills/roi-next-step.md` 重新打分）

| 候选 | U | C | R | B | ROI |
|---|---|---|---|---|---|
| **原生 AEDT IronPython 建同一模型并导出**（绕开 pyaedt gRPC） | 5 | 2 | 4 | 5 | **6.5** |
| 继续在 pyaedt 里换版本（1.4/1.5）试 | 3 | 2 | 1 | 5 | 3.5 |
| 只做二维+实测对照，放弃全波 | 2 | 5 | 5 | 3 | 4.4 |
| 补文档/技能 | 2 | 4 | 5 | 5 | 3.3 |

结论：下一轮做**原生 AEDT 脚本**路径（`ansysedt -ng -runscript`），它不依赖 pyaedt 的 gRPC 桥，且与 2026.1 同源。

## 8. 收口清单

- ☑ 结论均有证据文件与复跑命令
- ☑ ❌/⚠️ 有归属与复验判据（R1/R2/R6）
- ☑ 契约状态照录，未擅自升级
- ☑ 工具版本与 `TOOL_REGISTRY` 一致，冒烟已跑
- ☑ 提交范围清晰
- ☑ 下一步已打分排序
