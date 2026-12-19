# REVIEW · 独立复核

[返回九域导航](../../../README.md) · [授权正文](../../arch/reviews/ARCH_SIM_DOMAIN_DESIGN.md#review) · [交接矩阵](../../arch/reviews/ARCH_SIM_DOMAIN_CONTRACT_DESIGN.md) · [依赖审查](../../arch/reviews/ARCH_SIM_CONTRACT_GRAPH_ANALYSIS.md)

**允许把哪项结论用在什么对象和范围？** 本域负责证据审查、用途决定和基线引用。

[正反例与拒收条件](../../arch/reviews/ARCH_SIM_HANDOFF_CASES.md)

## 子域与候选交接

| 子域 | 直接接收 | 直接发出 |
|---|---|---|
| RV1 证据核验 | C02、C14、C21、C22、C25、C26、C27、C28、C32、C35 | C29 |
| RV2 独立复核 | 域内承接 | 域内转交 |
| RV3 用途与基线批准 | C01、C02 | C30 |
| RV4 替换与撤销 | 域内承接 | C31 |

编号指向契约评审稿。表中只列跨域交接，可选接收方按用途选择。域内分工见授权正文。

## 从送审到撤销

申请绑定声明、证据修订与用途。独立复核与用途批准分别留证，补证产生新修订。撤销须覆盖直接和间接依赖，原始决定仍可追溯。

**验收反例**　撤销后用旧缓存创建新候选，或用几何批准替代电气批准，都不能通过。技术批准不授予外发权限。

关联主域　[研究](../study/README.md) · [设计](../design/README.md)
