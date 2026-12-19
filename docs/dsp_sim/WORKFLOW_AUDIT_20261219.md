# 27 条工作流资格复核

## 0. 上次结论复议

登记检查 PASS 仅说明入口和清单结构满足当前检查器。此前把 W22–W26 直接称作完整工作流，遗漏了恢复、取消和逐步凭证要求。以下以管理体系正式资格和最近运行两个维度复核。

## 1. 范围与判据

截至 2026-12-19T12:11:33+08:00，按[项目管理体系 §6.1–6.10、§7.1](../standards/STANDARDS_PROJECT_MANAGEMENT_SYSTEM_ARCHITECTURE.docx)、[仓库契约 §0c、§0](../WORKFLOWS.md)和[项目验收](ACCEPTANCE.md)检查 [27 个注册项](../../config/workflows.json)。**完整 WorkflowSpec 资格为 0/27，登记结构为 27/27。** 单一判定工具可保留为独立工具，未取得工作流资格不表示工具不可用。

| 体系要求 | 现状及判定 |
|---|---|
| 判型与规格 | 有 ID 键和七个本地字段。清单 schema_version 不能代替各项 version。全部缺显式 preconditions、steps、transport 和 receipt_schema。 |
| 步骤与恢复 | [调度器](../../tools/workflows/run_workflow.py)按单个子进程执行后才写最终 JSON。未提供统一的状态文件、步骤游标、独占执行和校验后续跑。个别脚本记录过程，但调度层无法按步骤恢复。 |
| 证据 | 已记录命令、耗时、部分输出、产物和检查。未统一绑定逐步响应、哈希、资源 ID、输入及工具版本。现有摘要不足以证明全部达到 E3。 |
| 安全与版本 | 有总超时。没有统一的取消点、补偿记录、终止后资源释放检查和版本失配拒绝机制。复制副本有助于保护源板，不能代替恢复。 |
| 失败处置 | 部分门禁缺文件会失败。部分只检查非空文件或汇总字段。调度器将子进程错误统一映射为 4，不能完整区分环境错误和证据缺失。 |

## 2. 执行方法

以各 ID 最新修改的 wf_*.json 作为最近调度情况。无回执只表示本次未找到该记录。复跑 check_all.py --no-smoke、W3、W16–W20，结合本次已运行的 W22、W23、W25、W26。其他条目只追查已有证据。未发起新的高负载 AEDT 求解。下表点击 ID 查看入口，点击运行状态查看回执。所有行均受第 1 节共同缺口约束。

## 3. 逐项判定

