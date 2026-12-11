# diff_cpwg_tlf50 项目会话与仿真日志

- 汇总日期：2026-12-09
- 项目路径：`ADS_AUTO_SIM/projects/diff_cpwg_tlf50`
- 当前可追溯的最高版图版本：V9（40 mm 均匀差分 / 单端基线）
- 用途：电磁仿真和 CPWG 结构对照；V9 基线标记为 simulation only。

本文把用户会话中的目标、建模决策、版本演进和仿真观察，与仓库中可核对的 JSON、S 参数、HFSS manifest、结果图和运行日志汇总起来。早期几何讨论按会话记录整理；带数值的 HFSS 结果优先引用项目中保存的结果文件。

## 项目目标

比较 50 Ω 单端与 100 Ω 差分 CPWG 结构，并观察差分到单端过渡采用两种策略时的差异：

1. 过渡过程中不改变差分线模式，使用直接连续连接作为基线。
2. 过渡期间渐变线宽，再连接到单端线。

版图是参数化仿真输入。JSON 描述导体、介质参考层、焊盘、过孔、端口和可追溯的几何特征；SVG 用于检查布局和版本差异；HFSS 工程与 Touchstone 结果按运行轮次归档。

## 会话与版本时间线

### 项目架构和参数化版图

- 明确项目目录需要包含独立 `layout/`，保存每轮 JSON 和对应 SVG；后续按仓库其他项目的 `layout / runs / results` 分层组织。
- 观察到早期自动生成的版图有重叠，因此把问题拆成生成规则与参数化特征表达：脚本需识别信号线、间隙、参考地、焊盘、端口、过孔围栏等具名对象；JSON 除几何坐标外，还需保存生成参数和功能角色，方便复用、审查和转译。
- 以 TLF50-001 外形资料为连接器输入，按会话提供的针直径 0.34 mm 处理连接器中心针；过孔围住线缆 / launch 的接地轮廓，而非遗漏连接器区域。
- 连接器端应从连接器焊盘模式逐步过渡到 CPWG；讨论确认接地围栏的功能是约束共面回流和连接上下层参考地，布局需考虑端口 launch、共面地、L2 参考以及接地过孔的连续性。焊盘尺寸过大问题曾单独提出，后续参数包含针径、焊盘和地环尺寸，不能把针径与焊盘直径混为一项。
- 过孔围栏迭代为双排、错列；发现第二排在分叉附近未闭合，以及排间空隙未填满，随后按“位于第一排相邻过孔中间”的原则补点。还纠正过孔方向，并要求交叉处增加约 2–3 个过孔以连续填满围栏。相关特征参数见 V7 taper JSON。

### V6–V7 结构对照

- 会话要求更新 V6，并确认版图用于仿真；之后确认 M6 可导入 HFSS，具备配置仿真参数和端口的基础。
- 随后确立 HFSS 转换应走通用流程，不为 V6 写专用流程；参数化版图作为通用接口，必要时补足公共 JSON 到 HFSS 的转换能力。
- 结构比较聚焦于均匀直连与线宽渐变两种差分到单端方案。V6 JSON 记录 `straight` 和 `taper` 两种策略；V7 保留双排错列地过孔，并扩充连接器和围栏参数。
- 用户观察到 taper 结果比直接连接差，并提出“渐变后铜间隙是否同步改变”的原因假设。此项应作为后续几何核查点：线宽、差分间距、CPWG 对地间隙应共同核对，不能仅因存在渐变线宽就默认阻抗连续。当前 V7 的参数元数据记录 `width_strategy=linear_taper_to_w50`、分支单端线宽 0.437 mm、gap 0.15 mm；若要确认某段是否 gap 未随宽度更新，应沿该版实际多边形坐标复核，现有基线结果不能单独证实该假设。
- 用户提供 ADS CILD 结果后，建立纯差分与纯单端均匀线基线。ADS CILD 几何参数：差分线宽 0.273035 mm、边到边线距 0.200 mm、对地间隙 0.150 mm；单端线宽 0.348695 mm、对地间隙 0.150 mm。CILD 叠层为 MTS-500-17.4、介质厚约 0.2032 mm；HFSS 项目采用 RO4003C 8 mil 模型、介质 0.203 mm、铜厚 0.035 mm，材料/端口差别需纳入解释。
- V7 基线用 20 mm 均匀线，无连接器焊盘和模式分叉；两组以 1–10 GHz、41 点、5.5 GHz 自适应频点、Interpolating、最多 40 次插值、mesh factor 8 求解。
- 为降低电脑负载，用户要求在 `runs/` 下提供低频验证示例，并要求结果按项目结构保存 SVG。结果随后包含差分参数和单端 S 参数 / TDR，不只比较差分量。

