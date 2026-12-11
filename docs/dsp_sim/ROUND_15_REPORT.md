# ROUND 15 汇报（按 `docs/REPORT_TEMPLATE.md`）

Status: Draft v1.0
Domain: ADS_AUTO_SIM（体系）
Canonical: `docs/dsp_sim/ROUND_15_REPORT.md`
Related: `ROUND_14_REPORT.md`、`docs/WORKFLOWS.md`、`docs/dsp_sim/PROJECT_SYSTEM.md`
Date: 2026-12-12

---

## 0. 上轮“下一步”复议

| 上轮推荐 | 前提变化 | 结论 | 处置 |
|---|---|---|---|
| 给三个候选补 receipt（R17） | 无 | 采纳 | 已完成，三个 receipt 全 PASS |
| E: 恢复后跑参数化提取 | E: **仍未恢复** | 阻塞不变 | — |
| 额外 | 收口后没有“体系自身是否完整”的检查 | 新增 | 本轮做 W7 体系自检 |

## 1. 目标与范围

- 目标：补齐候选 receipt（R17）；给六体系本身加一个可复跑的自检。
- 不做：不跑仿真（E 盘阻塞 + 本轮是体系收口）。

## 2. 做了什么

| 项 | 动作 | 产物 | 结果 |
|---|---|---|---|
| R17 | 三个候选各生成 receipt | `receipts/{w8.5,w9,w10}_s10.5.receipt.json` | ✅ 全 PASS |
| W7（新增） | `tools/workflows/audit_system.py`：六体系自检 | `runs/system_audit.json` | ✅ 55 项 0 失败 |
| 门禁 | W7 注册进 `config/workflows.json`（0.5.0） | — | ✅ |

## 3. W7 检查内容（55 项）

| 体系 | 检查数 | 内容 |
|---|---|---|
| docs | 21 | 6 份核心文档存在；每份 ROUND 报告含六段骨架 |
| skills | 4 | 4 张技能卡存在 |
| workflows | 13 | 每个工作流的入口脚本存在、且声明了机读 checks |
| evidence | 17 | 每个 receipt 的 verdict=PASS，且 sha256 与文件**一致** |

### 3.1 本轮真正抓到一个 bug

W7 第一次运行就报 6 项 FAIL（`w8.5`/`w9` 的 sha256 不匹配）。排查发现：**receipt 只用文件名做哈希键**（`run.json`/`sparams.s4p`/`score.json`），而三个候选的文件名完全相同，审计按名字 glob 会取到别的候选的文件。

**修复**：receipt 改为**仓库相对路径**做哈希键；审计优先按路径解析。重跑后 17/17 通过。

这正是“体系自检”的价值——凭证本身有歧义，靠人看是发现不了的。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 体系自检 | W7 = PASS（55 项） | ✅ |
| 凭证 | 4 个 receipt 全 PASS，sha256 一致 | ✅ |
| 负向 | 上一轮已验证：缺证据 → FAIL | ✅ |

## 5. 偏差与残余

| # | 残余 | 状态 | 复验判据 |
|---|---|---|---|
| R15 | 板卡 `.aedb` 不可读，参数化提取阻塞 | OPEN | 8 对 `status=ok` |
| R16 | >40 GHz SDD11/SDD21 未过门 | OPEN | 加 roughness/Df 后重评 |
| R17 | 候选 receipt 缺失 | ✅ 关闭 | 4 个 receipt PASS |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 自检 | `tools/workflows/audit_system.py`、`config/workflows.json`（W7） |
| 凭证 | `receipts/*.receipt.json`（4 个） |
| 证据 | `runs/system_audit.json` |

## 7. 下一步

1. E: 恢复后跑参数化提取（R15）。
2. >40 GHz 的 SDD11/SDD21（R16）：改用 HFSS 表面粗糙度模型，不再走等效电导率。
3. 保持 W7 每轮跑一次，防止体系漂移。

## 8. 收口清单

- ☑ R17 关闭
- ☑ 六体系有可复跑自检（W7）
- ☑ 自检抓到并修复了凭证歧义
- ☑ 残余有归属
