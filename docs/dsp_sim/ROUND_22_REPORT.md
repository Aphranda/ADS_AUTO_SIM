# ROUND 22 汇报（按 `docs/REPORT_TEMPLATE.md`）

Status: Draft v1.0
Domain: DSP_SIM
Canonical: `docs/dsp_sim/ROUND_22_REPORT.md`
Related: `ROUND_21_REPORT.md`、`src/simads/hfss/layout_ops.py`
Date: 2026-12-12

---

## 0. 上轮“下一步”复议

| 上轮推荐 | 前提变化 | 结论 | 处置 |
|---|---|---|---|
| R24：让 `delta_s` 真正生效 | 无 | 采纳 | 已修 |
| R25：2 s 判失败 | 无 | 采纳 | 已修 |
| R23：断言端口参考为单条 `L2_GND` | 无 | 采纳 | 已修并验证（4/4） |

## 1. 目标与范围

- 目标：修掉审核指出的三个包装层缺陷，并用一次真跑验证端口参考。
- 不做：不重跑候选、不碰 E 盘数据。

## 2. 做了什么

| 项 | 修改 | 验证 |
|---|---|---|
| R24 | `add_setup_sweep` 使用传入的 `delta_s`（此前硬编码 0.02，W2 校验的是没生效的参数） | 代码已改 |
| R25 | `solve` 只在 `solve_s ≥ 30` 时才算成功；2 s 一律 `suspect_short` | 代码已改 |
| R23 | `add_pin_ports` 读回端口 `Reference`；若指向 TOP 或多于 1 条引用，改写为 `L2_GND:GND:gnd_l2` 并复验 | ✅ **4/4 端口均为 `L2_GND:GND:gnd_l2`** |

## 3. 结论与证据

| 结论 | 证据 |
|---|---|
| 端口参考已被强制为单条 L2_GND（审核 R1 的根治手段生效） | `runs/portref_005459.json` 的 `ports[].reference` 全为 `L2_GND:GND:gnd_l2` |
| 该次运行在 `status=built` 后挂起，AEDT 空闲 11 s CPU、20 分钟无进展 | 同上文件（无 solve_s/s4p）+ 进程观测 |

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 端口参考 | 4/4 = `L2_GND:GND:gnd_l2` | ✅ |
| 求解 | 完成并导出 | ❌ 挂起（R26） |
| 体系自检 | W7 | ✅（上轮 64 项） |

## 5. 偏差与残余

| # | 残余 | 状态 | 复验判据 |
|---|---|---|---|
| **R26** | 20 mm 差分模型在 `status=built` 后挂起（AEDT 空闲、无 CPU），求解不返回 | **新** | 同一模型 solve 在 ≤ 10 min 内返回 |
| R19/R21/R16/R15 | 同前 | OPEN | — |
| R24/R25/R23 | 包装层缺陷 | ✅ 关闭 | — |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 代码 | `src/simads/hfss/layout_ops.py`（delta_s / solve 判据 / 端口参考） |
| 证据 | `runs/portref_005459.json`（4/4 参考正确、无 solve） |

## 7. 下一步

1. R26：给 `solve` 加**总时长上限**（例如 `SIMADS_SOLVE_TIMEOUT_S`，默认 900 s），超时就杀掉 AEDT 并把 run 记为 `solve_timeout`——挂起不能再靠人肉发现。
2. 用 2 mm 或 10 mm 小模型确认“求解可完成”，再回到 20/50 mm。
3. 端口参考断言通过后，再做一次 50 mm 全链路（冒烟 + W2）。

## 8. 收口清单

- ☑ 三个包装层缺陷已修，端口参考有 4/4 证据
- ☑ 挂起如实记录（R26），未掩饰
- ☑ 下一步给出“总时长上限”这一结构性修复
