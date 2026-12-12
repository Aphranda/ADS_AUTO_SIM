# 长期目标 ROUND 27 汇报（消融实验：最小模型也失败 → 怀疑参考地缺失）

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| 消融实验（单层/无过孔） | 已做，**仍然失败** | 排除跨层与过孔 |

## 1. 消融设置

只保留 TX1 的 **L4_ART 两个多边形 + 2 个端口**（去掉 TOP 段、4 个过孔），
其余流程完全不变（COM 写入 → 叠层 TU933P_8L → setup 10 GHz/5 点 → 求解）。

## 2. 结果

```
ablation: 2 polygons, 2 ports, vias 0
Linear count sweep SwGOLD has been correctly created.
Solving design setup GOLD
PyAEDT ERROR: Error in Solving Setup GOLD
ablation analyze: False   (8 s)
```

**最小模型同样 8 秒失败** → 问题不在过孔、不在跨层、也不在端口数量。

## 3. 新的首要怀疑：没有参考地

我们为了绕开 `CreateRectangle` 报错，把
`metadata.suppress_default_reference_ground_plane` 设成了 **true** —— 结果整个模型
**没有任何参考地平面**。而 pin port 的定义正是"信号层 ↔ 参考层"之间的激励，
没有参考导体时求解器会在校验阶段直接失败（8 秒、无网格）。

这与三轮观察一致：只要模型里有端口、没有地平面，就在 8 秒内报错。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 消融（单层无过孔） | 可解 | **FAIL**（8 s） |
| 排除项 | 过孔/跨层/端口数 | 已排除 |

## 5. 偏差与残余

| # | 残余 | 状态 |
|---|---|---|
| R50 | 求解校验失败 | 原因收敛到"缺参考地"（强假设） |
| R52 | 参考地平面被抑制后未补建 | OPEN（下一步直接修） |
| R51 | 非图形模式读不到报错 | OPEN |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 工具 | `tools/workflows/ablate_golden.py` |
| 工程 | `golden/run/ablation.aedt` |
| 证据 | 本轮输出（8 s 失败） |

## 7. 下一步

在 COM 写入器里**补建参考地平面**：
`create_rectangle(layer=<ref>, origin, sizes, name='hfss_ground_plane', net='GND')`
覆盖走线范围（每层各自的参考层：L4_ART→L3_GND，TOP→L2_GND），
然后重跑消融实验；若可解，再把 8 条 lane 全部补上。

## 8. 收口清单

- 消融实验做完了，排除了过孔/跨层/端口数
- 原因收敛到"缺参考地"这一强假设，且与三轮现象一致
- 下一步是补建地平面（COM 下 create_rectangle 应可用）