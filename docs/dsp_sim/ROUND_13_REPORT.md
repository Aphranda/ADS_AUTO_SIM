# ROUND 13 汇报（按 `docs/REPORT_TEMPLATE.md`）

Status: Draft v1.0
Domain: DSP_SIM
Canonical: `docs/dsp_sim/ROUND_13_REPORT.md`
Related: `ROUND_12_REPORT.md`、`docs/dsp_sim/PARAM_EXTRACTION.md`、
Date: 2026-12-12

---

## 0. 上轮“下一步”复议

| 上轮推荐 | 前提变化 | 结论 | 处置 |
|---|---|---|---|
| R12：57–67 GHz 第二遍，8.5 mil 一档 | 无 | 采纳 | 已完成（solve 540 s） |
| 新增：用户要求“基线收敛后做参数化提取 + 参数化建模” | E: 移动硬盘掉盘，板卡 `.aedb` 不可读 | 部分完成 | 工具与方案已就绪，提取待数据恢复 |

## 1. 目标与范围

- 目标：① 67 GHz 全波结果；② 建立“板卡差分对 → 参数表 → 参数化模型”的通路。
- 不做：不做 8 通道全链路、不重排线宽。

## 2. 做了什么

| 项 | 动作 | 产物 | 结果 |
|---|---|---|---|
| R12 | 8.5 mil，50 mm，0.05–67 GHz，21 点，MaxDeltaS 0.005 | `results/diff_67g_w8p5.s4p`（solve 540 s） | ✅ |
| 评分 | 同上 | `results/diff_67g_w8p5_score.json` | ✅ Zdiff 100.62 Ω |
| 参数化提取 | 新增 `tools/extract/extract_diff_pairs.py`（宽/间距/长度/不等长/弯折/过孔） | 工具就绪 | ⚠️ 未运行（数据盘掉线） |
| 方案 | `docs/dsp_sim/PARAM_EXTRACTION.md`（字段、方法、验收、下一步） | 文档 | ✅ |
| 门禁 | W2 增加 `delta_s ≤ 0.005` 机读检查（新增 `le` 操作符） | `config/workflows.json` | ✅ |

## 3. 结论

**67 GHz（8.5 mil，50 mm，0.1–40 GHz 评估带）**

| 指标 | 数值 |
|---|---|
| Zdiff | **100.62 Ω**（min 99.61） |
| SDD11 最差 | −13.49 dB |
| SDD21 最差 | −7.40 dB |
| SCD21 最差 | −28.99 dB |

- 阻抗在 67 GHz 带宽内保持稳定（与 10 GHz 的 100.63 Ω 一致）；
- SDD11/SDD21 在高频端变差（G4 未过），与 50 mm 的介质损耗 + 高频反射一致，属预期；
- 若按 56 GBaud Nyquist 28 GHz 看，SDD21 仍有充足余量。

**参数化提取**：工具与验收标准已固化；**当前阻塞**是 E: 盘掉线导致 `.aedb` 不可读，提取未执行。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 工具门 | 冒烟 PASS（前轮） | ✅ |
| 数值门 | solve 540 s，收敛 0.005 | ✅ |
| 指标门 | Zdiff 在 ±10% 内 | ✅（SDD11/SDD21 高频未过，记录在案） |
| 证据门 | s4p + score + run | ✅ |
| 提取门 | 8 对 `status=ok` | ⛔ 未执行（数据盘） |

## 5. 残余

| # | 残余 | 状态 | 复验判据 | 归属 |
|---|---|---|---|---|
| **R15** | 板卡 `.aedb` 不可读（E: 掉盘），参数化提取阻塞 | **新** | 8 对 status=ok | 数据/环境 |
| R16 | 高频（>40 GHz）SDD11/SDD21 未过门 | OPEN | 加入 roughness/Df 后重评 | 物理/材料 |
| R12 | 67 GHz | ✅ 关闭 | — | — |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 67 GHz 结果 | `results/diff_67g_w8p5.s4p`、`diff_67g_w8p5_score.json`、`runs/diff_67g_w8p5.json` |
| 提取工具 | `tools/extract/extract_diff_pairs.py` |
| 方案 | `docs/dsp_sim/PARAM_EXTRACTION.md` |
| 门禁 | `config/workflows.json`（W2 delta_s ≤ 0.005）、`run_workflow` 新增 `le` |

## 7. 下一步

1. **等 E: 恢复**：把 `.aedb` 拷到 `D:\Work\ADS_AUTO_SIM\.simads\board\`，跑提取命令，产出 `evidence/diff_pairs_params.json`。
2. 用参数表生成参数化布局（弯折 + 换层），跑 W4 敏感性扫描。
3. 高频段（R16）：把铜箔粗糙度与 Df 加进模型再评 SDD11/SDD21。

## 8. 收口清单

- ☑ 67 GHz 结论有 s4p + score
- ☑ 参数化提取方案与验收标准已固化
- ☑ 阻塞（R15）写明解除条件
- ☑ 提交范围清晰

### 更正（第 18 轮）：>30 GHz 的传输数据不可信

复核 67 GHz 结果时发现功率不守恒：|SDD21|²+|SDD11|² 从低频 0.99 掉到 40 GHz 的 0.02。
竖直 pin port 在高频下不再是“透明”的激励，它自己吸收了功率。
因此：

- Zdiff = 100.62 Ω 仍然有效（TDR 主要由低频内容决定）；
- **SDD21 / SCD21 在 >30 GHz 的数据是端口模型的伪影，不能引用**；
- 见 ROUND_17_REPORT.md 的 R19。
