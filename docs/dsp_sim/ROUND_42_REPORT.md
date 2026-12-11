# ROUND 42 汇报（按 `docs/REPORT_TEMPLATE.md`）

Status: Draft v1.0
Domain: ADS_AUTO_SIM（体系）
Canonical: `docs/dsp_sim/ROUND_42_REPORT.md`
Related: `ROUND_41_REPORT.md`、`docs/WORKFLOWS.md`
Date: 2026-12-12

---

## 0. 上轮“下一步”复议

| 上轮推荐 | 前提变化 | 结论 | 处置 |
|---|---|---|---|
| 把 `check_all.py` 写进 WORKFLOWS §0 | 无 | 采纳 | 已完成，并补了“新项目接入五步” |

## 1. 目标与范围

- 目标：让“每轮收口”和“接入新项目”两件事都有书面入口，不靠记忆。
- 不做：不跑仿真。

## 2. 做了什么

| 项 | 内容 |
|---|---|
| §0 每轮收口命令 | `check_all.py`（全量 ~75 s）与 `--no-smoke`（~2 s），失败即停并写 `runs/check_all.json` |
| §0b 新项目接入五步 | 叠层 → 项目配置 → 评分 profile → W2/W3/W6 → 证据索引 + 收口 |

## 3. 证据

```powershell
python tools/workflows/check_all.py
# OK  w0_contracts   PASS (0.1 s)
# OK  w1_smoke       PASS (71.8 s)
# OK  w7_system_audit PASS (1.1 s)
```

W7 体系自检 **86 项 0 失败**。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 文档入口 | 收口命令与新项目步骤都在 WORKFLOWS | ✅ |
| 可执行 | 命令已实跑通过 | ✅ |
| 一致性 | W7 仍 PASS | ✅ |

## 5. 偏差与残余

| # | 残余 | 状态 | 复验判据 |
|---|---|---|---|
| W5 板卡导入 | 数据丢失（R15），工作流未实跑 | OPEN | 有 .aedb 后 W5 PASS |
| R31/R32 | 短线去嵌 | OPEN（降级） | 时域拟合误差 <1 Ω |
| R29/R30 | 弯折几何 | OPEN | se_s11 ≤ −10 dB |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 文档 | `docs/WORKFLOWS.md` §0 / §0b |
| 报告 | 本文件 |

## 7. 下一步

1. 做一次**体系验收**：按六体系逐项核对“有文件、有命令、有证据、有门禁”，把结果写成 `docs/dsp_sim/ACCEPTANCE.md`。
2. 若验收通过，把目标标记完成；剩余 OPEN 项（R31/R32/R29/R30/R15/W5）转入后续独立任务。

## 8. 收口清单

- ☑ 收口命令与新项目步骤有书面入口
- ☑ 命令实跑通过
- ☑ 下一步是体系验收（收口整个目标）
