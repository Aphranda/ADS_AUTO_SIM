# ANALYSIS · 分析

[返回九域导航](../../../README.md) · [授权正文](../../arch/reviews/ARCH_SIM_DOMAIN_DESIGN.md#analysis) · [交接矩阵](../../arch/reviews/ARCH_SIM_DOMAIN_CONTRACT_DESIGN.md) · [依赖审查](../../arch/reviews/ARCH_SIM_CONTRACT_GRAPH_ANALYSIS.md)

**如何对指定对象获取可解释、可比较的物理量？** 本域负责分析工况、激励、数值策略与采样计划。

[正反例与拒收条件](../../arch/reviews/ARCH_SIM_HANDOFF_CASES.md)

## 子域与候选交接

| 子域 | 直接接收 | 直接发出 |
|---|---|---|
| AN1 工况与物理边界 | C03、C06、C12 | 域内转交 |
| AN2 激励与参考面 | C09、C12 | C15 |
| AN3 数值策略与收敛 | 域内承接 | C16 |
| AN4 观测与联合分析 | C02、C12、C13、C14、C19、C27 | C17 |

编号指向契约评审稿。表中只列跨域交接，可选接收方按用途选择。域内分工见授权正文。

## 何时可以提交对比求解

先查询工具能力，再冻结模型、工况、激励和数值要求。原板重建对比按用途核验几何判定。独立电路按实际模型选择前置条件。

**验收反例**　交付版本变化后仍使用先前几何结论，或让首次求解等待自身电气结论，均应阻断。

关联主域　[建模](../model/README.md) · [运行](../runtime/README.md)
