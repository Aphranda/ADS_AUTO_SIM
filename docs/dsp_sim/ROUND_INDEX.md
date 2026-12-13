# 轮次报告索引（ROUND INDEX，自动生成）

Status: Active
Domain: DSP_SIM / LOG
Canonical: `docs/dsp_sim/ROUND_INDEX.md`
Related: `docs/dsp_sim/LOG_CONVENTIONS.md`、`docs/REPORT_TEMPLATE.md`、`docs/dsp_sim/EVIDENCE_INDEX.md`
Last updated: 2026-12-13
Owner: DSP_SIM

> 由 `tools/workflows/build_round_index.py` 生成，**勿手改**。
> 历史报告按 D-LOG-01 祖父级豁免（不重写），本索引只负责"能查到"。
> 共 **130** 份报告 / **42** 个轮次；符合模板 **0** 份（其余为旧格式）。
> 结论以 `PARAM_MODELING.md` 与 `EVIDENCE_INDEX.md` 为准，本表只做导航。

## 1. 全部报告

| 轮 | 类型 | 文件 | 标题 | 一句话结论 | 证据数 | 模板 |
|---|---|---|---|---|---|---|
| 01 | REPORT | `ROUND_01_REPORT.md` | ROUND 01 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：建立仓库级六体系骨架（汇报模板、工作流目录、工具契约与冒烟门、证据与复核规则），并用 800G 基线做首个实例收口。 | 4 | ⚠️ |
| 01 | SOLVE | `ROUND_01_SOLVE_REPORT.md` | 攻坚目标 ROUND 01 汇报（子代理复核：R60 撤回，真因是端口几何/网格） | 1. Ports Requested: None 是 validate_full_design(ports=None) 的入参回显， | 0 | ⚠️ |
| 01 | PARAM | `ROUND_01_PARAM_REPORT.md` | ROUND 01 汇报（新一轮：板卡真实几何 → 参数化提取） | 上一轮目标是六体系骨架，已完成并验收（docs/dsp_sim/ACCEPTANCE.md，check_all 三关全绿）。 | 0 | ⚠️ |
| 01 | GOLDEN | `ROUND_01_GOLDEN_REPORT.md` | 长期目标 ROUND 01 汇报（DSP 差分 1:1 参数化） | 新目标：以 DSP（800G_87803_1291434）差分为唯一实例，逐步把参数化建模做到 1:1： | 0 | ⚠️ |
| 02 | REPORT | `ROUND_02_REPORT.md` | ROUND 02 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：修 4 端口基线，拿到 s4p 与 Zdiff。 | 4 | ⚠️ |
| 02 | SOLVE | `ROUND_02_SOLVE_REPORT.md` | 攻坚目标 ROUND 02 汇报（第二子代理复核：端口对象失效，Reference 为空） | - Ports Requested: None 是假象（baseline 也这么打印，但能导出 s4p）→ R60 继续作废； | 0 | ⚠️ |
| 02 | PARAM | `ROUND_02_PARAM_REPORT.md` | 长期目标 ROUND 02 汇报 | 用板卡 TOP 层真实参数建模：w = 9.65 mil、边距 9.35 mil（中心距 19 − 线宽 9.65）、长度 25 mm， | 1 | ⚠️ |
| 02 | GOLDEN | `ROUND_02_GOLDEN_REPORT.md` | 长期目标 ROUND 02 汇报（全板 1:1 的根因定位） | 1. GND@TOP 铺铜诊断：97 个图元、无 void，其中 4 个多边形面积超差； | 0 | ⚠️ |
| 03 | REPORT | `ROUND_03_REPORT.md` | ROUND 03 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：用可复跑的路径拿到一个全波阻抗数，校准“供应商表 vs 二维解”的分歧。 | 3 | ⚠️ |
| 03 | SOLVE | `ROUND_03_SOLVE_REPORT.md` | 攻坚目标 ROUND 03 汇报（端口删除 API 不对，重建未发生） | 复制工程（.aedt + .aedb 一起）后： | 0 | ⚠️ |
| 03 | PARAM | `ROUND_03_PARAM_REPORT.md` | 长期目标 ROUND 03 汇报 | 结论：板卡差分目标以 93/95 ohm 为主；100 ohm 只出现在 6 条“其他”网络上。 | 0 | ⚠️ |
| 03 | GOLDEN | `ROUND_03_GOLDEN_REPORT.md` | 长期目标 ROUND 03 汇报（按边遍历：尝试、失败、回退） | 实现 tessellate_polygon 的按边遍历版本： | 0 | ⚠️ |
| 04 | REPORT | `ROUND_04_REPORT.md` | ROUND 04 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：让“工作流”从文档变成可执行物；把 E 盘（移动硬盘，易掉盘）的工作区迁到 D 盘；清理仓库根目录。 | 3 | ⚠️ |
| 04 | SOLVE | `ROUND_04_SOLVE_REPORT.md` | 攻坚目标 ROUND 04 汇报（端口已删除成功；按网络建端口失败） | ports before: ['P1_N','P1_P','P2_N','P2_P'] | 0 | ⚠️ |
| 04 | PARAM | `ROUND_04_PARAM_REPORT.md` | 长期目标 ROUND 04 汇报 | 判据：TOP 参数用现有两层叠层（L2 参考）算出来正好是 ~100 ohm，而板卡 CL/D1_TX 目标是 93/95 ohm。 | 0 | ⚠️ |
| 04 | GOLDEN | `ROUND_04_GOLDEN_REPORT.md` | 长期目标 ROUND 04 汇报（弧段细分第二版：部分正确、仍不合格，已回退） | 按"哨兵是标记不是顶点"的思路重写 tessellate_polygon， | 0 | ⚠️ |
| 05 | REPORT | `ROUND_05_REPORT.md` | ROUND 05 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：拿到差分支路的全波 Zdiff，并修掉“假挂起”的工程缺陷。 | 7 | ⚠️ |
| 05 | SOLVE | `ROUND_05_SOLVE_REPORT.md` | 攻坚目标 ROUND 05 汇报（边扫描建端口：超时，未完成） | try_edge_port.py：打开端口已清空的 TX1_ports3.aedt，枚举走线对象，对边号 1..N 逐个 | 0 | ⚠️ |
| 05 | PARAM | `ROUND_05_PARAM_REPORT.md` | 长期目标 ROUND 05 汇报 | un_baseline_auto 支持 --signal-layer/--ref-layer（默认取叠层 geometry），不再硬编码 TOP/L2； | 0 | ⚠️ |
| 05 | GOLDEN | `ROUND_05_GOLDEN_REPORT.md` | 长期目标 ROUND 05 汇报（弧段细分第三版：结构对了，方向判错了） | 对 6545 mm² 的 GND 铺铜做结构检查： | 0 | ⚠️ |
| 06 | REPORT | `ROUND_06_REPORT.md` | ROUND 06 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：把“候选扫描”从文档变成可跑工作流，并用它验证供应商阻抗表。 | 2 | ⚠️ |
| 06 | SOLVE | `ROUND_06_SOLVE_REPORT.md` | 攻坚目标 ROUND 06 汇报（端口几何 API 摸清；下一步改为"重建即验参考"） | modeler attrs: ['_init_prims', '_primitives', 'cleanup_objects', | 0 | ⚠️ |
| 06 | PARAM | `ROUND_06_PARAM_REPORT.md` | 长期目标 ROUND 06 汇报 | 新增 	ools/extract/measure_gap.py：对 51 个差分对计算中线间距（中位与最小）与推算边距，输出 evidence/gap_measured.json。 | 0 | ⚠️ |
| 06 | GOLDEN | `ROUND_06_GOLDEN_REPORT.md` | 长期目标 ROUND 06 汇报（方向判定第四版：无改善，回退） | 第四版：对每个弧的两个候选扫掠各采样，取 3/4 点离 arc.midpoint 更近者。 | 0 | ⚠️ |
| 07 | REPORT | `ROUND_07_REPORT.md` | ROUND 07 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：完成 REFACTOR_PLAN 的 B1 —— 把两个正式脚本迁到 layout_ops，消除同一操作的重复实现。 | 2 | ⚠️ |
| 07 | SOLVE | `ROUND_07_SOLVE_REPORT.md` | 攻坚目标 ROUND 07 汇报（端口的秒级回读通路摸清） | --- before: ports=[] | 0 | ⚠️ |
| 07 | PARAM | `ROUND_07_PARAM_REPORT.md` | 长期目标 ROUND 07 汇报 | （gap_min 为负值是因为两线在过孔/汇合处中线重合，不采用。） | 0 | ⚠️ |
| 07 | GOLDEN | `ROUND_07_GOLDEN_REPORT.md` | 长期目标 ROUND 07 汇报（全板 1:1 打通：908/908 PASS） | 对那个 6545 mm² 的铺铜，同时读三个量： | 2 | ⚠️ |
| 08 | REPORT | `ROUND_08_REPORT.md` | ROUND 08 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：把一次性探针移出工作流路径，让 tools/hfss/ 顶层只剩正式脚本。 | 2 | ⚠️ |
| 08 | SOLVE | `ROUND_08_SOLVE_REPORT.md` | 攻坚目标 ROUND 08 汇报（子代理 agent-7 调研 + 一次快速实验） | 在无端口的 TX1_ports3.aedt 上： | 0 | ⚠️ |
| 08 | PARAM | `ROUND_08_PARAM_REPORT.md` | 长期目标 ROUND 08 汇报（DXF 路线） | 1. 安装 ezdxf 1.4.5 到 .deps； | 0 | ⚠️ |
| 08 | GOLDEN | `ROUND_08_GOLDEN_REPORT.md` | 长期目标 ROUND 08 汇报（8 条 DSP 出线 golden 全部生成并通过约束门） | 新增 tools/workflows/run_lane_goldens.py（注册为 W10）： | 1 | ⚠️ |
| 09 | REPORT | `ROUND_09_REPORT.md` | ROUND 09 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：把三轮踩过的坑固化成可执行的技能卡，并验证卡里的命令确实能跑。 | 1 | ⚠️ |
| 09 | SOLVE | `ROUND_09_SOLVE_REPORT.md` | 攻坚目标 ROUND 09 汇报（确认 EDB 建端口是唯一有"参考面"的路径） | 1. 仓库 src/simads/hfss/ports.py:378-429 已在用 EDB 建端口，调用形态： | 0 | ⚠️ |
| 09 | PARAM | `ROUND_09_PARAM_REPORT.md` | 长期目标 ROUND 09 汇报 | 尝试用 pyaedt 从 D:\Work\DSP\DSP.aedt 脚本化导出 DXF： | 0 | ⚠️ |
| 09 | GOLDEN | `ROUND_09_GOLDEN_REPORT.md` | 长期目标 ROUND 09 汇报（过孔打通：padstack 实例，R38 关闭） | 这块板卡的 EDB 里根本没有 via 图元： | 1 | ⚠️ |
| 10 | REPORT | `ROUND_10_REPORT.md` | ROUND 10 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：B2 归档 3D Modeler 脚本；用 2 mm 模型量化 launch 对 SDD11 的贡献。 | 3 | ⚠️ |
| 10 | SOLVE | `ROUND_10_SOLVE_REPORT.md` | 攻坚目标 ROUND 10 汇报（突破：EDB 建端口 → ValidateCircuit=1， | 1. 复制板卡 EDB 到 golden/run/edb_ports/（源文件只读、未改动）； | 0 | ⚠️ |
| 10 | PARAM | `ROUND_10_PARAM_REPORT.md` | 长期目标 ROUND 10 汇报 | TU-933+…xlsx 第 19 行起给出三套方案（同一客户要求，三种推荐布线）： | 0 | ⚠️ |
| 10 | GOLDEN | `ROUND_10_GOLDEN_REPORT.md` | 长期目标 ROUND 10 汇报（过孔直径来源修正，R44 关闭） | PadstackInstance 上能拿到 padstack_definition（如 VIA_HDI-12D6-1-4）， | 1 | ⚠️ |
| 11 | REPORT | `ROUND_11_REPORT.md` | ROUND 11 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：判定 SCD21 恶化是物理不对称还是数值误差。 | 2 | ⚠️ |
| 11 | SOLVE | `ROUND_11_SOLVE_REPORT.md` | 攻坚目标 ROUND 11 汇报（体系化：把攻坚路径固化成 W11 工作流） | 按"每轮收口要进体系"的要求，把这条攻坚路径写成工作流 W11： | 2 | ⚠️ |
| 11 | PARAM | `ROUND_11_PARAM_REPORT.md` | 长期目标 ROUND 11 汇报 | L1 9.3/9.7 mil、25 mm、变体叠层 Dk=3.3： | 0 | ⚠️ |
| 11 | GOLDEN | `ROUND_11_GOLDEN_REPORT.md` | 长期目标 ROUND 11 汇报（golden 建模第一关：缺端口） | 新增 tools/workflows/build_golden_model.py（golden 求解第一步）： | 0 | ⚠️ |
| 12 | REPORT | `ROUND_12_REPORT.md` | ROUND 12 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：消掉候选扫描里 ~1 Ω 的收敛偏差，给出可引用的 Zdiff 表。 | 0 | ⚠️ |
| 12 | SOLVE | `ROUND_12_SOLVE_REPORT.md` | 攻坚目标 ROUND 12 汇报（裁切模型求解超时，作业已终止） | - 在 golden/run/cutout/TX1.aedb（1252 → 24 图元、ValidateCircuit=1、0 错误）上 | 1 | ⚠️ |
| 12 | PARAM | `ROUND_12_PARAM_REPORT.md` | 长期目标 ROUND 12 汇报 | 1. apply_stackup 现在会调用 verify_stackup_materials，材料 er 与配置不符时直接抛错； | 0 | ⚠️ |
| 12 | GOLDEN | `ROUND_12_GOLDEN_REPORT.md` | 长期目标 ROUND 12 汇报（端口补齐，R46 关闭） | copy_board_geometry.py 新增端口生成： | 1 | ⚠️ |
| 13 | REPORT | `ROUND_13_REPORT.md` | ROUND 13 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：① 67 GHz 全波结果；② 建立“板卡差分对 → 参数表 → 参数化模型”的通路。 | 3 | ⚠️ |
| 13 | SOLVE | `ROUND_13_SOLVE_REPORT.md` | 攻坚目标 ROUND 13 汇报（按你的要求：SVG 输出信号层 + 参考层，模型是 cutou | 用裁切后的模型（golden/run/cutout/TX1.aedb）重新导出几何并渲染，同时包含： | 1 | ⚠️ |
| 13 | PARAM | `ROUND_13_PARAM_REPORT.md` | 长期目标 ROUND 13 汇报 | 找到并对 D:\Work\DSP\DSP.aedt 运行了仓库自带工具： | 0 | ⚠️ |
| 13 | GOLDEN | `ROUND_13_GOLDEN_REPORT.md` | 长期目标 ROUND 13 汇报（端口关闭后：参考地平面创建失败） | build_golden_model.py 重跑： | 0 | ⚠️ |
| 14 | REPORT | `ROUND_14_REPORT.md` | ROUND 14 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：把“结论必须有证据”从口号变成可执行的收口动作（六体系最后一块：证据与验收）。 | 0 | ⚠️ |
| 14 | SOLVE | `ROUND_14_SOLVE_REPORT.md` | 攻坚目标 ROUND 14 汇报（定位到：求解启动后不占 CPU —— 疑似许可/网格初始化） | C opened 7.3 s | 0 | ⚠️ |
| 14 | PARAM | `ROUND_14_PARAM_REPORT.md` | 长期目标 ROUND 14 汇报 | 新增 tools/extract/params_to_layout.py：把 EDB 提取的 diff_pairs_params.json 转成 | 0 | ⚠️ |
| 14 | GOLDEN | `ROUND_14_GOLDEN_REPORT.md` | 长期目标 ROUND 14 汇报（地平面跳过成功；多边形创建被 gRPC 拦住） | 发现 layout.py 支持 metadata.suppress_default_reference_ground_plane， | 1 | ⚠️ |
| 15 | REPORT | `ROUND_15_REPORT.md` | ROUND 15 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：补齐候选 receipt（R17）；给六体系本身加一个可复跑的自检。 | 1 | ⚠️ |
| 15 | SOLVE | `ROUND_15_SOLVE_REPORT.md` | 攻坚目标 ROUND 15 汇报（环境级阻塞：连已知可解的冒烟模型也卡住） | 用已知可解的冒烟脚本（历史上 57 s 完成）重跑： | 0 | ⚠️ |
| 15 | PARAM | `ROUND_15_PARAM_REPORT.md` | 长期目标 ROUND 15 汇报 | 新增 tools/workflows/run_board_intake.py（W5 板卡导入与参数化），链式执行三步： | 1 | ⚠️ |
| 15 | GOLDEN | `ROUND_15_GOLDEN_REPORT.md` | 长期目标 ROUND 15 汇报（COM 传输探测） | 最小探测（新建 3D Layout 工程、检查 oeditor）： | 0 | ⚠️ |
| 16 | REPORT | `ROUND_16_REPORT.md` | ROUND 16 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：给 67 GHz 模型加入铜箔粗糙度，评估 SDD11/SDD21 的高频退化。 | 2 | ⚠️ |
| 16 | SOLVE | `ROUND_16_SOLVE_REPORT.md` | 攻坚目标 ROUND 16 汇报（补齐 R70：整层导出带过孔，模型图完整） | copy_board_geometry.py 的"整层导出"路径补上了过孔收集： | 0 | ⚠️ |
| 16 | PARAM | `ROUND_16_PARAM_REPORT.md` | 长期目标 ROUND 16 汇报 | - verify_stackup_materials 读回 er 得到 None； | 2 | ⚠️ |
| 16 | GOLDEN | `ROUND_16_GOLDEN_REPORT.md` | 长期目标 ROUND 16 汇报（COM 注入点已定位） | simads/hfss/session.py 的会话工厂已经预留了注入点： | 0 | ⚠️ |
| 17 | REPORT | `ROUND_17_REPORT.md` | ROUND 17 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：给 67 GHz 模型加粗糙度（R16）。 | 0 | ⚠️ |
| 17 | SOLVE | `ROUND_17_SOLVE_REPORT.md` | 攻坚目标 ROUND 17 汇报（环境仍未恢复：新会话卡在桌面初始化之后） | 只做"打开 cutout 工程 + ValidateCircuit"，不建 setup、不求解： | 0 | ⚠️ |
| 17 | PARAM | `ROUND_17_PARAM_REPORT.md` | 长期目标 ROUND 17 汇报 | 依据：单端 50 mm、Dk 3.07 的全波结果是 50.4 Ω，与按 3.07 的解析/预期一致； | 0 | ⚠️ |
| 17 | GOLDEN | `ROUND_17_GOLDEN_REPORT.md` | 长期目标 ROUND 17 汇报（COM 尝试：API 不接受 transport 关键字） | Hfss3dLayout(..., transport="com") | 0 | ⚠️ |
| 18 | REPORT | `ROUND_18_REPORT.md` | ROUND 18 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：让“端口在什么频段可信”与“无源网络必须自洽”变成机器能拦住的规则。 | 0 | ⚠️ |
| 18 | SOLVE | `ROUND_18_SOLVE_REPORT.md` | 攻坚目标 ROUND 18 汇报（找到卡死真因：许可绑定在"已断开"的蓝牙网卡 MAC 上） | 你给的截图：License 服务"正在运行"，端口 1055，网卡 MAC = 蓝牙网络连接 - B0DCEFB89F6A。 | 0 | ⚠️ |
| 18 | PARAM | `ROUND_18_PARAM_REPORT.md` | 长期目标 ROUND 18 汇报 | 线宽灵敏度（来自候选扫描，gap=10.5）：w 8.5→10.0 mil 时 Zdiff 100.63→99.11， | 0 | ⚠️ |
| 18 | GOLDEN | `ROUND_18_GOLDEN_REPORT.md` | 长期目标 ROUND 18 汇报（COM 模式下找到多边形 API —— 关键突破） | 1. settings.use_grpc_api = False 后会话正常打开（COM）； | 0 | ⚠️ |
| 19 | REPORT | `ROUND_19_REPORT.md` | ROUND 19 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：① 记录端口类型（R20 前半）；② 用双长度法把线损耗从端口损耗里分离出来。 | 2 | ⚠️ |
| 19 | SOLVE | `ROUND_19_SOLVE_REPORT.md` | 攻坚目标 ROUND 19 汇报（环境对照：连冒烟模型仍卡在会话初始化） | - 换绑 WLAN 后确实成功过一次（62 秒打开并校验通过）→ 说明 MAC 绑定方向是对的； | 0 | ⚠️ |
| 19 | PARAM | `ROUND_19_PARAM_REPORT.md` | 长期目标 ROUND 19 汇报（参数化建模工作流化） | 把"参数化布局建模"从散落脚本变成可判定工作流，并复用既有代码，而不是新造。 | 1 | ⚠️ |
| 19 | GOLDEN | `ROUND_19_GOLDEN_REPORT.md` | 长期目标 ROUND 19 汇报（COM 写入成功：4/4 多边形） | write_golden_com.py（切 COM：settings.use_grpc_api = False）写 TX1 golden： | 0 | ⚠️ |
| 20 | REPORT | `ROUND_20_REPORT.md` | ROUND 20 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：让“pin port 只用于 ≤30 GHz”成为机器能拦住的规则。 | 1 | ⚠️ |
| 20 | SOLVE | `ROUND_20_SOLVE_REPORT.md` | 攻坚目标 ROUND 20 汇报（重启后：冒烟通过，但 cutout 模型求解仍停滞 → 模型侧 | 结论：环境已恢复（冒烟恢复正常），卡点转移到了 cutout 模型本身。 | 1 | ⚠️ |
| 20 | PARAM | `ROUND_20_PARAM_REPORT.md` | 长期目标 ROUND 20 汇报（板卡参数化 → SVG 流程） | 把"DSP 板卡 → 参数表 → SVG 可视化"做成一条可复跑的工作流，便于先看形状再建模。 | 1 | ⚠️ |
| 20 | GOLDEN | `ROUND_20_GOLDEN_REPORT.md` | 长期目标 ROUND 20 汇报（COM 写入 8/8：多边形 + 过孔全部落地） | create_via 的真实签名是： | 0 | ⚠️ |
| 21 | REPORT | `ROUND_21_REPORT.md` | ROUND 21 汇报（按 `docs/REPORT_TEMPLATE.md`） | 根因：单端（SE）模型上画的共面地条带让 AEDT 把 pin port 的参考自动选成 | 0 | ⚠️ |
| 21 | SOLVE | `ROUND_21_SOLVE_REPORT.md` | 攻坚目标 ROUND 21 汇报（cutout 求解打通：1 GHz 22 m 39 s 出 s | 1. "cutout 求解停滞"是误判。19:22 那次 TX1.aedb 其实解完了（13 m 58 s），死的是随后 | 7 | ⚠️ |
| 21 | PARAM | `ROUND_21_PARAM_REPORT.md` | 长期目标 ROUND 21 汇报（核心差分线筛选 + 参数化模型 + 分类） | tools/workflows/run_core_pair_models.py： | 1 | ⚠️ |
| 21 | GOLDEN | `ROUND_21_GOLDEN_REPORT.md` | 长期目标 ROUND 21 汇报（批量写入：3/3 lane 零失败） | 对 TX1/TX2/TX3 的 golden 逐个建工程并 COM 写入： | 0 | ⚠️ |
| 22 | REPORT | `ROUND_22_REPORT.md` | ROUND 22 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：修掉审核指出的三个包装层缺陷，并用一次真跑验证端口参考。 | 1 | ⚠️ |
| 22 | SOLVE | `ROUND_22_SOLVE_REPORT.md` | 攻坚目标 ROUND 22 汇报（s2p 有了但端口不合格：P_plus 在走线中段；新增端口门 | 1. ValidateCircuit=1 只验连通性，验不出端口在不在端面。P_plus 挂在中段，等于在走线中间接 | 4 | ⚠️ |
| 22 | PARAM | `ROUND_22_PARAM_REPORT.md` | 长期目标 ROUND 22 汇报（核心 = DSP 出线 D1_TX1..8） | 从网络名识别（EDB 的 differential pair 命名不可靠，很多被自动命名为 DIFFPAIR*）： | 0 | ⚠️ |
| 22 | GOLDEN | `ROUND_22_GOLDEN_REPORT.md` | 长期目标 ROUND 22 汇报（8 条 lane 全部写入 AEDT） | 合计 46 个图元，零失败。 跨层 lane（8 个图元）与单层 lane（2 个图元）都与 golden 文件一致。 | 0 | ⚠️ |
| 23 | REPORT | `ROUND_23_REPORT.md` | ROUND 23 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：任何一次求解都不能无限挂起；超时要有证据。 | 1 | ⚠️ |
| 23 | SOLVE | `ROUND_23_SOLVE_REPORT.md` | 攻坚目标 ROUND 23 汇报（4 端口端面模型建成：1 GHz 7 m 26 s 出 s4p | s4p 在 50 MHz 处的原始数据也印证端口接对了：S31（P1_N→P2_N）= 0.997（穿通良好）， | 4 | ⚠️ |
| 23 | PARAM | `ROUND_23_PARAM_REPORT.md` | 长期目标 ROUND 23 汇报（SVG 渲染修正） | 上一版 SVG 由 render_dxf_svg.py 直接从 DXF 画： | 0 | ⚠️ |
| 23 | GOLDEN | `ROUND_23_GOLDEN_REPORT.md` | 长期目标 ROUND 23 汇报（端口写入成功：TX1 完整模型 = 几何 + 过孔 + 端口） | write_golden_com.py 增加端口写入，复用仓库既有 layout_ops.add_pin_ports： | 0 | ⚠️ |
| 24 | REPORT | `ROUND_24_REPORT.md` | ROUND 24 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：让超时可预期，并把“杀 AEDT + 清锁”变成一次调用。 | 0 | ⚠️ |
| 24 | SOLVE | `ROUND_24_SOLVE_REPORT.md` | 攻坚目标 ROUND 24 汇报（数据分析：92/84 Ω 是 TDR 窗口伪值；准静态 Zdi | 关键对照：自适应从 1 GHz 提到 3 GHz、δs 从 0.1 收到 0.005（合同值），曲线每个频点几乎不动 | 3 | ⚠️ |
| 24 | PARAM | `ROUND_24_PARAM_REPORT.md` | 长期目标 ROUND 24 汇报（从"一根直线"到真实布线） | tools/layout/generate_board_diff_layout.py 是参数级生成器：给它 w / gap / 长度，它画两条等宽平行直段。 | 0 | ⚠️ |
| 24 | GOLDEN | `ROUND_24_GOLDEN_REPORT.md` | 长期目标 ROUND 24 汇报（首次求解：setup 建成，求解报错） | TX1（porttest.aedt，4 多边形 + 4 过孔 + 4 端口）： | 0 | ⚠️ |
| 25 | REPORT | `ROUND_25_REPORT.md` | ROUND 25 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：让“求解超时”真正可执行（线程超时被 GIL 饿死）。 | 2 | ⚠️ |
| 25 | SOLVE | `ROUND_25_SOLVE_REPORT.md` | 攻坚目标 ROUND 25 汇报（40 GHz 波端口尝试：模型建成并通过 ValidateCi | 原始 S 矩阵暴露问题：50 MHz 处 S31 = 0.995（近端 P↔N 几乎全通）、其余频点 S11 在 0.25–0.6 之间抖动。 | 4 | ⚠️ |
| 25 | PARAM | `ROUND_25_PARAM_REPORT.md` | 长期目标 ROUND 25 汇报（复习参数化建模：能否 1:1 复刻） | simads.geometry 的 Layout / Boundary / Rect / Polygon / Via / Port + metadata， | 0 | ⚠️ |
| 25 | GOLDEN | `ROUND_25_GOLDEN_REPORT.md` | 长期目标 ROUND 25 汇报（求解失败诊断：3 秒即报错，非超时） | 1. 重跑 analyze_setup('GOLD')：3 秒返回 False —— 这是校验类错误（几何/端口/激励），不是网格或资源问题； | 0 | ⚠️ |
| 26 | REPORT | `ROUND_26_REPORT.md` | ROUND 26 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：让子进程求解成为默认路径，并验证长一点的模型不再挂起。 | 1 | ⚠️ |
| 26 | SOLVE | `ROUND_26_SOLVE_REPORT.md` | 攻坚目标 ROUND 26 汇报（差分波端口 0.05–40 GHz 跑通：Zdiff 99.5 | 模型：2L 差分对，50 mm，w 8.2 mil / s 8.8 mil，TU933P_2L 叠层； | 3 | ⚠️ |
| 26 | PARAM | `ROUND_26_PARAM_REPORT.md` | 长期目标 ROUND 26 汇报（严格约束：参数化建模的基础） | copy_board_geometry.py 现在按 PolygonData.arcs（ArcData：center/radius/start/end/is_ccw） | 3 | ⚠️ |
| 26 | GOLDEN | `ROUND_26_GOLDEN_REPORT.md` | 长期目标 ROUND 26 汇报（端口改到跨层最远端点，求解仍失败） | 原端口取"每网络最大图元的中心线两端"，可能两端都在 L4_ART， | 0 | ⚠️ |
| 27 | REPORT | `ROUND_27_REPORT.md` | ROUND 27 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：验证“功率不守恒”是否来自进程内会话/端口；定位真实来源。 | 1 | ⚠️ |
| 27 | GOLDEN | `ROUND_27_GOLDEN_REPORT.md` | 长期目标 ROUND 27 汇报（消融实验：最小模型也失败 → 怀疑参考地缺失） | 只保留 TX1 的 L4_ART 两个多边形 + 2 个端口（去掉 TOP 段、4 个过孔）， | 0 | ⚠️ |
| 28 | REPORT | `ROUND_28_REPORT.md` | ROUND 28 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：用解析损耗给模型损耗定量，判断是否真有缺陷。 | 0 | ⚠️ |
| 28 | GOLDEN | `ROUND_28_GOLDEN_REPORT.md` | 长期目标 ROUND 28 汇报（补参考地平面：消融仍 8 秒失败） | 在 COM 写入器里按信号层补建参考地平面（create_rectangle）： | 0 | ⚠️ |
| 29 | REPORT | `ROUND_29_REPORT.md` | ROUND 29 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：把解析损耗（含导体/介质/粗糙度）变成可复跑工具，并与实测自动对照。 | 1 | ⚠️ |
| 29 | GOLDEN | `ROUND_29_GOLDEN_REPORT.md` | 长期目标 ROUND 29 汇报（关键反转：模型其实能解，"失败"是报告方式造成的） | 消融模型（2 多边形 + 2 端口）： | 0 | ⚠️ |
| 30 | REPORT | `ROUND_30_REPORT.md` | ROUND 30 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：让“损耗是否合理”成为评分器的一部分，而不是靠人回想。 | 0 | ⚠️ |
| 30 | GOLDEN | `ROUND_30_GOLDEN_REPORT.md` | 长期目标 ROUND 30 汇报（导出 s4p：调用签名对了，但无解数据） | layout_ops.export 的调用形态已确认（setup=GOLD, sweep=SwGOLD, output_file=...）， | 0 | ⚠️ |
| 31 | REPORT | `ROUND_31_REPORT.md` | ROUND 31 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：让“评分器本身”也受门禁保护，防止它悄悄退化。 | 2 | ⚠️ |
| 31 | GOLDEN | `ROUND_31_GOLDEN_REPORT.md` | 长期目标 ROUND 31（最后一轮）汇报：setup 未持久化 | PyAEDT ERROR: raise KeyError(f"Setup {setup_name} not available in current design.") | 0 | ⚠️ |
| 32 | REPORT | `ROUND_32_REPORT.md` | ROUND 32 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：让“带弯折的差分对”参数化模型跑起来并给出 Zdiff。 | 1 | ⚠️ |
| 32 | GOLDEN | `ROUND_32_GOLDEN_REPORT.md` | 长期目标 ROUND 32 汇报（GUI 会话建 setup：分析返回 True，但仍无解数据） | tools/workflows/solve_golden_gui.py（GUI 会话、单会话流程）： | 0 | ⚠️ |
| 33 | REPORT | `ROUND_33_REPORT.md` | ROUND 33 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：让 L 形弯折模型自洽（se_s11 ≤ −10 dB）。 | 1 | ⚠️ |
| 33 | GOLDEN | `ROUND_33_GOLDEN_REPORT.md` | 长期目标 ROUND 33 汇报（设计级求解与后处理都无数据） | 1. port_list = ['P1_N','P1_P','P2_N','P2_P']，ports = 4 —— 端口确实注册了； | 0 | ⚠️ |
| 34 | REPORT | `ROUND_34_REPORT.md` | ROUND 34 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：把参数化模型在“长度”维度上补全，给出可引用趋势。 | 1 | ⚠️ |
| 34 | GOLDEN | `ROUND_34_GOLDEN_REPORT.md` | 长期目标 ROUND 34 汇报（引擎正确，但 setup 从未真正求解） | design_type: HFSS 3D Layout Design | 0 | ⚠️ |
| 35 | REPORT | `ROUND_35_REPORT.md` | ROUND 35 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：让“短线阻抗不可直接引用”成为机器可判、流程可查的规则。 | 1 | ⚠️ |
| 35 | GOLDEN | `ROUND_35_GOLDEN_REPORT.md` | 长期目标 ROUND 35 汇报（设计校验给出根因：Ports Requested: None） | ERRORS Present - please check and confirm | 0 | ⚠️ |
| 36 | REPORT | `ROUND_36_REPORT.md` | ROUND 36 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：确认短线 Zdiff 偏低是真实效应还是数值噪声。 | 0 | ⚠️ |
| 36 | GOLDEN | `ROUND_36_GOLDEN_REPORT.md` | 长期目标 ROUND 36 汇报（新建 setup 仍报 Ports Requested: No | 1. setup.props['Ports'] = 'All' / 'PortsToSolve' / 'SolvePorts' —— 写入不报错但无效果； | 0 | ⚠️ |
| 37 | REPORT | `ROUND_37_REPORT.md` | ROUND 37 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：给出有依据的 20 mm 去嵌修正值。 | 1 | ⚠️ |
| 38 | REPORT | `ROUND_38_REPORT.md` | ROUND 38 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：让 39 轮之后“哪些数字可信、哪些作废”一目了然，并让机器检查它不漂移。 | 0 | ⚠️ |
| 39 | REPORT | `ROUND_39_REPORT.md` | ROUND 39 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：消除索引里“字段缺失”的歧义，让每行要么有 G7，要么明确标注为旧口径。 | 2 | ⚠️ |
| 40 | REPORT | `ROUND_40_REPORT.md` | ROUND 40 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：让 results/ 只放“当前有效证据”，历史数据可追溯但不干扰。 | 1 | ⚠️ |
| 41 | REPORT | `ROUND_41_REPORT.md` | ROUND 41 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：确认“调度器 + 隔离求解”的 W2 默认路径可用；把收口动作变成一条命令。 | 1 | ⚠️ |
| 42 | REPORT | `ROUND_42_REPORT.md` | ROUND 42 汇报（按 `docs/REPORT_TEMPLATE.md`） | - 目标：让“每轮收口”和“接入新项目”两件事都有书面入口，不靠记忆。 | 1 | ⚠️ |

## 2. 每轮文件

| 轮 | 文件 |
|---|---|
| 01 | `ROUND_01_REPORT.md` · `ROUND_01_SOLVE_REPORT.md` · `ROUND_01_PARAM_REPORT.md` · `ROUND_01_GOLDEN_REPORT.md` |
| 02 | `ROUND_02_REPORT.md` · `ROUND_02_SOLVE_REPORT.md` · `ROUND_02_PARAM_REPORT.md` · `ROUND_02_GOLDEN_REPORT.md` |
| 03 | `ROUND_03_REPORT.md` · `ROUND_03_SOLVE_REPORT.md` · `ROUND_03_PARAM_REPORT.md` · `ROUND_03_GOLDEN_REPORT.md` |
| 04 | `ROUND_04_REPORT.md` · `ROUND_04_SOLVE_REPORT.md` · `ROUND_04_PARAM_REPORT.md` · `ROUND_04_GOLDEN_REPORT.md` |
| 05 | `ROUND_05_REPORT.md` · `ROUND_05_SOLVE_REPORT.md` · `ROUND_05_PARAM_REPORT.md` · `ROUND_05_GOLDEN_REPORT.md` |
| 06 | `ROUND_06_REPORT.md` · `ROUND_06_SOLVE_REPORT.md` · `ROUND_06_PARAM_REPORT.md` · `ROUND_06_GOLDEN_REPORT.md` |
| 07 | `ROUND_07_REPORT.md` · `ROUND_07_SOLVE_REPORT.md` · `ROUND_07_PARAM_REPORT.md` · `ROUND_07_GOLDEN_REPORT.md` |
| 08 | `ROUND_08_REPORT.md` · `ROUND_08_SOLVE_REPORT.md` · `ROUND_08_PARAM_REPORT.md` · `ROUND_08_GOLDEN_REPORT.md` |
| 09 | `ROUND_09_REPORT.md` · `ROUND_09_SOLVE_REPORT.md` · `ROUND_09_PARAM_REPORT.md` · `ROUND_09_GOLDEN_REPORT.md` |
| 10 | `ROUND_10_REPORT.md` · `ROUND_10_SOLVE_REPORT.md` · `ROUND_10_PARAM_REPORT.md` · `ROUND_10_GOLDEN_REPORT.md` |
| 11 | `ROUND_11_REPORT.md` · `ROUND_11_SOLVE_REPORT.md` · `ROUND_11_PARAM_REPORT.md` · `ROUND_11_GOLDEN_REPORT.md` |
| 12 | `ROUND_12_REPORT.md` · `ROUND_12_SOLVE_REPORT.md` · `ROUND_12_PARAM_REPORT.md` · `ROUND_12_GOLDEN_REPORT.md` |
| 13 | `ROUND_13_REPORT.md` · `ROUND_13_SOLVE_REPORT.md` · `ROUND_13_PARAM_REPORT.md` · `ROUND_13_GOLDEN_REPORT.md` |
| 14 | `ROUND_14_REPORT.md` · `ROUND_14_SOLVE_REPORT.md` · `ROUND_14_PARAM_REPORT.md` · `ROUND_14_GOLDEN_REPORT.md` |
| 15 | `ROUND_15_REPORT.md` · `ROUND_15_SOLVE_REPORT.md` · `ROUND_15_PARAM_REPORT.md` · `ROUND_15_GOLDEN_REPORT.md` |
| 16 | `ROUND_16_REPORT.md` · `ROUND_16_SOLVE_REPORT.md` · `ROUND_16_PARAM_REPORT.md` · `ROUND_16_GOLDEN_REPORT.md` |
| 17 | `ROUND_17_REPORT.md` · `ROUND_17_SOLVE_REPORT.md` · `ROUND_17_PARAM_REPORT.md` · `ROUND_17_GOLDEN_REPORT.md` |
| 18 | `ROUND_18_REPORT.md` · `ROUND_18_SOLVE_REPORT.md` · `ROUND_18_PARAM_REPORT.md` · `ROUND_18_GOLDEN_REPORT.md` |
| 19 | `ROUND_19_REPORT.md` · `ROUND_19_SOLVE_REPORT.md` · `ROUND_19_PARAM_REPORT.md` · `ROUND_19_GOLDEN_REPORT.md` |
| 20 | `ROUND_20_REPORT.md` · `ROUND_20_SOLVE_REPORT.md` · `ROUND_20_PARAM_REPORT.md` · `ROUND_20_GOLDEN_REPORT.md` |
| 21 | `ROUND_21_REPORT.md` · `ROUND_21_SOLVE_REPORT.md` · `ROUND_21_PARAM_REPORT.md` · `ROUND_21_GOLDEN_REPORT.md` |
| 22 | `ROUND_22_REPORT.md` · `ROUND_22_SOLVE_REPORT.md` · `ROUND_22_PARAM_REPORT.md` · `ROUND_22_GOLDEN_REPORT.md` |
| 23 | `ROUND_23_REPORT.md` · `ROUND_23_SOLVE_REPORT.md` · `ROUND_23_PARAM_REPORT.md` · `ROUND_23_GOLDEN_REPORT.md` |
| 24 | `ROUND_24_REPORT.md` · `ROUND_24_SOLVE_REPORT.md` · `ROUND_24_PARAM_REPORT.md` · `ROUND_24_GOLDEN_REPORT.md` |
| 25 | `ROUND_25_REPORT.md` · `ROUND_25_SOLVE_REPORT.md` · `ROUND_25_PARAM_REPORT.md` · `ROUND_25_GOLDEN_REPORT.md` |
| 26 | `ROUND_26_REPORT.md` · `ROUND_26_SOLVE_REPORT.md` · `ROUND_26_PARAM_REPORT.md` · `ROUND_26_GOLDEN_REPORT.md` |
| 27 | `ROUND_27_REPORT.md` · `ROUND_27_GOLDEN_REPORT.md` |
| 28 | `ROUND_28_REPORT.md` · `ROUND_28_GOLDEN_REPORT.md` |
| 29 | `ROUND_29_REPORT.md` · `ROUND_29_GOLDEN_REPORT.md` |
| 30 | `ROUND_30_REPORT.md` · `ROUND_30_GOLDEN_REPORT.md` |
| 31 | `ROUND_31_REPORT.md` · `ROUND_31_GOLDEN_REPORT.md` |
| 32 | `ROUND_32_REPORT.md` · `ROUND_32_GOLDEN_REPORT.md` |
| 33 | `ROUND_33_REPORT.md` · `ROUND_33_GOLDEN_REPORT.md` |
| 34 | `ROUND_34_REPORT.md` · `ROUND_34_GOLDEN_REPORT.md` |
| 35 | `ROUND_35_REPORT.md` · `ROUND_35_GOLDEN_REPORT.md` |
| 36 | `ROUND_36_REPORT.md` · `ROUND_36_GOLDEN_REPORT.md` |
| 37 | `ROUND_37_REPORT.md` |
| 38 | `ROUND_38_REPORT.md` |
| 39 | `ROUND_39_REPORT.md` |
| 40 | `ROUND_40_REPORT.md` |
| 41 | `ROUND_41_REPORT.md` |
| 42 | `ROUND_42_REPORT.md` |

## 3. 使用规则

1. 新轮次**只写** `ROUND_<NN>_REPORT.md`（一个轮次一份主报告），专项证据放 `results/`/`runs/`；
2. 主报告必须符合 `REPORT_TEMPLATE.md`（头部 5 键 + §1–§6），否则 W13 日志门 FAIL；
3. 新增报告后重跑本工具，索引自动更新（不要手编这张表）。
