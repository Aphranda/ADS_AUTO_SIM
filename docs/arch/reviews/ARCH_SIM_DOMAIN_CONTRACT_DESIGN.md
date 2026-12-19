# 九域协作契约与拒收规则

Status: Draft
Domain: ARCH
Canonical: `docs/arch/reviews/ARCH_SIM_DOMAIN_CONTRACT_DESIGN.md`
Related: [子域授权表](ARCH_SIM_DOMAIN_DESIGN.md) · [平台不变量](ARCH_SIM_PLATFORM_ARCHITECTURE.md) · [契约生效流程](ARCH_SIM_GOVERNANCE_DESIGN.md) · 正式登记表（`63a9e1e:docs/DOCS_REGISTRY.md`）
Last updated: 2026-12-19

> [九域分支说明](../../../README.md)　文中 `63a9e1e` 标识原项目的历史依据，不代表本分支已引入相应实现。

**用途**：沿一次设计变更查清输入从哪里来，在哪个边界检查，失败后谁负责修正。C01–C40 是草案内部引用，未登记为已生效条款。子域链接指向所属主域。对象和字段是拟议的语义要求，具体序列化遵守数据登记表（`63a9e1e:docs/data/DATA_SCHEMA_REGISTRY.md`）。

## 1. 共同约束

每行左侧是唯一发出方，右侧是可消费该信息的子域。列出多个接收方表示按用例选择，不得默认广播给所有方。消费者可以拒收或提出修订请求，不能写回生产者的事实。域内转交遵循各主域的“域内交接”条款，不能放宽上游限制。

| 每次交接必须能回答 | 最小记录 | 校验规则 |
|---|---|---|
| 使用哪一版约定 | 契约标识、版本、生产者、意向接收方、用途 | 不兼容版本先拒收。缺字段、无此结构和数值为零要能区分 |
| 传递什么 | 对象类型、对象 ID、修订、来源引用、内容摘要 | 同 ID 同修订必须解析到相同内容。相同字节不能代替相同工程身份 |
| 属于哪次工作 | 项目、研究修订、试验点、候选、模型、计划、运行、步骤及尝试的适用子集 | 只携带已产生的身份。外部实测保留导入来源与采集号，不能伪造求解运行 |
| 哪些物理条件成立 | 单位、坐标、参考面、范围、近似、质量标记和未验证项 | 未声明的单位、频带及极性禁止靠软件默认值补齐。无关项标明不适用 |
| 是否允许使用 | 资源与工具修订、数据分级、用途限制、访问主体、有效范围 | 继承最严格的适用限制。原始工程、坐标和真实网络映射仅在受控本地解析 |
| 此次交接如何结束 | 接收决定、原因、失败项、证据引用、责任方、可否重试 | 明确接收、隔离待核或拒收。接收只说明可用于声明用途，不能替代工程达标或批准 |

同一传递重试应关联原请求。相同幂等键配不同请求必须拒绝。构建、求解、评分每一步都应核对当前尝试与产物摘要，不能仅凭命令退出或文件存在推进。

### 请求、终态与采用

- 请求发出前记录用途、前置引用、截止条件、允许重试次数及责任方。RU2 按请求和输入摘要登记。重复投递同一请求返回已有状态，只有明确批准的重试才增加尝试号。恢复前核对版本、授权、输入与已执行凭证。
- C21 按请求类型回复。准入拒绝可无执行事实，执行后须关联同代次 C20。超时未确认停止时保持隔离待核，禁止重发有副作用的动作。确认停止或隔离旧执行者后才能接管。成功、失败、取消和拒绝均说明原因与允许消费的产物范围。
- 几何准入、重评、首次分级、退件与撤销的适用条件见[五组交接判例](ARCH_SIM_HANDOFF_CASES.md)。送审与回告沿既有申请关联返回，C30 只承载已批准的基线。无权限的申请方只能收到允许披露的状态。

## 2. 子域交接矩阵

### 研究与候选

