# DATA · 数据

[返回九域导航](../../../README.md) · [授权正文](../../arch/reviews/ARCH_SIM_DOMAIN_DESIGN.md#data) · [交接矩阵](../../arch/reviews/ARCH_SIM_DOMAIN_CONTRACT_DESIGN.md) · [依赖审查](../../arch/reviews/ARCH_SIM_CONTRACT_GRAPH_ANALYSIS.md)

**数据来自何处、对应什么对象、经历过何种处理？** 本域负责结果集、样本身份、数据质量与派生依赖。

[正反例与拒收条件](../../arch/reviews/ARCH_SIM_HANDOFF_CASES.md)

## 子域与候选交接

| 子域 | 直接接收 | 直接发出 |
|---|---|---|
| DA1 样本与采集 | 域内承接 | C23 |
| DA2 原始产物与来源 | C20、C21 | 域内转交 |
| DA3 解析与质量 | C15、C17 | C24 |
| DA4 转换与校准谱系 | 域内承接 | C11 |
| DA5 引用与保留 | C01、C22、C29、C31 | C25、C39 |

编号指向契约评审稿。表中只列跨域交接，可选接收方按用途选择。域内分工见授权正文。

## 样本身份与数据谱系

记录实体、采集批次和重复号。解析后的结构质量与物理可比性分开。每次转换保留父版本、方法及有效范围。祖先分级在受控边界内核对。

**验收反例**　给出两块板的三次采集。应能分别回答实体数与观测数。不得重复去嵌或将局部频带当作全带。

关联主域　[分析](../analysis/README.md) · [评价](../assessment/README.md)
