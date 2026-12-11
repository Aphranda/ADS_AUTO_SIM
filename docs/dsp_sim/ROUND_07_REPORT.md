# ROUND 07 汇报（按 `docs/REPORT_TEMPLATE.md`）

Status: Draft v1.0
Domain: DSP_SIM
Canonical: `docs/dsp_sim/ROUND_07_REPORT.md`
Related: `ROUND_06_REPORT.md`、`docs/REFACTOR_PLAN.md`、`docs/WORKFLOWS.md`
Date: 2026-12-12

---

## 0. 上轮“下一步”复议

| 上轮推荐 | 前提变化 | 结论 | 处置 |
|---|---|---|---|
| 换对称差分端口降 SDD11 | 否 | 推迟 | 本轮先做用户点名的“重复代码收敛”（B1），端口改造下一轮 |

## 1. 目标与范围

- 目标：完成 `REFACTOR_PLAN` 的 B1 —— 把两个正式脚本迁到 `layout_ops`，消除同一操作的重复实现。
- 不做：不改端口形状、不重跑候选。

## 2. 做了什么

| 项 | 动作 | 产物 | 结果 |
|---|---|---|---|
| B1 | `run_baseline_auto.py` 重写为薄 CLI（会话/叠层/走线/端口/setup/solve/export 全部经 `layout_ops`） | 176 → **133 行** | ✅ |
| B1 | `smoke_hfss3dlayout.py` 同上 | 183 → **136 行** | ✅ |
| 去重 | `layout_ops` 统一 solve/export 判定（`suspect_short`、`stable_export_touchstone`、重试） | `src/simads/hfss/layout_ops.py` | ✅ |
| 回归 | 冒烟门 | `runs/smoke.json` | ✅ PASS（solve 58.8 s，export 2310 B） |
| 验证 | 薄 CLI 建模型（10 mm，skip-solve） | `runs/refactor_probe.json` | ✅ built，2 端口 |

## 3. 结论与证据

| 结论 | 数值 | 证据 |
|---|---|---|
| 两个正式脚本内不再有重复的 setup/export/stackup 调用 | 0 | `Select-String` 计数，见 REFACTOR_PLAN §6 |
| 脚本长度符合“薄 CLI ≤150 行”规则 | 133 / 136 | 同上 |
| 重构无功能回归 | 冒烟 PASS | `runs/smoke.json` |

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 工具门 | 冒烟 PASS | ✅ |
| 输入门 | W0 契约 PASS | ✅（上轮） |
| 数值门 | smoke solve 58.8 s（>30 s） | ✅ |
| 证据门 | run + smoke.json | ✅ |

## 5. 残余

| # | 残余 | 状态 | 复验判据 |
|---|---|---|---|
| R11 | pin port 竖直结构，SDD11 最差 −19.6 dB（10 mil） | OPEN | 换端口后 ≤ −25 dB |
| R12 | 只到 10 GHz（候选）/20 GHz（单点） | OPEN | 67 GHz |
| B2/B3 | 19 个 probe/try/inspect 脚本未归 attic；32 处裸 `Hf3dLayout(` 仍在历史脚本里 | OPEN | `tools/hfss/` 顶层只剩薄 CLI |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 代码 | `tools/hfss/run_baseline_auto.py`、`tools/hfss/smoke_hfss3dlayout.py`、`src/simads/hfss/layout_ops.py` |
| 文档 | `docs/REFACTOR_PLAN.md` §6、本文件 |
| 证据 | `runs/smoke.json`、`runs/refactor_probe.json` |

## 7. 下一步

1. B2：把 19 个 `probe_*`/`try_*`/`inspect_*` 移到 `tools/hfss/attic/`，并在 WORKFLOWS 里注明“不进工作流路径”。
2. 端口改造（R11）：pin port → 对称差分端口，目标 SDD11 ≤ −25 dB。
3. 用改造后的端口复核 8.5 mil 的 100 Ω。

## 8. 收口清单

- ☑ 重构有回归证据（冒烟 PASS）
- ☑ 重复代码计数前后可查
- ☑ 残余有归属与复验判据
- ☑ 提交范围清晰
