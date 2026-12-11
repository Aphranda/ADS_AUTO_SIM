# ROUND 16 汇报（按 `docs/REPORT_TEMPLATE.md`）

Status: Draft v1.0
Domain: DSP_SIM
Canonical: `docs/dsp_sim/ROUND_16_REPORT.md`
Related: `ROUND_15_REPORT.md`、`docs/dsp_sim/PARAM_EXTRACTION.md`
Date: 2026-12-12

---

## 0. 上轮“下一步”复议

| 上轮推荐 | 前提变化 | 结论 | 处置 |
|---|---|---|---|
| E: 恢复后跑参数化提取（R15） | E: **仍未恢复** | 阻塞 | 转为做 R16（高频损耗） |
| >40 GHz 引入 roughness/Df（R16） | 无 | 采纳 | 本轮尝试，**未成功**，如实记录 |

## 1. 目标与范围

- 目标：给 67 GHz 模型加入铜箔粗糙度，评估 SDD11/SDD21 的高频退化。
- 不做：不动参数化提取（数据盘阻塞）。

## 2. 做了什么

| 项 | 动作 | 结果 |
|---|---|---|
| 方案 A | 用**等效电导率**模拟粗糙度（Hammerstad：σ_eff = 5.8e7 / K²，K≈1.85 → 3.14e7 S/m） | ❌ 失败 |
| schema | 给 stackup 增加 `conductivity` 字段（dataclass + loader + 材料创建） | ✅ 代码已改，但材料创建在 3D Layout 里返回 None |
| 实验配置 | `TU933P_2L_TOP_rough.json`（CU_HVLP2_ROUGH，σ=3.14e7） | ❌ 已删除，避免留下坏配置 |
| 门禁 | W0 契约、W7 自检 | ✅ 均 PASS（W7 58 项 0 失败） |

## 3. 失败详情（可复现）

三次尝试，错误一致：`'NoneType' object has no attribute 'name'`

| 尝试 | 改动 | 结果 |
|---|---|---|
| 1 | 只创建 `{\"conductivity\": σ}` 的导体材料 | ❌ add_material 返回 None |
| 2 | 补 `permittivity: 1.0` + 已存在则回写 | ❌ 同错 |
| 3 | 修正 `ensure_stackup_materials` 里的 early-continue（导体分支之前被跳过） | ❌ 同错 |

**判断**：3D Layout 的材料创建路径对「自定义导体材料 + 层材料替换」不友好——`add_material` 在有自定义 properties 时返回 None，而 `reset_stackup_from_config` 随后按名字取材料，拿到 None 就抛错。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 契约门 | W0 PASS（删除实验配置后） | ✅ |
| 体系自检 | W7 PASS（58 项） | ✅ |
| 物理门 | 粗糙度模型可用 | ❌ 未达成（R16 保持 OPEN） |

## 5. 偏差与残余

**偏差**

| # | 原计划 | 实际 | 影响 |
|---|---|---|---|
| D1 | 本轮给出 roughness 对 SDD21 的影响 | 未给出 | R16 推迟，改用另一条技术路线 |

**残余**

| # | 残余 | 状态 | 复验判据 |
|---|---|---|---|
| R16 | >40 GHz SDD11/SDD21 未过门；粗糙度未建模 | OPEN | 用 HFSS 表面粗糙度模型（非等效电导率）重跑 67 GHz，SDD21 变化可解释 |
| R15 | 板卡 `.aedb` 不可读 | OPEN | 8 对 `status=ok` |
| R18 | 自定义导体材料在 3D Layout 里创建失败 | **新** | `add_material` 返回非 None 或被明确拒绝 |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 代码 | `src/simads/config/stackups.py`（conductivity 字段）、`src/simads/hfss/stackup.py`（导体材料分支） |
| 门禁证据 | `runs/contracts.json`、`runs/system_audit.json` |
| 清理 | 删除 `config/stackups/TU933P_2L_TOP_rough.json`（未验证的实验配置不入库） |

## 7. 下一步

1. R16 换路线：在 HFSS 里用 **表面粗糙度模型**（Groisse/Huray，0.8 µm RMS）而不是等效电导率；若 pyaedt 无接口，用 GUI 设一次并记录成技能卡。
2. R15：E 恢复后跑参数化提取。
3. 把“实验配置不入库”写成规则：未验证的 config 只能放 `.simads/experiments/`。

## 8. 收口清单

- ☑ 失败如实记录（含三次尝试与错误）
- ☑ 未验证的实验配置已删除
- ☑ 门禁（W0/W7）仍 PASS
- ☑ 新残余 R18 有复验判据
