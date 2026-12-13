# DSP_SIM 项目体系（六体系落地）

Status: Active v0.1
Domain: DSP_SIM
Canonical: `docs/dsp_sim/PROJECT_SYSTEM.md`
Related: `docs/REPORT_TEMPLATE.md`、`docs/WORKFLOWS.md`、`docs/TOOL_REGISTRY.md`、`docs/diff_cpwg/00_DESIGN_PROPOSAL.md`、
`docs/diff_cpwg/03_M1_ENV_GATE.md`、`config/projects/dsp_cpwg_baseline.json`、
`tools/hfss/smoke_hfss3dlayout.py`
Last updated: 2026-12-13
Last updated: 2026-12-11
Owner: 仿真 owner（工具/工作流）+ 需求方（判据）+ 独立复核人（验收）

> 本文件是 DSP_SIM 的**事实入口**：任何“现在做到哪、依据是什么、下一步是什么”，
> 以本文件与其索引的文件为准；口头结论不算事实。

## 0. 目标与边界

| 项 | 内容 |
|---|---|
| 对象 | 800G OSFP 模块（Broadcom **BCM87803**，8×112G PAM-4 / 56 GBaud，7 nm） |
| 仿真范围（当前） | TOP（L1）差分支路 + L2 参考的两层电磁模型；后续再并入连接器与 DSP 扇出 |
| 不做（暂） | 整板全波、电源完整性、热、眼图/链路预算（后续阶段） |
| 成功判据 | ①基线可复跑并留证；②100/95/93 Ω 三组目标有可追溯结论；③任何结论能回到 run + 输入快照 + 复核 |

## 1. 文档体系（事实入口）

| 文档 | 作用 | 状态 |
|---|---|---|
| `docs/dsp_sim/PROJECT_SYSTEM.md`（本文） | 事实入口、状态账本、索引 | 新建 |
| `docs/diff_cpwg/00_DESIGN_PROPOSAL.md` | 例程方案（范围、判据、门禁、里程碑） | 已有 |
| `docs/diff_cpwg/01_STACKUP_GEOMETRY_SIMSETUP.md` | 叠层/几何/端口/扫频口径 | 已有 |
| `docs/diff_cpwg/02_CONTRACTS_AND_GATES.md` | 契约与门禁定义 | 已有 |
| `docs/diff_cpwg/03_M1_ENV_GATE.md` | 环境门 + 现场失败记录 F1–F7 | 已有 |
| `docs/TOOL_REGISTRY.md` | 工具版本矩阵与已验证调用 | 新建 |
| `docs/REPORT_TEMPLATE.md` | 每轮汇报模板（六段 + 收口） | 新建 |
| `docs/WORKFLOWS.md` | W1–W6 工作流定义 | 新建 |
| `docs/skills/roi-next-step.md` | 按 ROI 选下一步 | 新建 |
| `docs/dsp_sim/ROUND_01_REPORT.md` | 第 1 轮汇报（模板实例） | 新建 |
| `docs/dsp_sim/ROUND_02_REPORT.md` | 第 2 轮汇报（含 gRPC 不稳定的证据与绕行决策） | 新建 |
| `docs/dsp_sim/ROUND_03_REPORT.md` | 第 3 轮汇报（首个全波结论：Z0 50.4 Ω，二维偏高 9%） | 新建 |

## 2. 契约（跨边界、可验证）

| ID | 承诺 | 检查点 | 状态 |
|---|---|---|---|
| DSP-T01 | 叠层 TU933P：TOP 18 µm / PP 0.127 mm（Dk 3.07）/ L2 35 µm | `smoke_hfss3dlayout` 的 stackup 断言 | active |
| DSP-T02 | 端口为 edge port，数量与位置由 `port_list` 差分确认 | smoke 的 ports 断言 | active |
| DSP-T03 | 任意 HFSS 脚本必须经 `simads.hfss.session`（锁 + reaper） | 代码评审 + smoke 走 session | active |
| DSP-T04 | 结论必须挂 run 编号 + 输入快照 + s4p + 复核人 | `receipt.json` | pending（待 G6） |
| DSP-T05 | 差分/单端目标按网络分组（93/95/100 Ω 混用） | `evidence/highspeed_nets.json` | active |

## 3. 工具（版本即事实）

见 `docs/TOOL_REGISTRY.md`。当前关键组合：AEDT 2026.1 + pyaedt 1.10.0 + scikit-rf 2.3.0 + Extracta 24.1。
**换版本先跑冒烟**：`python tools/hfss/smoke_hfss3dlayout.py`。