| 条款与对象 | 发出 → 接收 | 除共同约束外必须交付 | 拒收或限制使用 |
|---|---|---|---|
| **C01** 项目授权 | [ST1](ARCH_SIM_DOMAIN_DESIGN.md#study) → [RU5](ARCH_SIM_DOMAIN_DESIGN.md#runtime)、[DA5](ARCH_SIM_DOMAIN_DESIGN.md#data)、[RV3](ARCH_SIM_DOMAIN_DESIGN.md#review) | 项目、角色、用途、数据分级、允许的操作及出口 | 无授权、跨项目或触及禁推资产即拒绝，退项目负责人核对 |
| **C02** 目标基准 | [ST2](ARCH_SIM_DOMAIN_DESIGN.md#study) → [DE3](ARCH_SIM_DOMAIN_DESIGN.md#design)、[AN4](ARCH_SIM_DOMAIN_DESIGN.md#analysis)、[AS3](ARCH_SIM_DOMAIN_DESIGN.md#assessment)、[AS4](ARCH_SIM_DOMAIN_DESIGN.md#assessment)、[AS5](ARCH_SIM_DOMAIN_DESIGN.md#assessment)、[RV3](ARCH_SIM_DOMAIN_DESIGN.md#review)、[RV1](ARCH_SIM_DOMAIN_DESIGN.md#review) | 目标修订、适用对象、频带、硬约束、限值、方向、必需声明 | 目标缺项或不同配置定义同一阈值且值冲突时停止，不选默认值 |
| **C03** 试验矩阵 | [ST3](ARCH_SIM_DOMAIN_DESIGN.md#study) → [MO2](ARCH_SIM_DOMAIN_DESIGN.md#model)、[AN1](ARCH_SIM_DOMAIN_DESIGN.md#analysis)、[AS2](ARCH_SIM_DOMAIN_DESIGN.md#assessment)、[AS3](ARCH_SIM_DOMAIN_DESIGN.md#assessment)、[AS5](ARCH_SIM_DOMAIN_DESIGN.md#assessment) | 试验点、配对角色、工况、样本单位、重复策略、权重、必跑角点 | 矩阵缺少对照组或独立样本定义时退回，未跑点保留缺口 |
| **C04** 候选建议 | [ST4](ARCH_SIM_DOMAIN_DESIGN.md#study) → [DE4](ARCH_SIM_DOMAIN_DESIGN.md#design) | 父候选、参数差量、策略版本、允许变更范围、预算 | 父版本失效或超出自由度时拒绝建议，不直接修改工程 |
| **C05** 代理模型引用 | [ST5](ARCH_SIM_DOMAIN_DESIGN.md#study) → [MO3](ARCH_SIM_DOMAIN_DESIGN.md#model) | 训练样本及划分、误差、有效域、批准用途、模型版本 | 超出训练有效域或用筛选模型替代精算时拒收 |
| **C06** 技术资源包 | [TE4](ARCH_SIM_DOMAIN_DESIGN.md#technology) → [DE1](ARCH_SIM_DOMAIN_DESIGN.md#design)、[DE3](ARCH_SIM_DOMAIN_DESIGN.md#design)、[MO2](ARCH_SIM_DOMAIN_DESIGN.md#model)、[MO3](ARCH_SIM_DOMAIN_DESIGN.md#model)、[AN1](ARCH_SIM_DOMAIN_DESIGN.md#analysis) | 材料、层叠、库、工艺及其依赖版本、适用工况 | 标称值来源不明或版本不兼容时交技术资源域，不自动跟随最新库 |
| **C07** 制造条件 | [TE3](ARCH_SIM_DOMAIN_DESIGN.md#technology) → [ST3](ARCH_SIM_DOMAIN_DESIGN.md#study)、[DE3](ARCH_SIM_DOMAIN_DESIGN.md#design)、[AS5](ARCH_SIM_DOMAIN_DESIGN.md#assessment) | 工艺版本、容差范围、相关性及可制造边界 | 无分布依据时只做声明范围内的角点检查，不推断良率 |
| **C08** 原生观测 | [MO1](ARCH_SIM_DOMAIN_DESIGN.md#model) → [DE2](ARCH_SIM_DOMAIN_DESIGN.md#design)、[DE3](ARCH_SIM_DOMAIN_DESIGN.md#design) | 源修订、层网映射、坐标步距、路径、实值、缺失及歧义 | 缺弧向、层跨或连接映射时标记未识别，禁止拟合冒充原生 |
| **C09** 电气接口 | [DE1](ARCH_SIM_DOMAIN_DESIGN.md#design) → [MO3](ARCH_SIM_DOMAIN_DESIGN.md#model)、[AN2](ARCH_SIM_DOMAIN_DESIGN.md#analysis) | 端点标识、方向、P/N 极性、参考网络、外部边界 | 端点不唯一或极性冲突时退设计域，不靠名称猜测 |
| **C10** 冻结候选 | [DE4](ARCH_SIM_DOMAIN_DESIGN.md#design) → [MO2](ARCH_SIM_DOMAIN_DESIGN.md#model)、[ST3](ARCH_SIM_DOMAIN_DESIGN.md#study) | 候选修订、拓扑、完整参数、资源引用、父候选、授权差量 | 只给名称或局部参数不能重建时拒绝，回到参数确认 |

### 模型、交付与分析

| 条款与对象 | 发出 → 接收 | 除共同约束外必须交付 | 拒收或限制使用 |
|---|---|---|---|
| **C11** 派生数据 | [DA4](ARCH_SIM_DOMAIN_DESIGN.md#data) → [MO3](ARCH_SIM_DOMAIN_DESIGN.md#model)、[AS2](ARCH_SIM_DOMAIN_DESIGN.md#assessment)、[AS3](ARCH_SIM_DOMAIN_DESIGN.md#assessment) | 父记录、转换链、输出摘要、有效频带、端口映射、校准面 | 参考面不明、重复去嵌或丢失原始引用时隔离 |
| **C12** 模型定义 | [MO3](ARCH_SIM_DOMAIN_DESIGN.md#model) → [AN1](ARCH_SIM_DOMAIN_DESIGN.md#analysis)、[AN2](ARCH_SIM_DOMAIN_DESIGN.md#analysis)、[AN4](ARCH_SIM_DOMAIN_DESIGN.md#analysis)、[AS2](ARCH_SIM_DOMAIN_DESIGN.md#assessment) | 修订、来源候选或外部网络、组件覆盖、端点、保真度、简化项 | 重复包含夹具、漏掉过渡段或范围外使用时退回重新装配 |
| **C13** 模型交付 | [MO4](ARCH_SIM_DOMAIN_DESIGN.md#model) → [AN4](ARCH_SIM_DOMAIN_DESIGN.md#analysis)、[RU4](ARCH_SIM_DOMAIN_DESIGN.md#runtime) | 模型修订、目标格式、交付摘要、层与坐标变换、损失声明 | 交付摘要不符或物理信息丢失未批准时停止，退转换或建模 |
| **C14** 独立回读 | [MO5](ARCH_SIM_DOMAIN_DESIGN.md#model) → [AN4](ARCH_SIM_DOMAIN_DESIGN.md#analysis)、[AS4](ARCH_SIM_DOMAIN_DESIGN.md#assessment)、[RV1](ARCH_SIM_DOMAIN_DESIGN.md#review) | 比较双方、范围、对象计数、未匹配项、最大差异位置、DRC 差集 | 空样本、模板遗留目标图元或未解释的缺失阻断复现声明 |
| **C15** 激励与参考面 | [AN2](ARCH_SIM_DOMAIN_DESIGN.md#analysis) → [RU4](ARCH_SIM_DOMAIN_DESIGN.md#runtime)、[DA3](ARCH_SIM_DOMAIN_DESIGN.md#data)、[AS2](ARCH_SIM_DOMAIN_DESIGN.md#assessment) | 端点到激励映射、回流导体、方向、参考阻抗与去嵌面 | 实际端口未核实则阻止正式评价，不得假定文件顺序 |
| **C16** 数值验收条件 | [AN3](ARCH_SIM_DOMAIN_DESIGN.md#analysis) → [AS1](ARCH_SIM_DOMAIN_DESIGN.md#assessment) | 方法、收敛标准、网格及精度要求、必需日志 | 条件缺失或实际未达到时记录无效或不足，不判性能差 |
| **C17** 分析计划 | [AN4](ARCH_SIM_DOMAIN_DESIGN.md#analysis) → [RU1](ARCH_SIM_DOMAIN_DESIGN.md#runtime)、[RU2](ARCH_SIM_DOMAIN_DESIGN.md#runtime)、[DA3](ARCH_SIM_DOMAIN_DESIGN.md#data)、[AS1](ARCH_SIM_DOMAIN_DESIGN.md#assessment) | 试验点、模型及交付引用、按用途必需的几何 C27 引用、工况、方法、采样、预期结果、计划版本 | 输入未冻结、工具能力不符或覆盖不足时阻断执行 |
| **C18** 建模执行请求 | [MO2](ARCH_SIM_DOMAIN_DESIGN.md#model) → [RU2](ARCH_SIM_DOMAIN_DESIGN.md#runtime) | 生成配方、候选、资源、模板策略、隔离范围、预计产物 | 独立重建时模板残留目标或依赖目标快照即拒绝 |

### 运行、资源与数据

| 条款与对象 | 发出 → 接收 | 除共同约束外必须交付 | 拒收或限制使用 |
|---|---|---|---|
| **C19** 能力反馈 | [RU1](ARCH_SIM_DOMAIN_DESIGN.md#runtime) → [AN4](ARCH_SIM_DOMAIN_DESIGN.md#analysis)、[MO4](ARCH_SIM_DOMAIN_DESIGN.md#model) | 已核验版本组合、支持的计划及表示、限制、回读能力 | 不满足需求时返回缺口。改方法或物理简化必须修订计划或模型 |
| **C20** 执行事实 | [RU4](ARCH_SIM_DOMAIN_DESIGN.md#runtime) → [MO1](ARCH_SIM_DOMAIN_DESIGN.md#model)、[MO2](ARCH_SIM_DOMAIN_DESIGN.md#model)、[MO4](ARCH_SIM_DOMAIN_DESIGN.md#model)、[MO5](ARCH_SIM_DOMAIN_DESIGN.md#model)、[DA2](ARCH_SIM_DOMAIN_DESIGN.md#data)、[AS1](ARCH_SIM_DOMAIN_DESIGN.md#assessment) | 运行与尝试、执行代次、实际工程配置、端口、退出与收敛记录 | 未确认执行代次、文件属于旧运行或求解器崩溃时只留诊断记录 |
| **C21** 执行交接 | [RU2](ARCH_SIM_DOMAIN_DESIGN.md#runtime) → [MO1](ARCH_SIM_DOMAIN_DESIGN.md#model)、[MO2](ARCH_SIM_DOMAIN_DESIGN.md#model)、[MO4](ARCH_SIM_DOMAIN_DESIGN.md#model)、[MO5](ARCH_SIM_DOMAIN_DESIGN.md#model)、[DA2](ARCH_SIM_DOMAIN_DESIGN.md#data)、[ST3](ARCH_SIM_DOMAIN_DESIGN.md#study)、[RV1](ARCH_SIM_DOMAIN_DESIGN.md#review)、[AS3](ARCH_SIM_DOMAIN_DESIGN.md#assessment) | 请求引用、终态、运行、步骤、尝试、有效代次、输入摘要、产物清单及摘要、失败原因 | 本次未产出或交接失败时拒用残留文件，试验矩阵保留失败点 |
| **C22** 访问结果 | [RU5](ARCH_SIM_DOMAIN_DESIGN.md#runtime) → [DA5](ARCH_SIM_DOMAIN_DESIGN.md#data)、[RV1](ARCH_SIM_DOMAIN_DESIGN.md#review) | 申请身份、用途、数据类别、允许字段、拒绝原因、有效期 | 结果过期或只获读取权却申请导出时拒绝，不返回原始路径 |
| **C23** 观测身份 | [DA1](ARCH_SIM_DOMAIN_DESIGN.md#data) → [AS3](ARCH_SIM_DOMAIN_DESIGN.md#assessment)、[ST3](ARCH_SIM_DOMAIN_DESIGN.md#study) | 物理样本、采集批次、重复号、频点、仪器与校准引用 | 独立样本数不能由行数推算，身份不明时阻断按板统计 |
| **C24** 有效数据集 | [DA3](ARCH_SIM_DOMAIN_DESIGN.md#data) → [AS1](ARCH_SIM_DOMAIN_DESIGN.md#assessment)、[AS2](ARCH_SIM_DOMAIN_DESIGN.md#assessment)、[AS3](ARCH_SIM_DOMAIN_DESIGN.md#assessment)、[MO3](ARCH_SIM_DOMAIN_DESIGN.md#model) | 来源、文件摘要、单位、端口、频率覆盖、质量标记和缺测 | 解析失败或缺来源则隔离；部分频带不能自动扩大成全带 |
| **C25** 受控证据引用 | [DA5](ARCH_SIM_DOMAIN_DESIGN.md#data) → [RV1](ARCH_SIM_DOMAIN_DESIGN.md#review)、[ST5](ARCH_SIM_DOMAIN_DESIGN.md#study) | 版本、依赖摘要、样本集合、敏感级别、失效状态及访问范围 | 引用过期或无权获取时不参与复核及训练，不回传敏感明细 |

### 评价、反馈与复核

| 条款与对象 | 发出 → 接收 | 除共同约束外必须交付 | 拒收或限制使用 |
|---|---|---|---|
| **C26** 配对结论 | [AS2](ARCH_SIM_DOMAIN_DESIGN.md#assessment) → [RV1](ARCH_SIM_DOMAIN_DESIGN.md#review) | 比较类型、左右对象和角色、相容条件、缺项、实际交集 | 不同候选未预先声明对照关系时拒绝，不能汇总为第三个候选 |
| **C27** 等效性结论 | [AS4](ARCH_SIM_DOMAIN_DESIGN.md#assessment) → [RV1](ARCH_SIM_DOMAIN_DESIGN.md#review)、[ST4](ARCH_SIM_DOMAIN_DESIGN.md#study)、[AN4](ARCH_SIM_DOMAIN_DESIGN.md#analysis) | 几何或电气类型、双方版本、交付摘要、用途、容差来源、实际差异、未验证项 | 仅有两份单独 PASS 或只做了几何校验时拒绝电气等效声明 |
| **C28** 性能评价 | [AS5](ARCH_SIM_DOMAIN_DESIGN.md#assessment) → [ST4](ARCH_SIM_DOMAIN_DESIGN.md#study)、[ST5](ARCH_SIM_DOMAIN_DESIGN.md#study)、[RV1](ARCH_SIM_DOMAIN_DESIGN.md#review) | 目标与算法版本、标称指标、有效性、应跑和实跑点、最坏工况 | 无效运行不能训练为负样本，缺角点时不得签发完整鲁棒结论 |
| **C29** 复核缺项 | [RV1](ARCH_SIM_DOMAIN_DESIGN.md#review) → [MO5](ARCH_SIM_DOMAIN_DESIGN.md#model)、[RU2](ARCH_SIM_DOMAIN_DESIGN.md#runtime)、[AS4](ARCH_SIM_DOMAIN_DESIGN.md#assessment)、[AS5](ARCH_SIM_DOMAIN_DESIGN.md#assessment)、[DA5](ARCH_SIM_DOMAIN_DESIGN.md#data)、[AS1](ARCH_SIM_DOMAIN_DESIGN.md#assessment)、[AS2](ARCH_SIM_DOMAIN_DESIGN.md#assessment)、[AS3](ARCH_SIM_DOMAIN_DESIGN.md#assessment) | 申请修订、声明、缺失证据、关联版本、原写者、补证期限与次数、关闭条件 | 缺项按原责任修订后重新提交，复核人不能代写原始事实 |
| **C30** 批准的基线 | [RV3](ARCH_SIM_DOMAIN_DESIGN.md#review) → [ST2](ARCH_SIM_DOMAIN_DESIGN.md#study)、[DE4](ARCH_SIM_DOMAIN_DESIGN.md#design)、[AS2](ARCH_SIM_DOMAIN_DESIGN.md#assessment) | 决定 ID、适用用途、被批准对象及版本、限制、有效期 | 用途不符、引用失效或未获批准时禁止作为正式基准 |
| **C31** 撤销或替换 | [RV4](ARCH_SIM_DOMAIN_DESIGN.md#review) → [ST1](ARCH_SIM_DOMAIN_DESIGN.md#study)、[ST2](ARCH_SIM_DOMAIN_DESIGN.md#study)、[AS2](ARCH_SIM_DOMAIN_DESIGN.md#assessment)、[DA5](ARCH_SIM_DOMAIN_DESIGN.md#data)、[RU2](ARCH_SIM_DOMAIN_DESIGN.md#runtime)、[DE4](ARCH_SIM_DOMAIN_DESIGN.md#design) | 原决定、受影响用途与依赖、原因、生效条件、可选继任引用 | 暂停依赖旧资格的新采用，标记受影响结果，禁止自动改用继任版本 |
| **C32** 指标明细 | [AS3](ARCH_SIM_DOMAIN_DESIGN.md#assessment) → [ST4](ARCH_SIM_DOMAIN_DESIGN.md#study)、[ST5](ARCH_SIM_DOMAIN_DESIGN.md#study)、[RV1](ARCH_SIM_DOMAIN_DESIGN.md#review) | 方法版本、样本与聚合规则、单位、有效频带、不确定度、输入摘要 | 指标缺少计算口径时退评价域，不能从报告截图补数 |

### 专项请求与受控例外

| 条款与对象 | 发出 → 接收 | 除共同约束外必须交付 | 拒收或限制使用 |
|---|---|---|---|
| **C33** 原生只读请求 | [MO1](ARCH_SIM_DOMAIN_DESIGN.md#model) → [RU2](ARCH_SIM_DOMAIN_DESIGN.md#runtime) | 受控源引用、对象范围、提取版本、只读约束 | 未获授权或目标会改写原件时拒绝，切换受控副本须重新确认摘要 |
| **C34** 独立检查请求 | [MO5](ARCH_SIM_DOMAIN_DESIGN.md#model) → [RU2](ARCH_SIM_DOMAIN_DESIGN.md#runtime) | 两侧输入引用、核验规则、隔离副本、禁止修改对象 | 检查器有权写源工程或无法独立取证时停止 |
| **C35** 分析有效性 | [AS1](ARCH_SIM_DOMAIN_DESIGN.md#assessment) → [ST3](ARCH_SIM_DOMAIN_DESIGN.md#study)、[RV1](ARCH_SIM_DOMAIN_DESIGN.md#review) | 计划与执行映射、覆盖记录、有效性、缺失原因 | 执行完毕但不收敛时要求补充分析，不产生合格性能标签 |
| **C36** 搜索范围 | [DE3](ARCH_SIM_DOMAIN_DESIGN.md#design) → [ST3](ARCH_SIM_DOMAIN_DESIGN.md#study)、[ST4](ARCH_SIM_DOMAIN_DESIGN.md#study) | 参数类型、单位、上下界、派生约束、锚点和冻结项 | 可行域为空或依赖冲突时退设计域，优化器不得自行放宽 |
| **C37** 转换请求 | [MO4](ARCH_SIM_DOMAIN_DESIGN.md#model) → [RU2](ARCH_SIM_DOMAIN_DESIGN.md#runtime) | 已冻结模型、转换器版本、容许损失、输出隔离要求 | 转换影响原模型或引入新简化时拒收，退回装配方 |
| **C38** 离线计算请求 | [AS3](ARCH_SIM_DOMAIN_DESIGN.md#assessment) → [RU2](ARCH_SIM_DOMAIN_DESIGN.md#runtime) | 重算或复用、历史输入及方法修订、目标版本、评价运行、预期产物或复用依据 | 只重评任务不得打开工程或启动商业求解器，缺数据退回分析 |
| **C39** 数据访问约束 | [DA5](ARCH_SIM_DOMAIN_DESIGN.md#data) → [RU5](ARCH_SIM_DOMAIN_DESIGN.md#runtime) | 受限元数据查询依据、当前产物及祖先的敏感性、保留状态、请求用途和出口类别 | 缺少来源标记或下游要求放宽继承级别时拒绝，不得由客户端自行脱敏放行 |
| **C40** 指定资源请求 | [DE3](ARCH_SIM_DOMAIN_DESIGN.md#design) → [TE4](ARCH_SIM_DOMAIN_DESIGN.md#technology) | 设计要求、材料与库标识、指定修订、使用条件、请求范围 | 按 C06 返回精确资源包。缺失、版本不符或超出适用范围时暂停绑定，不以最新库或默认材料代替 |

## 3. 容易引起循环或双写的边界

| 边界 | 先后关系与唯一决定权 |
|---|---|
| 能力与计划 | 先按 C19 查询已验证的能力，AN4 形成 C17，再由 RU1 核对本次真实环境。能力变化只能使计划阻塞或触发新修订，不能原地改变物理假设 |
| 候选与试验点 | C02、C07、C36 定义可行空间。C04 提议，C10 固定候选，C03 将候选绑定到试验点。新增试验点追加到有版本的矩阵，不能倒改已完成点 |
| 工程执行与数据 | 工具只写本次尝试的隔离目录。C20 是执行事实，C21 是当前代次认可的交接记录。两者一致后才能建立可消费的 C24。失败现场可隔离保存 |
| 模型与分析 | MO3 声明已表示的物理部分，MO4 声明实际交付内容，MO5 核对所交付对象，AN4 决定组合能否回答当前问题。修复交付错误须重新校验，不许在求解器中补改板级几何 |
| 规范化与比较 | DA3 说明一份数据是否完整，DA4 生成可追溯的派生结果。AS2 核对两份数据在指定问题下能否比较。频率网格相交不能单独证明全频带可比 |
| 数据与下轮模型 | C24 或 C11 只能成为后续模型修订的输入。耦合求解按迭代号关联上一次的输出，AN4 预先定义收敛和停止条件，禁止修订依赖自身 |
| 评价与批准 | C27、C28 的声明范围彼此独立。RV1 可通过 C29 要求补证，RV2 独立复核，RV3 才能给出 C30。C31 影响后续资格，原结果及旧决定保留 |

## 4. 用例与验收反例

下列编号列出关键交接。授权、版本和证据核验贯穿所有用例。条件不适用时须说明理由，不能把缺项默认为通过。

| 用例 | 关键交接 | 成功条件及应被拒绝的反例 |
|---|---|---|
| Allegro 原生零改动重建 | C33 → C08 → C10 → C18 → C12/C13 → C34 → C14 → C27 → C30 | 生成和比较隔离。必须能发现模板残留、短段缺失和局部线宽变化。仅批准几何用途，无需启动数值求解 |
| ADS 独立电路 | C10 → C12 → C17 → C20/C21 → C24 → C32/C28 | 电路模型可引用固定版本的原理图。缺少 PCB 不是错误。求解边界需明确元件和网络的有效范围 |
| HFSS 到 ADS | C15/C17 → C20/C21 → C24 → 按需 C11 → 新 C12 → 新 C17 | 固定网络版本、端口及参考面。连接器或夹具重复计入时拒绝装配，后续 ADS 的结果不得倒填上游运行 |
| 同设计跨后端比较 | C03 → 两条 C12/C17/C24 → C35 → C26 → C27 | 对照声明指定候选、可接受的模型差异和方法。两份无关 PASS 不得汇总成第三个候选 |
| 实测相关性 | C23/C24 → 按需 C11 → C26/C32 → C27 | 两块板三次测量保留两个实体、三次采集。按板或按观测加权必须取自 C03，不按文件行数猜测 |
| 制造鲁棒性与优化 | C07/C36 → C03 → 各试验点独立取证 → C35/C28 → C04 → 新 C10 | 预期点与实际点逐项核对。缺失角点不能从分母删除。求解无效不得标成性能不合格用于训练 |
| 仅改阈值 | 新 C02 → 复验 C24 → C38 → C32/C28 → 新决定 | 数据和算法仍适用时复用已验证指标，建立新的评价运行。所需频带扩大时必须先补数据 |
| 任务中止或接管 | C21 核对原运行 → 运行域验证隔离与资源 → 新尝试 → 新 C20/C21 | 延迟返回的旧 PASS 只能保留为诊断。旧执行者不能更新已移交的运行或释放新锁 |

## 5. 变更与复验

变更条款时按发出方查所有接收方，再沿接收域的输出查依赖者。对仅改变表示的兼容修改做旧版读取和往返验证。改变单位、物理定义、状态含义或默认策略时，按不兼容变更处理并保留历史解释。无法确认影响范围时暂停受影响的用途，其他已证实不依赖该项的分支可以继续。

每条正式契约在生效前至少具备一个有效样例、一个应拒绝样例、实现锚点、适用版本及独立复核记录。优先用[边界审查中的 F1–F3](ARCH_SIM_DOMAIN_BOUNDARY_ANALYSIS.md)检验 C21、C26、C23。不得以本表行数或文档完整代替运行验收。
