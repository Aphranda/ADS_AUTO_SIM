# 仿真自动化平台 · 九域架构

当前分支只维护文档。先确定职责、交接与验收条件，后续按用例引入代码。**[大型项目 AI 协作管理体系 · 第二版（DOCX）](docs/standards/STANDARDS_PROJECT_MANAGEMENT_SYSTEM_ARCHITECTURE.docx)** 是独立于具体项目的通用指导文件。本页说明它在本项目中的应用。

## 九域导航

| 主域 | 类型 | 核心问题 | 子域数 |
|---|---|---|---:|
| [STUDY 研究](docs/domains/study/README.md) | 工程 | 要回答什么问题，什么证据算充分？ | 5 |
| [DESIGN 设计](docs/domains/design/README.md) | 工程 | 要做成什么，哪些量可以改？ | 4 |
| [MODEL 建模](docs/domains/model/README.md) | 工程 | 用什么物理表示实现设计，它能代表哪些对象？ | 5 |
| [ANALYSIS 分析](docs/domains/analysis/README.md) | 工程 | 如何对指定对象获取可解释、可比较的物理量？ | 4 |
| [ASSESSMENT 评价](docs/domains/assessment/README.md) | 工程 | 证据是否可用、可比，支持哪些定量结论？ | 5 |
| [TECHNOLOGY 技术资源](docs/domains/technology/README.md) | 基础 | 哪些工程资源可以被引用，适用条件是什么？ | 4 |
| [RUNTIME 运行](docs/domains/runtime/README.md) | 基础 | 谁能在何处执行，哪一次尝试有效？ | 5 |
| [DATA 数据](docs/domains/data/README.md) | 基础 | 数据来自何处、对应什么对象、经历过何种处理？ | 5 |
| [REVIEW 独立复核](docs/domains/review/README.md) | 复核 | 允许把哪项结论用在什么对象和范围？ | 4 |

**阅读示例**　评审一对差分线能否进入 HFSS 对比，先查 MODEL 的独立回读事实，再查 ASSESSMENT 的几何判定，最后查 ANALYSIS 的计划前置条件与 RUNTIME 的执行准入。几何与电气结论分别验证。尚缺的交接路径见[依赖审查](docs/arch/reviews/ARCH_SIM_CONTRACT_GRAPH_ANALYSIS.md)。

## 九份架构依据

| 用途 | 文件 |
|---|---|
| 五份核心设计 | [顶层架构](docs/arch/reviews/ARCH_SIM_PLATFORM_ARCHITECTURE.md) · [领域授权](docs/arch/reviews/ARCH_SIM_DOMAIN_DESIGN.md) · [交接矩阵](docs/arch/reviews/ARCH_SIM_DOMAIN_CONTRACT_DESIGN.md) · [平台治理与验收边界](docs/arch/reviews/ARCH_SIM_GOVERNANCE_DESIGN.md) · [CLI、MCP、Skill 接入](docs/arch/reviews/ARCH_SIM_INTERFACE_DESIGN.md) |
| 当前审查 | [九域职责与依赖审查](docs/arch/reviews/ARCH_SIM_CONTRACT_GRAPH_ANALYSIS.md) |
| 技术与历史 | [三平台路线](docs/arch/ARCH_CADENCE_ADS_ANSYS_PROPOSAL.md) · [八域快照](docs/arch/reviews/ARCH_SIM_EIGHT_DOMAIN_DESIGN.md) · [边界反例](docs/arch/reviews/ARCH_SIM_DOMAIN_BOUNDARY_ANALYSIS.md) |

## 当前工作范围

- 九个主域和 41 个子域按评审稿组织。各域目录提供导航、候选交接与反例。C01–C40 尚未正式生效，领域索引不替代定义。
- [五组交接判例](docs/arch/reviews/ARCH_SIM_HANDOFF_CASES.md)列出几何准入、重评回执、首次分级、送审退回和撤销传播的预期结果。矩阵与收发索引已按判例修订，仍待实现验证和独立复核。
- 本项目的 BRD、工程、STEP、原始运行材料与可还原设计的数据只保存在受控本地，不得推送。不得通过报告、截图或压缩文件规避限制。

## 版本与引用

本分支基于 `63a9e1e`。原版体系文件可从该提交的同一路径读取。九份架构依据沿用原路径，旧实现、工作流与登记表的引用改为 `63a9e1e:路径`，末尾可附行号。历史材料中的执行结果及“现行”描述仅指当时的原项目。

代码、工具、项目资产与其他旧资料保留在主线。本分支只含文档和原有的 Git 忽略规则。**回传时应按需选取文档，整分支合并会同时移除主线的旧实现。**
