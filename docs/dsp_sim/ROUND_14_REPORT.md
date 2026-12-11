# ROUND 14 汇报（按 `docs/REPORT_TEMPLATE.md`）

Status: Draft v1.0
Domain: DSP_SIM
Canonical: `docs/dsp_sim/ROUND_14_REPORT.md`
Related: `ROUND_13_REPORT.md`、`docs/WORKFLOWS.md`、`docs/REPORT_TEMPLATE.md`
Date: 2026-12-12

---

## 0. 上轮“下一步”复议

| 上轮推荐 | 前提变化 | 结论 | 处置 |
|---|---|---|---|
| 等 E: 恢复后跑参数化提取 | E: **仍未恢复**（`Test-Path E:\` = False） | 阻塞不变 | 改做不依赖板卡数据的体系补全：证据与验收（W6） |

## 1. 目标与范围

- 目标：把“结论必须有证据”从口号变成可执行的收口动作（六体系最后一块：证据与验收）。
- 不做：不碰板卡数据（不可读）、不跑新仿真。

## 2. 做了什么

| 项 | 动作 | 产物 | 结果 |
|---|---|---|---|
| W6（新增） | `tools/workflows/make_receipt.py`：从 run / s4p / score 生成收口凭证 | `project/../receipts/<candidate>.receipt.json` | ✅ |
| 门禁 | W6 注册进 `config/workflows.json`（0.4.0），机读 check：`receipt.verdict == PASS` | `config/workflows.json` | ✅ |
| 首个真实凭证 | 67 GHz / 8.5 mil 结果 | `receipts/diff_67g_w8p5.receipt.json` | ✅ PASS |
| 负向验证 | 故意给不存在的 s4p | — | ✅ FAIL，exit 4 |

## 3. 结论与证据

**凭证检查了 13 项**：run 存在性、status=solved、solve ≥ 30 s、`delta_s` 已设且 ≤ 0.005、端口数=4、s4p 存在且 >1000 B、score 存在且与 s4p 对得上、复核人具名。

| 结论 | 证据 |
|---|---|
| 67 GHz 结果满足全部证据要求 | `receipts/diff_67g_w8p5.receipt.json`（verdict PASS，含 sha256） |
| 缺证据必判失败 | 负向用例：verdict FAIL、exit 4 |
| 凭证带 sha256，可防“证据被换” | receipt 的 `sha256` 字段（run/s4p/score 三个文件） |

**注意**：凭证 PASS 表示**证据链完整**，不代表**指标过门**。67 GHz 的 score 自身 `verdict=FAIL`（G4 未过），receipt 里用 `score_verdict` 与 `gates` 两个字段保留了这个事实，避免“凭证绿=结论好”的误读。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 证据门 | receipt 13 项全过 | ✅ |
| 负向门 | 缺文件判 FAIL | ✅ |
| 一致性门 | receipt.sha256 与文件实际哈希一致 | ✅ |

## 5. 残余

| # | 残余 | 状态 | 复验判据 | 归属 |
|---|---|---|---|---|
| R15 | 板卡 `.aedb` 不可读（E: 掉盘），参数化提取阻塞 | OPEN | 8 对 `status=ok` | 环境 |
| R16 | >40 GHz SDD11/SDD21 未过门 | OPEN | 加 roughness/Df 后重评 | 物理/材料 |
| R17 | 候选结果（8.5/9.0/10）尚未生成 receipt | OPEN | 三个 receipt 均 PASS | 流程 |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 工具 | `tools/workflows/make_receipt.py` |
| 门禁 | `config/workflows.json`（w6_receipt）、`run_workflow.py`（reviewer 默认值） |
| 凭证 | `projects/dsp_cpwg_baseline/receipts/diff_67g_w8p5.receipt.json` |

## 7. 下一步

1. 给三个候选（8.5/9.0/10 mil）补 receipt，把 R17 关掉。
2. E: 恢复后跑参数化提取（R15）。
3. 高频段引入 roughness/Df 后重评（R16）。

## 8. 收口清单

- ☑ 收口动作可执行、有正反用例
- ☑ 凭证与指标判定分离，避免误读
- ☑ 阻塞项写明解除条件
- ☑ 提交范围清晰
