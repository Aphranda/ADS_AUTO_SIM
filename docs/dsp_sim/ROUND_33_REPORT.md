# ROUND 33 汇报（按 `docs/REPORT_TEMPLATE.md`）

Status: Draft v1.0
Domain: DSP_SIM
Canonical: `docs/dsp_sim/ROUND_33_REPORT.md`
Related: `ROUND_32_REPORT.md`、`tools/hfss/run_param_pair.py`
Date: 2026-12-12

---

## 0. 上轮“下一步”复议

| 上轮推荐 | 前提变化（本轮证据） | 结论 | 处置 |
|---|---|---|---|
| R29：先查端口坐标，再修拐角连通 | 延长矩形后仍失效（se_s11 −4.2 dB） | 部分完成 | 找到根因：矩形法无法做斜接拐角 |

## 1. 目标与范围

- 目标：让 L 形弯折模型自洽（se_s11 ≤ −10 dB）。
- 不做：不改求解/评分。

## 2. 做了什么

| 项 | 动作 | 结果 |
|---|---|---|
| 尝试 1 | 内段端点各延长 `offset + w/2`，让两段在拐角重叠 | ❌ Zdiff 18.35 Ω、se_s11 −4.17 dB |
| 查 API | 3D Layout 的 pyaedt 建模接口有哪些 | **只有矩形**：`Hfss3dLayout.create_polygon` 不存在，`Geometries3DLayout` 只有 `create_clearance_on_component` |

## 3. 根因

90° 拐弯时，两条走线的偏移方向变了：水平段偏移在 y，垂直段偏移在 x。两段的端点是**对角错位**，靠"沿段方向延长"补不上这个斜口——必须用**斜接（miter）多边形**连接。

而 pyaedt 的 3D Layout 建模只有 `create_rectangle`，**画不了多边形** → 用矩形拼拐角必然留缝或自交。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 自洽 | se_s11 ≤ −10 dB | ❌ −4.17 dB |
| 结论可用 | Zdiff 80–120 Ω | ❌ 18.35 Ω |
| 失败可见 | G7 判 FAIL | ✅ 伪结果被拦下 |

## 5. 偏差与残余

| # | 残余 | 状态 | 复验判据 |
|---|---|---|---|
| R29 | 弯折几何无法用矩形拼出 | **根因已定位** | 用 EDB 多边形重建后 se_s11 ≤ −10 dB |
| R30 | pyaedt 3D Layout 无多边形接口 | **新** | 改走 `pyedb` 的 `edb.modeler` 建多边形，再在 AEDT 里求解 |
| R21/R16/R15 | 同前 | OPEN | — |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 工具 | `tools/hfss/run_param_pair.py`（延长逻辑，保留但不足以解决） |
| 失败证据 | `runs/ppL2_*.json`、`results/ppL2_score.json`（Zdiff 18.35 Ω、G7 fail） |

## 7. 下一步

1. **R30/R29**：改用 EDB 建几何——`edb.modeler.create_polygon(...)` 画两条带斜接的走线，再 `Hfss3dLayout` 打开求解。这与仓库已有的 `simads.hfss` 管线（EDB 优先）一致。
2. 在 `run_param_pair.py` 里加硬自检：`se_s11 > −10 dB` 时直接判 `geometry_invalid`，不产出任何指标。
3. 端口保持 pin port（≤30 GHz 已验证）。

## 8. 收口清单

- ☑ 失败被量化（se_s11 −4.17 dB、Zdiff 18.35 Ω）
- ☑ 根因明确（斜接拐角 + 无多边形接口），不是"再试一次"
- ☑ 下一步给出可行技术路线（EDB 多边形）
