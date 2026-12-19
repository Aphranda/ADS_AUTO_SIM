# STUDY · 研究

[返回九域导航](../../../README.md) · [授权正文](../../arch/reviews/ARCH_SIM_DOMAIN_DESIGN.md#study) · [交接矩阵](../../arch/reviews/ARCH_SIM_DOMAIN_CONTRACT_DESIGN.md) · [依赖审查](../../arch/reviews/ARCH_SIM_CONTRACT_GRAPH_ANALYSIS.md)

**要回答什么问题，什么证据算充分？** 本域负责项目范围、目标、试验矩阵与探索建议。

[正反例与拒收条件](../../arch/reviews/ARCH_SIM_HANDOFF_CASES.md)

## 子域与候选交接

| 子域 | 直接接收 | 直接发出 |
|---|---|---|
| ST1 项目与授权 | C31 | C01 |
| ST2 目标与验收要求 | C30、C31 | C02 |
| ST3 试验设计 | C07、C10、C21、C23、C35、C36 | C03 |
| ST4 搜索与停止 | C27、C28、C32、C36 | C04 |
| ST5 代理训练 | C25、C28、C32 | C05 |

编号指向契约评审稿。表中只列跨域交接，可选接收方按用途选择。域内分工见授权正文。

## 首轮试验如何启动

先确定研究问题、规则、必跑集合与预算。手工种子或首批建议交给设计域核准，再把候选绑定到具体试验点。后一轮建议只追加新点。

**验收反例**　删除失败角点再计算通过率，或将同一块板的重复测量作为独立样本，都应被识别。

关联主域　[设计](../design/README.md) · [评价](../assessment/README.md)
