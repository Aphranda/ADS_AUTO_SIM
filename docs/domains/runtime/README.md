# RUNTIME · 运行

[返回九域导航](../../../README.md) · [授权正文](../../arch/reviews/ARCH_SIM_DOMAIN_DESIGN.md#runtime) · [交接矩阵](../../arch/reviews/ARCH_SIM_DOMAIN_CONTRACT_DESIGN.md) · [依赖审查](../../arch/reviews/ARCH_SIM_CONTRACT_GRAPH_ANALYSIS.md)

**谁能在何处执行，哪一次尝试有效？** 本域负责运行实例、尝试、资源占用和执行事实。

[正反例与拒收条件](../../arch/reviews/ARCH_SIM_HANDOFF_CASES.md)

## 子域与候选交接

| 子域 | 直接接收 | 直接发出 |
|---|---|---|
| RU1 能力与环境绑定 | C17 | C19 |
| RU2 任务与恢复 | C17、C18、C29、C31、C33、C34、C37、C38 | C21 |
| RU3 资源仲裁 | 域内承接 | 域内转交 |
| RU4 厂商会话与回读 | C13、C15 | C20 |
| RU5 授权与输出控制 | C01、C39 | C22 |

编号指向契约评审稿。表中只列跨域交接，可选接收方按用途选择。域内分工见授权正文。

## 执行接管与过期回执

任务调度、资源占用、厂商执行和出口权限分别核对。先证明旧执行者停止或已隔离，才能重新分配资源。离线重评也应能追查提交方和终态。

**验收反例**　让旧尝试晚到并报告成功。它不能覆盖新结果、释放新锁或凭过期授权返回受限数据。

关联主域　[数据](../data/README.md) · [评价](../assessment/README.md)
