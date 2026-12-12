# 长期目标 ROUND 05 汇报

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| 用 8 层叠层建 L4 模型（w=7.47/gap=9.53） | 采纳并完成 | 结果 99.74 ohm，仍不是 93/95 |

## 1. 本轮动作

1. un_baseline_auto 支持 --signal-layer/--ref-layer（默认取叠层 geometry），不再硬编码 TOP/L2；
2. 用 TU933P_8L.json（8 层，L4_ART 参考 L3_GND）建 L4 差分模型：w=7.47 mil、gap=9.53 mil、25 mm、10 GHz/5 点。

## 2. 结果

| 项 | 值 |
|---|---|
| solve | 78.9 s |
| **Zdiff** | **99.74 ohm** |
| loss_ratio | 0.572（G7 fail：实测损耗远低于解析） |
| 门禁 | G3–G6 PASS，G7 FAIL |

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 可复跑 | 层参数化后模型正常求解导出 | PASS |
| 目标一致 | L4 得 99.74 ohm vs 目标 93/95 | FAIL（未达成） |
| 物理自洽 | G7 比值 0.57，模型损耗偏低 | FAIL（需查） |

## 5. 证据

- esults/board_l4_*.s4p、esults/board_l4_score.json
- uns/board_l4_*.json（solve 78.9 s）
- 工具改动：	ools/hfss/run_baseline_auto.py（--signal-layer/--ref-layer）

## 7. 下一步

1. **边距重测**：我的 gap 是“中心距 − 线宽”推算，可能偏大。用 EDB 的两条线边到边最近距离精确量（TOP 与 L4 各测 3 对）。
2. 若实测 gap 明显小于 9.4–9.5 mil，则 93/95 ohm 可解释（gap 越小 Z 越低）。
3. G7 fail 说明 L4 模型损耗偏低（参考层/叠层设置需核对），一并修。

## 8. 收口清单

- L4 模型已建、结果与目标不一致（如实记录）
- 模型损耗偏低被 G7 拦下，未当作结论
- 下一步给出精确量边距的方案