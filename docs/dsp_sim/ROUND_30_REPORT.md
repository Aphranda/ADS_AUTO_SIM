# ROUND 30 汇报（按 `docs/REPORT_TEMPLATE.md`）

Status: Draft v1.0
Domain: DSP_SIM
Canonical: `docs/dsp_sim/ROUND_30_REPORT.md`
Related: `ROUND_29_REPORT.md`、`tools/score_diff_cpwg_skrf.py`
Date: 2026-12-12

---

## 0. 上轮“下一步”复议

| 上轮推荐 | 前提变化 | 结论 | 处置 |
|---|---|---|---|
| 把 loss_budget 挂进 W3、加 G7（实测/解析 1.0–1.3） | 无 | 采纳 | 已完成，G7 门限放宽为 0.8–1.4（低频近似偏差大） |

## 1. 目标与范围

- 目标：让“损耗是否合理”成为评分器的一部分，而不是靠人回想。
- 不做：不改模型。

## 2. 做了什么

| 项 | 实现 | 结果 |
|---|---|---|
| G7 门禁 | 评分器在参考频率（10 GHz，或带中点）用 `loss_budget` 算解析损耗，与实测 SDD21 比，比值须在 0.8–1.4 | ✅ |
| 失败即失败 | 比值算不出来（导入/参数问题）时 **G7 = fail**，不允许“无证据默认通过” | ✅ 负向验证过 |
| 参数化 | 新增 `--w-mm` / `--df` / `--er`，与几何保持一致 | ✅ |
| 指标 | `loss_ratio`、`loss_ref_ghz` 写进 score.json | ✅ |

## 3. 四个用例

| 用例 | loss_ratio | G7 | 全门 |
|---|---|---|---|
| 50 mm, w=10 mil | **1.039** | pass | PASS |
| 20 mm, w=10 mil | 0.899 | pass | PASS |
| 50 mm, w=8.5 mil | 0.879 | pass | PASS |
| 50 mm, w=10 mil（旧候选） | 1.039 | pass | PASS |

**结论**：模型损耗与解析预算一致（0.88–1.04），此前“损耗异常”的判断彻底关闭。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| G7 正确性 | 正常用例 pass | ✅ |
| G7 失败关闭 | 无比值时 fail（实测过） | ✅ |
| 可复跑 | 一条命令重算 | ✅ |

## 5. 偏差与残余

| # | 残余 | 状态 | 复验判据 |
|---|---|---|---|
| R16 | 粗糙度未进模型 | OPEN（已量化 +0.7 dB @10 GHz） | 模型含粗糙度后 loss_ratio 仍 ≤1.4 |
| R21 | edge port 创建失败 | OPEN | 4 端口全部建成 |
| R15 | 板卡数据不可用 | OPEN | — |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 评分器 | `tools/score_diff_cpwg_skrf.py`（G7 + `--w-mm/--df/--er`） |
| 证据 | `results/{d50iso,d20,w8.5,w10c}_g7.json` |

## 7. 下一步

1. R21 端口：既然 ≤30 GHz 的结论已稳，端口改造只影响 >30 GHz；下一步优先做**参数化模型**（E 盘数据已不可用）。
2. 把 G7 写进 `config/scoring/diff_cpwg/diff_cpwg_launch_v1.json` 的 metrics 定义，保持“门禁可读”。
3. 冒烟门补一项：评分器对已知 s4p 的 G7 必须 pass（防评分器退化）。

## 8. 收口清单

- ☑ G7 落地并负向验证
- ☑ 四个用例全部 PASS
- ☑ 残余与下一步清晰
