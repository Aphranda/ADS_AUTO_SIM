# DESIGN · 设计

[返回九域导航](../../../README.md) · [授权正文](../../arch/reviews/ARCH_SIM_DOMAIN_DESIGN.md#design) · [交接矩阵](../../arch/reviews/ARCH_SIM_DOMAIN_CONTRACT_DESIGN.md) · [依赖审查](../../arch/reviews/ARCH_SIM_CONTRACT_GRAPH_ANALYSIS.md)

**要做成什么，哪些量可以改？** 本域负责设计意图、拓扑、自由度与候选身份。

[正反例与拒收条件](../../arch/reviews/ARCH_SIM_HANDOFF_CASES.md)

## 子域与候选交接

| 子域 | 直接接收 | 直接发出 |
|---|---|---|
| DE1 系统组成与接口 | C06 | C09 |
| DE2 拓扑与连接 | C08 | 域内转交 |
| DE3 参数与约束 | C02、C06、C07、C08 | C36、C40 |
| DE4 候选与变体 | C04、C30、C31 | C10 |

编号指向契约评审稿。表中只列跨域交接，可选接收方按用途选择。域内分工见授权正文。

## 从原生观测到设计候选

区分测得的原值、允许变化的自由度和冻结设计。先按需求核对指定材料与库，再由 DE4 验证建议是否合法。标称变更与制造扰动保持不同身份。

**验收反例**　换用已撤销的基线或将边缘间距解释为中心距时，候选不得沿用原资格。

关联主域　[技术资源](../technology/README.md) · [建模](../model/README.md)
