# ROUND 19 汇报（按 `docs/REPORT_TEMPLATE.md`）

Status: Draft v1.0
Domain: DSP_SIM
Canonical: `docs/dsp_sim/ROUND_19_REPORT.md`
Related: `ROUND_18_REPORT.md`、`tools/analyze_two_line.py`、
Date: 2026-12-12

---

## 0. 上轮“下一步”复议

| 上轮推荐 | 前提变化 | 结论 | 处置 |
|---|---|---|---|
| 端口改造（pin → 波端口/对称端口） | 带参考地的 edge port 创建失败（gRPC `GetAllPortsList`） | 受阻 | 先做“双长度提取”，把端口损耗与线损耗分离 |

## 1. 目标与范围

- 目标：① 记录端口类型（R20 前半）；② 用双长度法把线损耗从端口损耗里分离出来。
- 不做：不重跑 67 GHz、不改几何。

## 2. 做了什么

| 项 | 动作 | 产物 | 结果 |
|---|---|---|---|
| 端口类型 | CLI 增加 `--port-type pin\|edge`，run 证据记录 `port_type` | `tools/hfss/run_baseline_auto.py` | ✅（R20 前半） |
| edge port | 给 `create_edge_port` 加 `reference_primitive` 后建 4 端口 | — | ❌ `GetAllPortsList` gRPC 失败 |
| 双长度法 | 2 mm 与 50 mm 两条线联立，扣除端口项 | `tools/analyze_two_line.py`、`results/two_line.json` | ✅ |

## 3. 双长度提取结果（2 mm vs 50 mm）

| f (GHz) | S21(2mm) | S21(50mm) | α (dB/mm) | 每端口损耗 | 50 mm 线损 |
|---|---|---|---|---|---|
| 0.05 | 0.00 | −0.03 | 0.0006 | 0.00 | 0.03 |
| 5.03 | −0.03 | −1.04 | 0.0212 | −0.02 | 1.06 |
| 10.00 | −0.05 | −1.31 | **0.0263** | **0.00** | **1.31** |

**结论一**：10 GHz 下每端口损耗 ≈ 0.0 dB，线损耗 1.31 dB / 50 mm（α = 0.0263 dB/mm）。
**结论二**：按 Df 0.003 + 光滑铜估算，50 mm 应为 0.7–0.8 dB；实测 1.31 dB 约高 1.7 倍 →
模型损耗被高估（端口/数值），**绝对损耗结论仍不可引用**（R19 未关闭）。
**结论三**：功率守恒缺口（10 GHz 仅 0.76）不能由端口损耗解释，说明能量进入了未建模的模式或数值耗散——这是当前模型的硬伤。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 方法门 | 双长度法可复跑、结果自洽 | ✅ |
| 物理门 | 损耗在合理范围（0.7–0.9 dB/50mm @10GHz） | ❌ 1.31 dB，偏高 |
| 证据门 | run + s4p + 分析 JSON | ✅ |

## 5. 偏差与残余

| # | 残余 | 状态 | 复验判据 |
|---|---|---|---|
| R19 | pin port 不守恒，损耗结论不可用 | OPEN（已量化） | 换端口后 10 GHz 功率和 ≥0.95 且 α 落在 0.014–0.018 dB/mm |
| R20 | 端口类型已记录，但仍缺“fmax>30 且 pin → FAIL”的机读检查 | OPEN | W2 拒绝该组合 |
| R21 | 带参考地的 edge port 创建触发 gRPC `GetAllPortsList` | **新** | 四个 edge port 全部创建成功 |
| R16/R18/R15 | 同前 | OPEN | — |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 工具 | `tools/analyze_two_line.py`、`tools/hfss/run_baseline_auto.py`（`--port-type`） |
| 分析 | `results/two_line.json` |
| 证据 | `runs/diff_edge.json`（edge port 失败记录） |

## 7. 下一步

1. R21：绕开 `port_list` 查询，用 `oEditor.GetAllPortsList` 之外的手段确认 edge port 是否创建（例如直接读设计里的 excitation 列表）。
2. R20：把端口-频段约束做成 W2 的机读检查。
3. 只有在 R19 解决后，才恢复 roughness/Df 的讨论（R16）。

## 8. 收口清单

- ☑ 双长度法可复跑并给出数值
- ☑ 明确“绝对损耗仍不可引用”，未拔高结论
- ☑ 新残余 R21 有复验判据
- ☑ 提交范围清晰