### V7 基线结果和 V8 L2 扩展

V7 的有限长两端口 ABCD B/C 表观阻抗结果：

| 模式 | 参考目标 | 1–3 GHz 表观 Z0 中位数 | HFSS 目标频点结果 |
| --- | ---: | ---: | ---: |
| 差分 | 100 Ω | 87.11 Ω | 91.23 Ω @ 10 GHz |
| 单端 | 50 Ω | 44.61 Ω | 44.69 Ω @ 1 GHz |

- 用户提出端口处 L2 参考地应比 L1 大。V8 按横向每侧扩展 1 mm（总宽加 2 mm）生成仿真对照；L1、过孔、端口、线长及叠层保持原设置。
- V8 两个独立均匀基线都跑完 HFSS；回读端口参考层为 `GND_L2`。差分 1–3 GHz 表观 Z0 中位数从 V7 87.11 Ω 到 V8 84.67 Ω；单端从 44.61 Ω 到 44.48 Ω。这个 L2 横向扩展没有令结果更接近 100 Ω / 50 Ω。
- V8 taper 的参考地扩展也做过单独对照；报告指出 TDR/S 参数有变化，但现有带宽和端口信息不足以把变化唯一归因于连接器焊盘、fanout、端口模态或边界。扩展是仿真对照，不是制造板框变更。

### 基线加长：V9 40 mm（1–10 GHz）

- 为把线末端响应与前段 TDR 下凹分开观察，将差分、单端均匀基线从 20 mm 加长到 40 mm；线宽、间隙、RO4003C 叠层、L2 横向每侧 +1 mm、端口保持不变，过孔按新长度重新居中排布。
- 1–10 GHz、41 点仿真均完成。用 S 参数传输相位估算往返延时，并在 TDR 约该时间处找末端回升：差分约 0.220 → 0.437 ns；单端约 0.227 → 0.449 ns。HFSS TDR 末端回升约在 0.435 ns 和 0.454 ns，与估算相符。
- 但 CPWG 的 DC 外推 / Kaiser TDR 里，40 mm 线的谷底约在 0.190 ns；同一流程的理想均匀线也会出现类似下凹。加入理想低频解析数据后谷底显著减小。因此不能仅凭谷底声称版图有对应的局部阻抗台阶。
- 1–3 GHz 表观 Z0 中位数：差分约 86.64 Ω，单端约 44.32 Ω。加长主要推迟末端反射，并没有解决基线与目标阻抗的差距。

### SP8T TDR 对照：V9 40 mm（0.5–10 GHz）

- 用户指出 SP8T 的 TDR 有“跌落后回升”，于是两条 V9 基线另外按 SP8T 的 0.5–10 GHz、50 MHz 间隔重跑，191 点；HFSS adaptive 5.5 GHz，插值上限 40，mesh factor 8。
- 这次不是只重绘旧 S 参数：差分 S4P 和单端 S2P 都来自新的 HFSS 求解。差分运行 189.234 s，单端运行 167.188 s；两者状态为 `completed / results_exported`，HFSS design validation 均通过，run manifest `error_class` 为空，Touchstone 成功导出。端口参考层回读 `GND_L2`。
- 同一 Touchstone 分别使用 SP8T 低频保持、无窗逆 FFT，以及 CPWG DC 外推、Kaiser β=6 窗处理。差分按 100 Ω 参考阻抗，单端按 50 Ω；不可直接沿用 SP8T 脚本默认 50 Ω 去换算差分阻抗。

| 模式 | SP8T 风格处理：跌落 | 后续回升 | CPWG 风格处理：0.02–0.60 ns 谷底 |
| --- | ---: | ---: | ---: |
| 差分 / 100 Ω | 89.68 Ω @ 0.381 ns | 104.56 Ω @ 0.488 ns | 81.38 Ω @ 0.339 ns |
| 单端 / 50 Ω | 45.58 Ω @ 0.049 ns | 51.69 Ω @ 0.498 ns | 42.02 Ω @ 0.359 ns |

