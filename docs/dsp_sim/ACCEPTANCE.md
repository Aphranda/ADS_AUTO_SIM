# 体系验收（六体系逐项核对）

Status: Final v1.0
Domain: ADS_AUTO_SIM
Canonical: `docs/dsp_sim/ACCEPTANCE.md`
Related: `docs/dsp_sim/PROJECT_SYSTEM.md`、`docs/REPORT_TEMPLATE.md`、`docs/dsp_sim/PARAM_MODELING.md`、`docs/dsp_sim/LOG_CONVENTIONS.md`
Last updated: 2026-12-12

> 验收口径沿用目标原文：**六体系骨架 + 统一汇报模板 + 统一工作流定义 + 工具版本契约与冒烟门 + 证据与复核规则**，
> 并且**每轮以可复跑的冒烟测试、证据文件与一份按模板写的汇报收口**。
> 每项都给出“文件 / 命令 / 证据”三要素，缺一不算通过。

## 0. 一句话结论

**六体系骨架已建成并可自检**：`check_all.py` 一条命令依次跑 W0 契约门、W1 冒烟门、W7 体系自检，
三项全绿（0 个失败，87 项检查），且首例（800G 差分 CPWG 基线）已产出可引用的 Zdiff/损耗结论与同类证据链。

## 1. 文档体系

| 要求 | 文件 | 证据 | 状态 |
|---|---|---|---|
| 统一汇报模板（六段 + 收口清单） | `docs/REPORT_TEMPLATE.md` | 42 份 `ROUND_*_REPORT.md` 均按其章节编号，W7 自动校验 | ✅ |
| 工作流定义（状态机 + 门禁） | `docs/WORKFLOWS.md`（§0 收口命令、§0b 新项目五步、W1–W6） | W7 校验入口脚本与 checks 存在 | ✅ |
| 工具版本契约 | `docs/TOOL_REGISTRY.md`（含 §5 工作副本与代理） | W0 不含此项；由 §3 冒烟承担 | ✅ |
| 项目体系实例 | `docs/dsp_sim/PROJECT_SYSTEM.md`（DSP-T01…T08、M0–M7） | 里程碑与证据索引一致 | ✅ |
| 证据索引 | `docs/dsp_sim/EVIDENCE_INDEX.md`（自动生成） | W7 `evidence index coverage` 检查结果 | ✅ |

## 2. 契约体系

| 契约 | 内容 | 检查点 | 状态 |
|---|---|---|---|
| DSP-T01 | TU-933+ 两层叠层（18 µm / 0.127 mm Dk3.07 / 35 µm） | 冒烟 `stackup` 断言 | ✅ |
| DSP-T02 | 端口位置与数量由 `port_list` 确认 | 冒烟 `ports`、W2 `len_eq` | ✅ |
| DSP-T03 | 所有 HFSS 脚本经 `simads.hfss.session` | `layout_ops.open_layout` 已归一 | ✅ |
| DSP-T04 | 结论挂 run + s4p + score + 复核人 | W6 receipt（4 份） | ✅ |
| DSP-T05 | 网络按 93/95/100 Ω 分组 | `evidence/highspeed_nets.json` | ✅ |
| DSP-T06 | 收敛阈值 `delta_s ≤ 0.005` | W2 `le` 检查 | ✅ |
| DSP-T07 | >30 GHz 只用波端口 | W2 `policy_port_freq` | ✅ |
| DSP-T08 | 阻抗结论仅 ≥35 mm（短线需去嵌） | `score.metrics.short_line_bias` | ✅ |

契约门：`python tools/workflows/run_workflow.py w0_contracts` → **PASS**（0 失败）。

## 3. 工具体系

| 项 | 内容 | 状态 |
|---|---|---|
| 版本矩阵 | AEDT 2026.1 / pyaedt 1.10.0 / skrf 2.3.0 / Extracta 24.1 | ✅ 记录在 TOOL_REGISTRY |
| 冒烟门 | `tools/hfss/smoke_hfss3dlayout.py`（叠层/几何/端口/求解/导出） | ✅ 五步 PASS，solve ≈57 s |
| 隔离求解 | `src/simads/hfss/solve_once.py` + `layout_ops.solve_isolated` | ✅ 5 s 超时与 600 s 正常两条路径均验证 |
| 评分器 | `tools/score_diff_cpwg_skrf.py`（G3–G7） | ✅ W7 自检 `G7=pass ratio=1.039` |

## 4. 技能体系

| 技能卡 | 内容 | 命令可跑 |
|---|---|---|
| `docs/skills/hfss-3dlayout-baseline.md` | 建模→端口→求解→导出顺序 + 5 个坑 | ✅ 实跑 exit 0 |
| `docs/skills/touchstone-mixed-mode.md` | 端口顺序、显式混合模、DC 外推、TDR 窗口 | ✅ 评分器验证 |
| `docs/skills/brd-to-edb.md` | Extracta PATH、叠层占位、导入验证 | ✅ 历史验证 |
| `docs/skills/roi-next-step.md` | U/C/R/B 打分选下一步 | ✅ 每轮使用 |