| ID 与用途 | 建议定位 | 最近调度 | 正式资格 | 依据与待补项 |
|---|---|---|---|---|
| [W0](../../tools/contracts/check_contracts.py) 契约检查 | 验收工具 | [PASS](../../projects/dsp_cpwg_baseline/runs/wf_w0_contracts_20261219-120749.json) | 未达标 | 本轮离线复测通过。能检查约定，不能验证当前 AEDT 许可或模型求解。 |
| [W1](../../tools/hfss/smoke_hfss3dlayout.py) HFSS 冒烟 | 工具冒烟 | [PASS](../../projects/dsp_cpwg_baseline/runs/wf_w1_smoke_20261212-083923.json) | 未达标 | 12 月 12 日有成功记录。本轮跳过 AEDT 冒烟。目录中的 W1 写的是建模，注册项实际为冒烟，两者须拆开。 |
| [W2](../../tools/hfss/run_baseline_auto.py) 建模求解导出 | 主流程 | [FAIL](../../projects/dsp_cpwg_baseline/runs/wf_w2_build_solve_export_20261212-021930.json) | 未达标 | 旧判据未接纳 exported。现行 6 项重放通过，但 2 个端口却使用 .s4p 后缀。要解析矩阵、频点和真实收敛记录。 |
| [W3](../../tools/score_diff_cpwg_skrf.py) 混合模评分 | 验收工具 | [FAIL](../../projects/dsp_cpwg_baseline/runs/wf_w3_score_20261219-120851.json) | 未达标 | 对 diff_67g_w8p5 的复评分正确拒收。G4 最差 Sdd21 为 −7.40 dB，限值 −3 dB。评分器返回 4，配置却允许两种判定，需拆分运行和样本结论。 |
| [W4](../../tools/workflows/run_candidates.py) 候选扫描 | 批处理 | 无回执 | 未达标 | 未见调度回执。清单仅要求至少 1 行，子脚本接受 PASS 或 FAIL 作为已评分。须对齐候选清单并记录逐项进度。 |
| [W5](../../tools/workflows/run_board_intake.py) 板卡导入 | 主流程 | [PASS](../../projects/dsp_cpwg_baseline/runs/wf_w5_board_intake_20261212-111637.json) | 未达标 | 历史报告含 52 对，门槛只要求至少 10 对。应对照目标网表，绑定实际 AEDB 版本。 |
| [W6](../../tools/workflows/make_receipt.py) 凭证汇总 | 证据工具 | [PASS](../../projects/dsp_cpwg_baseline/runs/wf_w6_receipt_20261212-003139.json) | 未达标 | 既有 receipt 对应评分 FAIL，凭证完整性 PASS。已记录文件哈希，仍需将复核身份、输入及正式资格分开。 |
| [W7](../../tools/workflows/audit_system.py) 体系自检 | 验收工具 | [PASS](../../projects/dsp_cpwg_baseline/runs/wf_w7_system_audit_20261219-120759.json) | 未达标 | 本轮 234 项检查通过。索引中只有 19 个工作流，当前检查未拦截新增条目漏登。 |
| [W8](../../tools/workflows/run_layout_build.py) 布局生成 | 主流程 | [PASS](../../projects/dsp_cpwg_baseline/runs/wf_w8_layout_build_20261212-091248.json) | 未达标 | 有步骤记录和布局、DXF 检查。清单只声明汇总 JSON，须把布局和 DXF 纳入产物核查。 |
| [W9](../../tools/workflows/run_core_pair_models.py) 核心对建模 | 批处理 | [PASS](../../projects/dsp_cpwg_baseline/runs/wf_w9_core_pairs_20261212-125252.json) | 未达标 | 既有结果选择 8 对，参数 top=12 是上限。缺逐对恢复点及完整目标网清单比对。 |
| [W10](../../tools/workflows/run_lane_goldens.py) 八通道参考模型 | 批处理 | [PASS](../../projects/dsp_cpwg_baseline/runs/wf_w10_lane_goldens_20261212-132901.json) | 未达标 | 原记录 8/8。需要绑定每通道源板、输出指纹和逐通道恢复位置。 |
| [W11](../../tools/workflows/golden_solve.py) 参考模型求解 | 主流程 | 无回执 | 未达标 | 缺 golden_solve.json，入口以非空 S4P 判成功。需检查来源、矩阵维数、频点、收敛和旧结果污染。 |
| [W12](../../tools/workflows/run_param_channel.py) 参数通道扫描 | 批处理 | 无回执 | 未达标 | 独立汇总记录显示 3/3 solved，未找到对应调度回执。不可据此认定当前默认 base 执行成功。 |
| [W13](../../tools/workflows/check_log_conventions.py) 日志检查 | 验收工具 | [PASS](../../projects/dsp_cpwg_baseline/runs/wf_w13_log_conventions_20261219-120749.json) | 未达标 | 离线复测通过。格式合规无法证明每步保留原始响应、输入指纹和版本。 |
| [W14](../../tools/workflows/check_script_registry.py) 脚本登记 | 验收工具 | [PASS](../../projects/dsp_cpwg_baseline/runs/wf_w14_script_registry_20261219-120749.json) | 未达标 | 本轮登记通过。run_workflow.py 仍归类 maintenance 且 production_allowed=false，与体系对入口判型要求有差距。 |
| [W15](../../tools/workflows/check_workflow_registry.py) 工作流登记 | 验收工具 | [PASS](../../projects/dsp_cpwg_baseline/runs/wf_w15_workflow_registry_20261219-120749.json) | 未达标 | 本轮 27 条结构检查通过，W11 产物缺失只报警。没有检查管理体系第 6.10 节的恢复、安全、版本等条件。 |
| [W16](../../tools/workflows/audit_param_semantics.py) 基线与参数语义 | 验收工具 | [FAIL](../../projects/dsp_cpwg_baseline/runs/wf_w16_param_semantics_20261219-120810.json) | 未达标 | 本轮触发 P-04。param_model_lane.py 被识别为同时读 EDB 和接收生成参数，需核实混用边界，不能据此直接认定几何失真。 |
| [W17](../../tools/workflows/check_param_model_constraints.py) 建模约束 | 验收工具 | [PASS](../../projects/dsp_cpwg_baseline/runs/wf_w17_param_constraints_20261219-120810.json) | 未达标 | 本轮静态检查通过。不能替代具体板的原生 DRC 或传输验证。 |
| [W18](../../tools/workflows/test_param_metrics.py) 度量自测 | 测试工具 | [FAIL](../../projects/dsp_cpwg_baseline/runs/wf_w18_metric_selftest_20261219-120811.json) | 未达标 | D_neighbour 下 base_to_gen 为 0.30000 mm，期望 0。另两项 4/4 通过。需先明确邻线是否属于比较集合。 |
| [W19](../../tools/workflows/run_allegro_gnd.py) 矩形铺地 | 主流程 | [PASS](../../projects/dsp_cpwg_baseline/runs/wf_w19_gnd_rect_20261219-120853.json) | 未达标 | 本轮独立运行通过。板级 REVIEW，遗留 17 条，新增 0。应登记 BRD 和重开审查报告。 |
| [W20](../../tools/workflows/run_allegro_gnd.py) 随形铺地 | 主流程 | [PASS](../../projects/dsp_cpwg_baseline/runs/wf_w20_gnd_conformal_20261219-120919.json) | 未达标 | 本轮独立运行通过。板级 REVIEW，遗留 17 条，新增 0。需绑定轮廓与孔位清单。 |
| [W21](../../tools/workflows/run_allegro_gnd.py) 双模式铺地 | 批处理 | [PASS](../../projects/dsp_cpwg_baseline/runs/wf_w21_gnd_both_20261218-223702.json) | 未达标 | 12 月 18 日两种边界均无新增违规。两分支需分别记录输入指纹、恢复点与完成凭证。 |
| [W22](../../tools/workflows/audit_hfss_board.py) HFSS 几何回读 | 验收工具 | [PASS](../../projects/dsp_cpwg_baseline/runs/wf_w22_hfss_geometry_20261219-113819.json) | 未达标 | 读取历史回读文件，核对 80 孔、96 段和 384 球。未重新打开 HFSS，缺回读记录与当前 AEDT 文件的同版证明。 |
| [W23](../../tools/workflows/audit_hfss_board.py) 服务器包 | 验收工具 | [PASS](../../projects/dsp_cpwg_baseline/runs/wf_w23_hfss_archive_20261219-113819.json) | 未达标 | 35 个工程、43 个哈希通过。verified=false，逐工程重开待办不阻止压缩包通过。迁移验收应另列。 |
| [W24](../../tools/workflows/audit_hfss_board.py) RX1 结果 | 验收工具 | 无回执 | 未达标 | 未有真实 S4P 和收敛数据的调度回执。临时测试样例仅验证检查逻辑。不能宣告整板已打通。 |
| [W25](../../tools/workflows/run_allegro_native.py) Allegro 预览 | 查询步骤 | [PASS](../../projects/dsp_cpwg_baseline/runs/wf_w25_allegro_preview_20261219-115656.json) | 未达标 | 本轮原生读取 4140 个对象，定位 17 处 Neck。适合作为 W26 前置步骤，应把源板及选取清单的哈希传给修改阶段。 |
| [W26](../../tools/workflows/run_allegro_native.py) Allegro 副本 | 主流程 | [PASS](../../projects/dsp_cpwg_baseline/runs/wf_w26_allegro_variant_20261219-120107.json) | 未达标 | 矩形和随形副本均已重开、DRC 清零、Extracta 复核。需将规则、源板、输出和独立复核绑定，并可从修改后继续审查。 |