两种算法对相同频域数据产生明显不同的 TDR 数值，说明低频缺失数据外推、频带上限和窗函数会影响谷值、上冲及其时间形态。SP8T 风格结果适合复现用户观察到的跌落与回升；但对带限 TDR 的谷底/上冲不能直接做局部几何反演。更精确定位需固定并记录转换方法，最好增加低频数据，并结合端口校准/去嵌或 HFSS 沿线场、电压电流结果。

## 仿真运行日志（最近一轮）

运行组：`v009/baselines_40mm_l2_extended/sweep_0p5to10G_191pt`。

| 模式 | Run ID | HFSS 状态 | 耗时 | Ports / Touchstone |
| --- | --- | --- | ---: | --- |
| 差分 | `diff_cpwg_tlf50_v009_baselines_40mm_l2_extended_0p5to10G_191pt_v009_baseline_differential_40mm_l2_extended_0p5to10G_191pt_local_20261209_205326` | completed / results_exported；validation passed | 189.234 s | P1_T1、P1_T2、P2_T1、P2_T2；S4P |
| 单端 | `diff_cpwg_tlf50_v009_baselines_40mm_l2_extended_0p5to10G_191pt_v009_baseline_single_ended_40mm_l2_extended_0p5to10G_191pt_local_20261209_205636` | completed / results_exported；validation passed | 167.188 s | P1、P2；S2P |

公共设置：HFSS 3D Layout 2026.1；RO4003C 8 mil / `RO4003C_8MIL_2L`；参考层 `GND_L2`；0.5–10 GHz、191 点、50 MHz 间隔、Interpolating、adaptive 5.5 GHz、插值上限 40、mesh factor 8。运行日志显示两次均成功 solve 并成功导出 Touchstone，无失败状态。差分/单端的工程、运行 manifest、完整日志、S4P/S2P 均在上述 `runs/` 子目录。

## 文件导航

- V1–V9 版图 JSON/SVG：[`layout/`](layout/)
- V7 ADS CILD 基线和 HFSS 对照：[`results/v007/low_frequency_example_1to10G/ads_cild/`](results/v007/low_frequency_example_1to10G/ads_cild/)
- V8 扩展 L2 均匀基线及结果：[`results/v008/baselines_l2_extended/`](results/v008/baselines_l2_extended/)
- V8 taper 端口处扩展 L2 对照：[`results/v008/reference_ground_extension/`](results/v008/reference_ground_extension/)
- V9 40 mm 基线、S 参数和第一轮 TDR：[`results/v009/baselines_40mm_l2_extended/`](results/v009/baselines_40mm_l2_extended/)
- V9 0.5–10 GHz 新仿真工程、Touchstone 和完整 manifest：[`runs/v009/baselines_40mm_l2_extended/sweep_0p5to10G_191pt/`](runs/v009/baselines_40mm_l2_extended/sweep_0p5to10G_191pt/)
- SP8T / CPWG TDR 同数据处理图：[`results/v009/baselines_40mm_l2_extended/tdr_sp8t_method_comparison.svg`](results/v009/baselines_40mm_l2_extended/tdr_sp8t_method_comparison.svg)

## 当前结论与后续事项

1. 直连和渐变结构的对比仍是项目的核心结构问题；需以匹配的频率范围、端口、参考地和后处理方法比较两版 Touchstone。
2. 均匀基线目前表观阻抗偏低（差分约 85–87 Ω、单端约 44–45 Ω）；L2 横向外扩和单纯加长没有消除差距。下一步应优先核对 ADS CILD 与 HFSS 的介质/铜参数、端口截面、参考阻抗及去嵌条件，再调整线宽和 gap。
3. 40 mm 的往返延时约 0.44–0.45 ns，适于把末端回升从更早的 TDR 特征中区分出来；继续加长并不能消除有限带宽处理造成的早期下凹。
4. 不把某个 TDR 实现视为唯一“正确波形”。后续报告应同时记录 DC 外推、窗函数、参考阻抗、带宽、频率间隔、mixed-mode 端口转换和时间轴约定；物理解释应与频域结果和 HFSS 字段/电压电流证据交叉确认。
5. 用户曾报告电脑性能有限，因此低频验证以少量基线为例，未扩展为整个项目的大规模扫描。
