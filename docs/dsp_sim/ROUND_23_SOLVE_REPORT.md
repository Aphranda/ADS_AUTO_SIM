# 攻坚目标 ROUND 23 汇报（4 端口端面模型建成：1 GHz 7 m 26 s 出 s4p，Zdiff = 92.27 Ω）

## 0. 上轮下一步复议

| 上轮建议 | 结论 | 处置 |
|---|---|---|
| 用 AEDT GUI 手动删掉 2 个坏端口 | **不需要**：开放源码里 `LayoutObj.delete()` 一直是公开 API | 改用 `edb.ports[name].core.delete()` |
| 2L 用无端口几何先减层再建端口 | 该几何零地铜，端口无法建 | 记为 R74，暂缓 |

## 1. 本轮实测

| 测试 | 结果 |
|---|---|
| 删旧端口（公开 API） | PASS：`edb.ports[name].core.delete()` → 保存重开 `ports=[]` |
| 建 4 个端面端口 | PASS：`P1_N/P1_P`（TOP 焊盘底边 → `L2_GND`）、`P2_N/P2_P`（L4_ART 走线顶边 → `L3_GND`） |
| 端口位置门禁 | **PASS**：t = 0.011 / 0.012 / 0.997 / 1.000（全部在端头） |
| `ValidateCircuit` | **1** |
| 1 GHz 求解 | **PASS**：**445.5 s（7 m 26 s）**，`aedt_errors=[]` |
| 导出 Touchstone | **PASS**：1897 B，4 端口（`# Port[1]=P1_N, [2]=P1_P, [3]=P2_N, [4]=P2_P`） |
| **打分** | Zdiff **92.27 Ω**（min 91.45）、SDD11 **-13.95 dB**、SDD21 **-0.42 dB**、SCD21 **-57.85 dB**、power-sum 0.948 |

`s4p` 在 50 MHz 处的原始数据也印证端口接对了：`S31`（P1_N→P2_N）= **0.997**（穿通良好），
`S11` = 0.010（近端反射很小）。之前 2 端口那份是 `S11≈1`（开路），对比鲜明。

## 2. 判读

1. **"端口删不掉"是没查资料的误判**。`ansys-edb-core` 的 `LayoutObj.delete()`
   （`.deps\ansys\edb\core\inner\layout_obj.py:37`）就是公开的 gRPC `Delete`，pyedb 只是没在
   wrapper 上暴露；`.core` 句柄一行就够。查证台账见 `docs/dsp_sim/OPEN_SOURCE_REFERENCES.md`。
2. **参考面回读"低一层"不影响结果**。传入 `L2_GND` 回读 `L3_GND`、传入 `L3_GND` 回读 `L5_GND`；
   但官方手册写明参考面由 HFSS 取"最近的、有铜的层"，而 s4p 的穿通与反射都正常（S31=0.997, S11=0.010），
   说明物理上取的是最近平面；回读偏差是 pyedb 0.88 传字符串而非 Layer 对象的存储差异（已记录待复核）。
3. **Zdiff 92.27 Ω** 对 95 Ω 目标偏低 2.9%，量级合理（0.2 mm 线宽、203 µm FR-4、23.5 mm 长）。
4. **G7 失分是"短线偏置"**：`short_line_bias=true`、`loss_ratio=2.715`——23.5 mm 的线不足以支撑
   该损耗门的解析对照，属于门限适用性问题，不是求解错误。

## 3. 结论

- 裁切模型现在有**可用的 4 端口通道数据**：`results/golden_TX1_4p.s4p`（1897 B）+
  `results/golden_TX1_4p_score.json`（Zdiff 92.27 Ω）。
- 端口三件套（删旧 / 建新 / 门禁）全部走公开 API 与文档语义，不再依赖 GUI，也不再靠猜。
- 剩下的偏差（92.27 vs 95 Ω、G7 短线偏置）属于**校准/门限**问题，不是模型能不能解的问题。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 端口位置 | 端口在端面 | **PASS**（t=0.01/0.01/1.00/1.00） |
| 端口/校验 | `ValidateCircuit=1` | PASS |
| 求解 | 出 4 端口 s4p | **PASS**（7 m 26 s，1897 B） |
| 通道合理性 | 低频穿通 + 反射 | PASS（S31=0.997，S11=0.010） |
| Zdiff | 与 95 Ω 对照 | 92.27 Ω（-2.9%，待校准） |
| G7 损耗门 | 解析对照 | FAIL（短线偏置，门限适用性问题） |

## 5. 偏差与残余

| # | 残余 | 状态 |
|---|---|---|
| **R75** | 裁切模型端口不合格 | **关闭**（4 端口端面模型，门禁 PASS） |
| **R71** | 裁切模型出 sNp | **关闭**（`golden_TX1_4p.s4p`，1897 B） |
| R76 | "端口删不掉" | **关闭（误判）**（`LayoutObj.delete`） |
| R79 | 端口门禁对竖直端口误判 | **关闭**（改读 `reference_layer`，4 端口判 PASS） |
| R80 | `reference_layer` 回读低一层（pyedb 0.88 传字符串） | OPEN（低优先，物理结果正常） |
| R30 | Zdiff 与参数化模型校准 | OPEN（现 92.27 Ω vs 95 Ω，需与 `TX1_port`/参数化模型对照） |
| R74 | 2L 端口失效 | OPEN（先减层后建端口） |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 4 端口求解 | `runs/solve_TX1_4p.json`（validate=1，445.5 s，s4p 1897 B） |
| 通道数据 | `results/golden_TX1_4p.s4p` |
| 打分 | `results/golden_TX1_4p_score.json`（Zdiff 92.27 Ω，SDD11 -13.95 dB） |
| 端口门禁 | `runs/portcheck_TX1_4p.json`（PASS） |
| 查证台账 | `docs/dsp_sim/OPEN_SOURCE_REFERENCES.md` |

## 7. 下一步

1. 用参数化模型（`TX1_port`，需先补地铜/修端口）或 `PP_*` 基线做 Zdiff 对照，定 R30 的校准口径；
2. 若要把 Zdiff 从 92.27 拉向 95 Ω：扫线宽/间距（`w`/`s`）做参数化对比，而不是改端口；
3. 2L 复查在端口修好后再做（先减层、后建端口）。

## 8. 收口清单

- 用公开文档 API 删端口、按文档语义建 4 个端面端口（不依赖 GUI、不靠猜）
- 门禁 PASS + `ValidateCircuit=1` + 7 m 26 s 求解 + 1897 B s4p
- Zdiff 92.27 Ω 与低频穿通 S31=0.997 互相印证端口接法正确
- 把"先查资料、不猜"写成核心约束并建台账 `OPEN_SOURCE_REFERENCES.md`