## 5. 工作流体系

| 工作流 | 入口 | 机读 checks | 实跑证据 | 状态 |
|---|---|---|---|---|
| W0 契约 | `tools/contracts/check_contracts.py` | ✅ | `runs/contracts.json` | ✅ |
| W1 冒烟 | `tools/hfss/smoke_hfss3dlayout.py` | ✅ | `runs/smoke.json` | ✅ |
| W2 建模+求解+导出 | `tools/hfss/run_baseline_auto.py` | ✅ 6 项 | `runs/w2_e2e_*.json` | ✅ |
| W3 评分 | `tools/score_diff_cpwg_skrf.py` | ✅ | `results/*score.json` | ✅ |
| W4 候选扫描 | `tools/workflows/run_candidates.py` | ✅ | `candidates/comparison_ds005.json` | ✅ |
| W6 收口 | `tools/workflows/make_receipt.py` | ✅ | `receipts/*.receipt.json`（4） | ✅ |
| W7 体系自检 | `tools/workflows/audit_system.py` | ✅ | `runs/system_audit.json`（87 项） | ✅ |
| W5 板卡导入 | —（数据丢失） | — | — | ⛔ 阻塞（R15） |

## 6. 证据与验收体系

| 要求 | 实现 | 证据 |
|---|---|---|
| 证据可追 | 每次运行写 `runs/*.json`（分阶段 flush） | 54+ 运行记录 |
| 结论可追 | `score.json` 带 metrics/gates/notes | 7 份当前有效 |
| 收口凭证 | `receipts/*.receipt.json`（13 项检查 + sha256） | 4 份 |
| 防漂移 | W7 `evidence index coverage` | 每个 score 必须在索引中 |
| 无源自洽 | G6 `power_sum_max ≤ 1.02` | 全部当前结果通过 |
| 损耗一致性 | G7 `0.8 ≤ 实测/解析 ≤ 1.4` | 0.879–1.039 |

## 7. 首例结论（800G 差分 CPWG）

| 项 | 数值 | 证据 |
|---|---|---|
| 100 Ω 差分（w=8.5 / 9.0 / 10 mil，50 mm，10 GHz） | 100.63 / 100.00 / 99.11 Ω | `candidates/*/score.json` |
| 50 mm @10 GHz 损耗 | 实测 1.31 dB vs 解析 1.27 dB（比值 1.04） | G7 |
| 粗糙度影响（0.8 µm，光滑铜为下界） | +0.7 dB @10 GHz | `runs/loss_budget.json` |
| 短线（20 mm） | 96.03 Ω，偏低 ~4%（DSP-T08 限制引用） | `results/d20_score.json` |
| 供应商表核验 | 8.5 mil/10.5 gap → 全波 100.63 Ω（差 0.6%） | ROUND_06 |

## 8. 未关闭项（转后续任务，不影响本目标验收）

| ID | 内容 | 状态 | 复验判据 |
|---|---|---|---|
| R31/R32 | 短线 launch 去嵌（ABCD 病态，需时域拟合） | OPEN | 去嵌后 20 mm 与 50 mm 差 ≤1% |
| R29/R30 | 弯折几何（需 EDB 多边形，pyaedt 3D Layout 只有矩形） | OPEN | `se_s11 ≤ −10 dB` 的弯折模型 |
| R15/W5 | 板卡 `.aedb` 丢失（E 盘不可恢复） | BLOCKED | 有数据后 W5 PASS |
| R16 | 粗糙度未进模型 | OPEN | 模型含粗糙度后 loss_ratio 仍 ≤1.4 |

## 9. 验收命令（可复跑）

```powershell
$env:PYTHONPATH="D:\Work\ADS_AUTO_SIM\.deps;D:\Work\ADS_AUTO_SIM\src"
python tools/workflows/check_all.py    # W0 + W1 + W7，约 75 s
```

预期输出：三项全 `PASS`，`verdict: PASS`，写入 `projects/dsp_cpwg_baseline/runs/check_all.json`。
---

## 10. 参数化阶段验收（长期目标第二轮）

| 要求 | 产物 | 证据 | 状态 |
|---|---|---|---|
| 板卡真实几何 → 参数表 | `tools/extract/extract_board_pairs.py` → `evidence/diff_pairs_params.json` | 52 对（层/线宽/中心距/正负线长/不等长/过孔） | PASS |
| 分层统计与异常剔除 | `tools/extract/pairs_stats.py` → `evidence/diff_pairs_stats.json` | TOP 9.65/19、L4 7.47/17；剔除 19 个异常对 | PASS |
| 参数表 → 仓库 layout schema | `tools/extract/params_to_layout.py` → `evidence/board_param_layout.json` | 52 对，含 edge_gap = pitch − width | PASS |
| 提取链路工作流化 | `config/workflows.json` 的 `w5_board_intake` | `runs/board_intake.json`（verdict PASS，pairs=52） | PASS |
| 真实参数入模 | TOP 9.65/9.35 → **99.81 Ω**；L4 7.47/9.53 → **99.74 Ω** | `results/board_top_score.json`、`board_l4_score.json` | PASS |
| 与板卡/供应商表一致性 | 板卡按 95 Ω 表设计；全波同几何高约 **5%（口径差）** | `EVIDENCE_INDEX` 结论行、DSP-T05 | PASS（差异已定性） |
| 收口命令 | `check_all.py` | W0 0.4 s / W1 77.5 s / W7 1.6 s，verdict PASS | PASS |