## 4. 质量门

本轮[离线收口](../../projects/dsp_cpwg_baseline/runs/check_all.json)通过，覆盖 W0、W14、W15、W13、W7。W1 未复跑。最新调度统计为 PASS 19 条、FAIL 4 条、无回执 4 条。W3、W16、W18 的 FAIL 表示检查对象或测试用例未通过，需单独判断检查器行为。W2 使用历史回执，按新版配置只重放了门禁。

## 5. 偏差与残余

证据索引快照只覆盖 W0–W18。HFSS 的连接器装配、锡球、母版、分对生成、求解及迁移重开仍是独立脚本。W22–W24 仅审核若干产物，没有覆盖这些动作的调度、恢复和取消。W19/W20 本次复跑各新增一个时间戳目录。原生编辑示例固定旧版 run_id，不自动切换源板。

## 6. 凭证

[审核快照](WORKFLOW_AUDIT_20261219.json)保留每条入口和最近记录的 SHA256、判定、目录索引覆盖与 W2 重放细节。快照用于追溯本轮检查，不追认旧运行当时使用的代码版本。[W3 本次评分](../../projects/dsp_cpwg_baseline/results/w3_score_20261219-120851_score.json)可与[W6 既有凭证](../../projects/dsp_cpwg_baseline/receipts/diff_67g_w8p5.receipt.json)对照。

## 7. 整改优先级

1. 先堵住 W2/W11 的错误放行。检查导出格式、端口数、收敛记录和来源指纹。W3/W6 分离运行、样本、凭证三种状态。
2. 用 W25→W26 验证首条可恢复主流程。依次预检、预览、修改副本、重开、DRC、独立铜层复核、归档。每步写结果、版本和哈希，测试中断恢复、重复执行、版本变化拒绝与取消后释放资源。
3. 按同一规范处理板级装配、1 GHz 导出、服务器生成与迁移重开。每个项目单独留进度。W22–W24 保持独立复核。
4. 处理 W16 的 P-04 和 W18 邻线口径，补足证据索引，并使 W15 分开输出登记结果与体系资格。

## 8. 收口

27 项均已检查，缺失回执没有按成功计入。此次为审核，未改写历史判定或放宽门槛。正式验收仍需整改后按体系独立复核。
