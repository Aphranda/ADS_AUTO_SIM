# ROUND 31 汇报（按 `docs/REPORT_TEMPLATE.md`）

Status: Draft v1.0
Domain: ADS_AUTO_SIM（体系）
Canonical: `docs/dsp_sim/ROUND_31_REPORT.md`
Related: `ROUND_30_REPORT.md`、`tools/workflows/audit_system.py`
Date: 2026-12-12

---

## 0. 上轮“下一步”复议

| 上轮推荐 | 前提变化 | 结论 | 处置 |
|---|---|---|---|
| 把 G6/G7 写进 scoring profile | 无 | 采纳 | 已写入 metrics 定义（可读、可配置） |
| 给冒烟门加“评分器 G7 自检” | 冒烟门要启 AEDT，成本高 | 修改 | 放进 **W7 体系自检**（不启 AEDT，30 秒内完成） |

## 1. 目标与范围

- 目标：让“评分器本身”也受门禁保护，防止它悄悄退化。
- 不做：不跑仿真。

## 2. 做了什么

| 项 | 实现 | 结果 |
|---|---|---|
| 门禁可读化 | `config/scoring/diff_cpwg/diff_cpwg_launch_v1.json` 增加 `power_sum_max`（≤1.02）与 `loss_ratio`（0.8–1.4） | ✅ |
| 评分器自检 | W7 审计用参考 s4p 跑一遍评分器，要求 `gates.G7 == pass` 且记录比值 | ✅ |

## 3. 自检结果

```
system    : evidence
check     : scorer G7 self-test
ok        : True
detail    : G7=pass ratio=1.039
```

W7 总数从 73 项增到 **74 项，0 失败**。

**这条检查的意义**：如果哪天有人改坏了混合模公式、或者 `loss_budget` 失效，审计会立刻红——不再依赖"跑一次仿真看结果对不对"。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 门禁可配置 | G6/G7 在 profile 里可读 | ✅ |
| 评分器自检 | 参考 s4p 的 G7 pass | ✅ |
| 体系自检 | W7 74 项 0 失败 | ✅ |

## 5. 偏差与残余

| # | 残余 | 状态 | 复验判据 |
|---|---|---|---|
| R16 | 粗糙度未进模型 | OPEN（+0.7 dB 已量化） | 含粗糙度后 loss_ratio ≤1.4 |
| R21 | edge port 创建失败 | OPEN | 4 端口全部建成 |
| R15 | 板卡数据不可用 | OPEN | — |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 配置 | `config/scoring/diff_cpwg/diff_cpwg_launch_v1.json` |
| 自检 | `tools/workflows/audit_system.py`（scorer G7 self-test） |
| 证据 | `runs/system_audit.json`、`runs/scorer_selftest.json` |

## 7. 下一步

1. 参数化模型收尾：E 盘数据不可用，改为**从参数表驱动**（w/gap/长度/弯折）而不是从板卡提取；先把 `run_param_pair.py` 跑通一次并出 Zdiff。
2. R21 端口问题只影响 >30 GHz，优先级下调。
3. 把“评分器自检”也接进冒烟门（启 AEDT 的那套），做到两条路径都有保护。

## 8. 收口清单

- ☑ G6/G7 进了 profile
- ☑ 评分器自检进 W7（不依赖 AEDT）
- ☑ 体系自检 74 项 0 失败