**未完成（明确挂起，不影响本阶段验收）**

| ID | 内容 | 原因 |
|---|---|---|
| R30 | 弯折（L 形）参数化模型 | pyaedt 3D Layout 无多边形接口；EDB 多边形或 DXF 需另行接入 |
| R33 | DXF 提取 | 需从 GUI/Allegro 导出 DXF（脚本导出不可用） |
| R32 | 短线去嵌 | ABCD 病态，需时域拟合 |

---

## 11. 参数化重建验收（长期目标：线 + 过孔参数化）

| 要求 | 产物 | 证据 | 状态 |
|---|---|---|---|
| spec 参数表（线/过孔/地孔/叠层） | `projects/Diff_Via_Sim/model/diff_via_channel_spec.json` | 33 项参数 | PASS |
| 由参数重建 HFSS 3D 模型（design variables） | `tools/hfss/build_diff_via_channel.py` | `rebuild/base/build.json`（status ok、33 变量、18 s） | PASS |
| 求解 + 导出 s4p（0–38 GHz，δs 0.005，波端口） | `tools/hfss/solve_param_channel.py` | `rebuild/base/run.json`、`channel.s4p` | 进行中 |
| 参数扫描工作流 | `config/workflows.json` 的 `w12_param_channel` + `tools/workflows/run_param_channel.py` | `runs/param_channel_sweep.json` | PASS（已注册） |
| 审计覆盖 | 新增 "parametric model" 检查 | `runs/system_audit.json`（193 项全绿） | PASS |
| **差分转单端（diff-se）端口方案** | 待实现（R88） | 4 端口 s4p + SCD21/单端 S11 | OPEN |
| 扫描结果可视化 | 待做（按变体画 Zdiff / SCD21） | `results/fig_param_*.svg` | OPEN |
| **分级口径**：S1 = 基线参数化建模（直线差分/单端，已完成）；S2 = 真实参数建模（连接器段 + 路径/拐点） | 见 `PARAM_MODELING.md` §8 | `evidence/lane_*_params.json` 已提取 8 条 lane 的真实参数（均单段直线、每 net 2 个连接器过孔） | S1 PASS / **S2 OPEN（R90）** |

## 12. 日志体系验收（长期目标：日志收敛，2026-12-13）

| 项 | 判据 | 证据 | 结果 |
|---|---|---|---|
| 规范存在 | `LOG_CONVENTIONS.md` 五类日志字段齐全（运行/轮次/尝试/介入/决策），头部 5 键 | `docs/dsp_sim/LOG_CONVENTIONS.md` | ✅ |
| 运行日志 | W12 每个变体产出 `runs/<run_id>/manifest.json`（14 字段，含 env/工件 sha256）+ `logs/{build,solve,score}.log` | `projects/Diff_Via_Sim/runs/hfss_paramchannel_logdemo_diffdiff_20261213_091930/` | ✅ |
| 轮次报告 | 新报告符合 `REPORT_TEMPLATE.md`；旧 130 份祖父级豁免并全部索引化 | `docs/dsp_sim/ROUND_INDEX.md`（130 份 / 42 轮） | ✅（历史 ⚠️ 豁免） |
| 尝试日志 | 6 列齐全 + "别再做"清单，逐条带证据 | `docs/dsp_sim/PARAM_ATTEMPT_LOG.md` | ✅ |
| 人工介入 | `intervention_id/level/action/reason/reproducibility_impact`，本次会话 6 条 | `docs/dsp_sim/MANUAL_INTERVENTION_LOG.md` | ✅ |
| 环境日志 | `env_snapshot.json` 8 字段 + 新鲜度 ≤90 天 | `docs/dsp_sim/ENV_LOG.md`、`runs/env_snapshot.json` | ✅（AEDT 2026.1.0.1 / pyaedt 1.10.0） |
| 历史记录可用 | 162 份旧运行记录不改原文，由 `runs/legacy_index.json` 提供规范化字段（schema/kind/status/generated_at/sha256） | `runs/legacy_index.json` | ✅ |
| 门禁 | W13 日志规范门接进 `check_all.py`；审计 REQUIRED_DOCS 覆盖日志文档 | `runs/log_conventions.json`、`runs/system_audit.json` | ✅ |

**可复跑**：

```powershell
python tools/workflows/log_env_snapshot.py          # 环境快照
python tools/workflows/build_evidence_index.py      # 证据索引 + 历史记录边车索引
python tools/workflows/build_round_index.py         # 轮次索引
python tools/workflows/check_log_conventions.py --json projects/dsp_cpwg_baseline/runs/log_conventions.json
python tools/workflows/check_all.py --no-smoke      # W0 -> W13 -> W7
```