## 4. 技能（怎么做的操作说明）

| Skill | 内容 | 位置 |
|---|---|---|
| `hfss-3dlayout-baseline` | 建 CPWG、pin port、setup/sweep、求解、导出、每步 flush | `docs/skills/hfss-3dlayout-baseline.md` |
| `touchstone-mixed-mode` | 4 端口顺序判定、显式混合模公式、DC 外推、TDR 窗口 | `docs/skills/touchstone-mixed-mode.md` |
| `brd-to-edb` | Extracta PATH、叠层占位、导入验证 | `docs/skills/brd-to-edb.md` |
| `roi-next-step` | U/C/R/B 打分选下一步 | `docs/skills/roi-next-step.md` |

## 5. 工作流（步骤、状态、停止条件）

```
输入(叠层/线宽/目标) → 布局 JSON → 3D Layout 建模 → 端口 → 求解 → s4p
      → skrf 评分(混合模/TDR) → score.json → 门禁 → receipt → 结论
```

- **停止条件**：冒烟红、端口数不符、solve 时间异常短（<10 s 视为未真正求解）、导出失败。
- **失败处置**：先查体系（契约/工具/流程），再改代码；每次失败写进 `runs/*.json` 与 `03_M1` 的失败表。

## 6. 证据与验收

| 证据 | 位置 |
|---|---|
| 冒烟结果 | `projects/dsp_cpwg_baseline/runs/smoke.json` |
| 板卡实测线宽 | `projects/dsp_cpwg_baseline/evidence/board_widths.json` |
| 87 条高速网络 | `projects/dsp_cpwg_baseline/evidence/highspeed_nets.json` |
| 二维基准验证 | `projects/dsp_cpwg_baseline/evidence/verify_baseline_2d.json` |
| 求解与评分 | `projects/dsp_cpwg_baseline/{runs,results}/` |

独立复核：每个结论由作者之外的复核人复跑 `score_diff_cpwg_skrf.py` 与 `smoke`，结论写 `receipt.json`。

## 7. 当前状态（状态账本）

| 里程碑 | 状态 | 依据 |
|---|---|---|
| 里程碑 | 状态 | 依据 |
|---|---|---|
| M0 方案 | OK | `docs/diff_cpwg/00`、`config/*` |
| M1 环境门 | OK | `runs/smoke.json`（五步全绿）、`03_M1` F1–F7 |
| M2 基线建模+求解 | OK | 单端 50 mm Z0 50.4 ohm；差分 50 mm Zdiff 99.1 ohm（隔离求解，solve 129.6 s） |
| M3 评分与门禁 | OK | G3–G7；W7 审计 82 项 0 失败 |
| M4 候选扫描 | OK | 8.5/9.0/10 mil: 100.63 / 100.00 / 99.11 ohm |
| M5 落盘与收口 | OK | `receipts/*.receipt.json`（4 个）、`EVIDENCE_INDEX.md` |
| M6 弯折/参数化提取 | BLOCKED | 弯折需 EDB 多边形（R30）；板卡数据丢失（R15） |
| M7 >30 GHz | PARTIAL | 端口模型限制，SDD21/SCD21 不可引用（ROUND_17/R19） |

**当前可信结论以 `docs/dsp_sim/EVIDENCE_INDEX.md` 为准**（自动生成，且被 W7 审计覆盖检查）。

## 8. 难点复核清单（碰到问题先走这里）

1. **是事实问题还是工具问题？** 先看 `runs/*.json` 的 `status`、`solve_s`、`ports`；solve < 10 s 基本是端口/几何无效。
2. **工具版本是否与 `TOOL_REGISTRY` 一致？** 不一致先跑冒烟，别改模型。
3. **契约是否被违反？** 端口数量/位置、层名、扫频频段是否与 `config/projects/dsp_cpwg_baseline.json` 一致。
4. **证据是否齐全？** 没有 `runs/` 记录的结果一律不采纳。
5. 以上都过了，才允许怀疑物理（叠层 Dk、铜箔粗糙度、几何）。

## 9. 下一步（按优先级）

1. 修复 4 端口基线：端口参考地显式化 + 共面地用条带（而非整板矩形），让 solve 时间与 2 端口冒烟同量级。
2. 用 skrf 出 Sdd/TDR，与二维解（109~110 Ω @10 mil）对照，形成第一条工程结论。
3. 补 `tools/hfss/smoke_hfss3dlayout.py` 的 known-fail 收敛（4 端口导出）。
4. 建 `docs/skills/*.md` 三个技能卡。
