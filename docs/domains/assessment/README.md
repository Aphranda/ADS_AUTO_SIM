# ASSESSMENT · 评价

[返回九域导航](../../../README.md) · [授权正文](../../arch/reviews/ARCH_SIM_DOMAIN_DESIGN.md#assessment) · [交接矩阵](../../arch/reviews/ARCH_SIM_DOMAIN_CONTRACT_DESIGN.md) · [依赖审查](../../arch/reviews/ARCH_SIM_CONTRACT_GRAPH_ANALYSIS.md)

**证据是否可用、可比，支持哪些定量结论？** 本域负责有效性、指标、对比及分项评价。

[正反例与拒收条件](../../arch/reviews/ARCH_SIM_HANDOFF_CASES.md)

## 子域与候选交接

| 子域 | 直接接收 | 直接发出 |
|---|---|---|
| AS1 分析有效性 | C16、C17、C20、C24、C29 | C35 |
| AS2 配对与可比性 | C03、C11、C12、C15、C24、C29、C30、C31 | C26 |
| AS3 指标与不确定度 | C02、C03、C11、C21、C23、C24、C29 | C32、C38 |
| AS4 等效性 | C02、C14、C29 | C27 |
| AS5 性能与鲁棒性 | C02、C03、C07、C29 | C28 |

编号指向契约评审稿。表中只列跨域交接，可选接收方按用途选择。域内分工见授权正文。

## 分开判断有效、可比、等效和达标

几何核验可以直接消费回读证据。电气对比需先核对数值有效性与两侧身份。只改阈值时复用仍适用的指标，并建立新的评价记录。

**验收反例**　两份无关对象各自达标不能推出等效。离线重评失败时，旧成功文件不能当作本次产物。

关联主域　[数据](../data/README.md) · [独立复核](../review/README.md)
