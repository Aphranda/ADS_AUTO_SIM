# BCM87803 仿真报告与数据

先看[单对裁剪合订本](cuts/Single_Diff_Cut_View.pdf)、[联合裁剪合订本](cuts/ALL_DIFF_Cut_View.pdf)和[RX8 最新混合模 S 参数与双端 TDR](rx8/tdr_123/RX8_0811.pdf)。工程名用于与服务器任务核对。原始设计、求解工程和厂商模型留在本地。

## H036 过孔、材料与端口复查

[五页复查报告](transitions/H036_Review/Via_Review.pdf)覆盖 11 份单项和 22 份含换层信号的裁剪工程。按工程分别计数，共 178 个信号孔实例，保留 356 个端盘。292 个中间层的 21,024 个外圈样点未检出多余铜，无法排除采样点之间的局部残铜。其中 256 个中间层的内圈采样与六棱柱顶点吻合。三个独立 HFSS 反测样件分别检出零点、整盘和部分残铜，样件不计入工程统计。

22 份旧裁剪的顶层填料名均为 `air`，回读 Dk 4.3、Df 0。旧层间 PP 和芯板 Df 均为 0.003。比较新版结果应先统一层叠、孔形和材料。另核对 12,771 个地孔实例的位置、横向孔径和孔跨，包含按设计裁至 L3 的 1,726 个地孔。地孔逐层回流接触仍须单独确认。

[逐工程统计](transitions/H036_Review/Via_Summary.csv) · [材料回读](transitions/H036_Review/legacy_materials.csv) · [回流孔统计](transitions/H036_Review/return_check.csv)

[两页 BGA 端口复查](transitions/H036_Review/BGA_Port_Review.pdf)采用顶铜 35 μm、层间 122 / 200 / 122 / 397 μm 的历史验证件。每页给出 93 Ω 差模 S 参数、双端 20 ps 表观 TDR 及过程报告虚线。换层样件在 28 GHz 的扫频 Sdd11 从原始 −9.15 dB 变为双端去嵌后的 −26.29 dB。独立 28 GHz 求解得到 −28.16 dB。参考面和激励设置未统一前，不能将差异直接归因于过孔。

| 历史验证件 | 复数矩阵换算的幅值 | 双端表观阻抗 |
|---|---|---|
| L1 直出 | [S 参数](transitions/H036_Review/BGA_Pad_S.csv) | [TDR](transitions/H036_Review/BGA_Pad_TDR.csv) |
| L1 至 L4 | [S 参数](transitions/H036_Review/BGA_Via13_S.csv) | [TDR](transitions/H036_Review/BGA_Via13_TDR.csv) |

HFSS 对两个历史验证件均报告自适应收敛和插值扫频收敛。[直出件](transitions/H036_Review/BGA_Pad_Convergence.csv)末轮整体 ΔS 为 0.00356。[换层件](transitions/H036_Review/BGA_Via13_Convergence.csv)末轮整体 ΔS 为 0.00632，56 GHz 单项为 0.01230，高于整体目标 0.008。带边精度仍需独立复核。各频点的网格变化量与扫频插值误差分别记录。

### 端口去嵌与旧样件复核

[U5 及双路 100 nF 电容的两页对照](transitions/H036_Review/U5_AC_Port_Review.pdf)复用 L1 直出和 L4 换层的既有解。每组固定网格与端口积分线，分别导出原始、仅 DSP 端去嵌和双端去嵌的结果。恢复原设置后，两份 28 GHz 独立解及两份 1,120 点宽带数据的复数 S 均与原导出完全一致。

| 试板 | 28 GHz 独立解 Sdd11，按上述顺序 | 50 MHz 至 56 GHz | 20 ps 双端表观阻抗 |
|---|---|---|---|
| L1 直出 | [−7.64 / −20.29 / −25.70 dB](transitions/H036_Review/U5_L1_AC_Points.csv) | [S 参数](transitions/H036_Review/U5_L1_AC_S.csv) | [TDR](transitions/H036_Review/U5_L1_AC_TDR.csv) |
| L4 换层 | [−9.80 / −20.65 / −26.07 dB](transitions/H036_Review/U5_L4_AC_Points.csv) | [S 参数](transitions/H036_Review/U5_L4_AC_S.csv) | [TDR](transitions/H036_Review/U5_L4_AC_TDR.csv) |

两组均无射频连接器。原始与去嵌的反射差异来自端口设置。L4 的 4 个信号孔共有 8 个功能端盘，8 个中间层的外圈采样未发现额外铜。两组均由 HFSS 判定收敛，56 GHz 的末轮单项 ΔS 仍高于 0.008，带边保留复核。

[15 组原生直出核对](transitions/H036_Review/DirectExport_QC.csv)逐个按端口名对齐，用原生复阻抗按行波定义换算到 50 Ω，复数 S 最大绝对差小于 9 × 10⁻¹⁵。另将[四组去嵌差异](transitions/H036_Review/ReferencePlane_QC.csv)单列。原生解的处理标志无法单独证明导出时集总端口的去嵌状态。对照时还需核对工程端口和导出设置。

### 新版七个单对工程的孔壁与回流

[回流孔与功能端盘单页](transitions/H036_Review/H036_Return_Review.pdf) · [按工程列出的核查数据](transitions/H036_Review/H036_Return_QC.csv)

每个工程独立计数，1,873 个地孔两端的 18,730 组配对采样均命中预期铜和孔柱。射频模型的 2,819 个中间层孔中心同时检出地铜和孔柱。J15 工程采用侧壁接触。1,937 个中间层截面共 23,244 个角点吻合，逐个核对了一侧孔壁中点和内外各 1 μm 处的材料。中心未检出地铜时需要核对孔壁。

3 个带信号换层的单对共 12 个信号孔，保留 24 个功能端盘。两组只跨顶层和 L2。CL7_IP_95 跨至 L4，L2 和 L3 共 576 个外圈样点未检出额外铜。这些结果限于新版 HFSS 几何回读，不覆盖 22 份旧裁剪或高频回流阻抗。

### 新版射频单对

五份射频工程均采用 38.1 μm 顶铜，L2–L5 各为 35 μm。介质净距为 122 / 200 / 122 / 397 μm。连接器保留两路共壁近似。每条链路包含两颗 100 nF 物理模型及焊锡、U5 信号和参考焊球。每个通道均完成[独立 62.5 MHz 连通性验证](transitions/H036_Review/RF_62MHz.csv)。宽带待解，不能从这一点推断 56 GHz 损耗、串扰或 TDR。

| 过程报告页 | 裁剪单页 | 差模阻抗 | 线路 |
|---|---|---|---|
| 26–28 | [CL7 输出](transitions/H036_Review/CL7_OP_93.pdf) | 93 Ω | L1 |
| 29–31 | [CL1 输出](transitions/H036_Review/CL1_OP_93.pdf) | 93 Ω | 经 L2 |
| 33–35 | [CL6 输入](transitions/H036_Review/CL6_IP_95.pdf) | 95 Ω | L1 |
| 36–38 | [CL0 输入](transitions/H036_Review/CL0_IP_95.pdf) | 95 Ω | 经 L2 |
| 39–41 | [CL7 输入](transitions/H036_Review/CL7_IP_95.pdf) | 95 Ω | 经 L4 |

### 新版 J15 光模块单对

[按服务器顺序查看七页工程说明](transitions/H036_Review/H036_01-07_Guide.pdf) · [仿真顺序、端口与工程摘要](transitions/H036_Review/H036_RunOrder.csv) · [J15 挖空核查](transitions/H036_Review/J15_L2_QC.csv)

原板在 J15 每个目标差分对的两只信号焊盘下方共用一个 L2 矩形挖空。修订前的两份 HFSS 工程在这一区域保留了铜。R2 按原板位置恢复目标对的挖空，约 1.2624 × 1.3965 mm，中心沿板坐标负 Y 偏移约 0.0498 mm。走线以 L2 为参考，焊盘处保留 L3 地铜。每个工程重开后检查三个深度，窗内 243 点只检出 PP2116，外侧 108 点保留地铜。两份工程均通过 HFSS 严格设计校验，修订后电气结果待求。

| 序号及过程报告页 | 裁剪单页 | PCB 正极至模块 | PCB 负极至模块 | 最近接地孔外缘至窗口 |
|---|---|---|---|---|
| 06 · 43–45 | [TX4 输入，93 Ω](transitions/H036_Review/J15_D1_TX4_IN_93.pdf) | A19 → 55 / TX3n | A20 → 56 / TX3p | 0.126 mm |
| 07 · 47–49 | [RX4 输出，95 Ω](transitions/H036_Review/J15_D1_RX4_OUT_95.pdf) | A5 → 36 / RX4n | A4 → 35 / RX4p | 0.149 mm |

两个五层副本保留厂商 OSFP 组件、两颗信号焊球、两颗接地焊球和 404 个地孔。两条路径均在 L1 直出，无隔直电容和信号换层孔，闲置端子未加外部负载。每侧内收 0.5 mil 是蚀刻假设。RX4 两根线按原底面轮廓重建，底面采样面积交并比均超过 99.99%。J15 板铜沿用导入工程的 59.59 MS/m，射频板铜为 58.00 MS/m。相邻通道未恢复，单对工程不用于串扰或隔离度评估。

[历史单频数据](transitions/H036_Review/H036_7Pairs_62MHz.csv)、[单频端口索引](transitions/H036_Review/H036_7Pairs_PortOrder.csv)和上文的回流孔侧壁数据均绑定各自工程摘要。两份 J15 的旧单频结果属于补挖空前的版本。服务器导出时按端口名和板侧实际极性重排，不能照搬旧索引。06 和 07 的模块 n 脚均接 PCB 正极。

[七份 R2 工程的 AEDT 回读记录](transitions/H036_Review/H036_R2_Native_QC.csv)按交付文件摘要核对。七份工程均使用多频自适应，四个端口的名称与类型符合各自清单，允许材料覆盖，启用严格实体检查和相交检查。七个外部空间均为真空。本次对五个射频工程只复查了外部空间的材料。两份 J15 各查 421 个对象，包含外部空间、9 个介质和 411 个铜实体。铜实体包括 5 层板铜、2 根信号走线与 404 个地孔。表中空白表示未在本轮读取。

服务器工程仅保留 BCM87803 / Wideband。自适应频率为 26.5625、28、56 GHz，目标 ΔS 0.015。扫频 62.5 MHz 至 56 GHz，步长 62.5 MHz，共 896 个输出点。插值目标 0.25%，上限 301 个基点。CL7 输出对的本机宽带任务已按要求中止，未生成完整的 S4P。七份宽带结果均待服务器求解和验收。

## 100 nF 实体等效器件校准与 U5 锡球复算

[三页校准及装板报告](transitions/Cal100/Cal100.pdf)使用[京瓷 AVX 560Z104 的安装件实测 S 参数](https://www.kyocera-avx.com/download/rfs-design-tools/560Z-UBBC_S2P.zip)。实际 BOM 待确认。两端铜壳之间的矩形面沿长轴画电流线，分配[串联 Lumped RLC 边界](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/HFSS/Content/HFSS/AssigningLumpedRLCBoundaries.htm)。三个参数均为[频率相关表达式](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/HFSS/Content/HFSS/FrequencyDependentBoundariesandExcitations.htm)，装板保留独立焊锡，无额外器件端口。

参考板假定参考面在焊盘外缘，各去除 0.90 mm 馈线。565 个带内厂商频点交错取 283 点拟合、282 点留出。留出组 S21 幅度均方根误差由 0.3888 降至 0.0285 dB，相位误差由 1.849° 增至 2.034°。S11 幅度误差仍为 4.20 dB。去馈线后最大奇异值 1.0096。夹具、材料与内部结构均有近似，适合局部趋势分析。

| 工程单页 | 28 GHz 独立解 S21 或 Sdd21 | 56 GHz 扫频端点 | 备注 |
|---|---:|---:|---|
| [CalFlat](transitions/Cal100/CalFlat.pdf) | −0.387 dB | −0.934 dB | L1 单端 50 Ω |
| [CalVia](transitions/Cal100/CalVia.pdf) | −0.403 dB | −1.176 dB | L1 至 L4，P2 有额外模式提示 |
| [U5_L1_AC](transitions/Cal100/U5_L1_AC.pdf) | −0.369 dB | −1.190 dB | P、N 各一颗电容，差模 93 Ω |
| [U5_L4_AC](transitions/Cal100/U5_L4_AC.pdf) | −0.370 dB | −1.329 dB | 经过 L4 后加两根铜柱回顶层电容 |

U5 按 A11、A10、LINE_P、LINE_N 端序转换，差模 93 Ω、共模 25 Ω。复数表的 U5 行为差模二端口。TDR 采用 20 ps 高斯沿。L4 试板在 54.75 GHz 的独立解与宽带点 Sdd21 相差 0.101 dB，Sdd22 相差 1.281 dB，尚不能确认局部谐振。

[求解检查](transitions/Cal100/audit.csv) · [拟合误差](transitions/Cal100/validation.csv) · [支路阻抗](transitions/Cal100/fitted_Z.csv) · [指标](transitions/Cal100/metrics.csv) · [复数 S 参数](transitions/Cal100/complex_S.csv) · [双端 TDR](transitions/Cal100/TDR.csv) · [54.75 GHz 复核](transitions/Cal100/check5475.csv)

## 0201 自建 100 nF 等效器件

[结构与两块试板验证](transitions/MLCC100/MLCC100.pdf)采用 [560Z104 手册](https://datasheets.kyocera-avx.com/ubc-series.pdf#page=2)的标称长宽与厚度上限，参考[村田 HFSS 组件](https://www.murata.com/en-global/tool/data/caedata/cae-hfss-capacitor)可见的包覆式端头。自建件用铜壳、陶瓷替代体和可编辑的 100 nF 集总电容表示，未重建内部电极。两套试板使用独立的板上焊锡和两端口激励。

L1 覆油试板 28 GHz 独立点 S11 为 −28.81 dB、S21 为 −0.148 dB。参考试板按焊盘外缘去除估计馈线，28 和 56 GHz 的插损分别比京瓷安装件实测低 0.208 和 0.722 dB。参考板去馈线后最大奇异值为 1.0096，存在轻微无源偏差。仅用于几何、连通和过渡趋势检查，绝对损耗需校准。

[指标](transitions/MLCC100/MLCC_metrics.csv) · [复数 S 参数](transitions/MLCC100/MLCC_S.csv) · [双端 TDR](transitions/MLCC100/MLCC_TDR.csv)

## 560Z104 实测双端口联算与 U5 BGA 复算

[封装与焊脚截面](transitions/AVX560Z/AVX_Dimensions.pdf)按[京瓷尺寸表第 2 页](https://datasheets.kyocera-avx.com/ubc-series.pdf#page=2)绘制 560Z104 标称外形，长 0.60 mm、宽 0.30 mm、厚度上限 0.22 mm，单端长 0.15 ± 0.05 mm。右图为本次曲线对应的 HFSS 几何，铜端头长 0.18 mm、高 0.30 mm，底锡厚 30 μm，侧面三角焊脚外伸 85 μm、沿端头爬升 120 μm。焊脚形状为建模假设。补图未改动已求解工程。

[五页报告](transitions/AVX560Z/AVX_Review.pdf)沿用下节覆油与独立开窗。候选电容为 [京瓷 AVX 560Z104](https://www.kyocera-avx.com/download/rfs-design-tools/560Z-UBBC_S2P.zip)（0201、100 nF），实际 BOM 待确认。Modelithics 在 25 °C 下测得 10 MHz 至 67 GHz 的 678 个点。目标板的 HFSS 独立求解点为 28 GHz，插值扫频输出 50 MHz 至 56 GHz、步进 50 MHz。表中采用独立点，TDR 用扫频数据和 20 ps 高斯沿。

| 独立试板 | 28 GHz 输入反射（dB） | 28 GHz 正向传输（dB） | 输入端 TDR（Ω） |
|---|---:|---:|---:|
| [电容表层联算](transitions/AVX560Z/PortFlat115.pdf) | −24.63 | −0.369 | 49.86–52.92 |
| [电容换层联算](transitions/AVX560Z/PortVia12.pdf) | −20.31 | −0.395 | 49.92–54.70 |
| [BGA 表层](transitions/AVX560Z/BallPad.pdf) | −27.08 | −0.097 | 92.72–94.55 |
| [BGA 换层](transitions/AVX560Z/BallVia.pdf) | −27.61 | −0.105 | 91.01–93.49 |

电容试板按 50 Ω 单端计算。HFSS 在两个焊锡端头间保留第三端口，厂商双端口在导出后接入。厂商测试板为 5 mil RO3003G2，焊盘长 8 mil、宽 13.5 mil、间隔 5 mil。暂取焊盘外缘为参考面，用 HFSS 重建安装段并对称拆分，扣除估计的安装段后接入 TU-933+ 试板。换层的输入段借用表层模型。相对理想电容，28 GHz 插损分别增加 0.223 和 0.216 dB。实际校准面和焊脚待核实，装板估计有轻微无源偏差，换层 P2 有额外模式提示，高频结果仅用于诊断。BGA 是不含电容的独立过渡，取 93 Ω 差模，25 Ω 共模。

[关键指标](transitions/AVX560Z/AVX_metrics.csv) · [复数 S 参数](transitions/AVX560Z/AVX_S.csv) · [双端 TDR](transitions/AVX560Z/AVX_TDR.csv) · [参考面偏移](transitions/AVX560Z/AVX_reference_plane.csv) · [BGA 重跑偏差](transitions/AVX560Z/BGA_repeat.csv) · [工程校验](transitions/AVX560Z/AVX_QA.csv)

Flat 和 Via 对应电容表层及换层。`_series` 为单串联支路交叉检查，`_ideal` 为原理想电容，`Old_` 为上轮 BGA。BGA 的 S 参数列记录差模子矩阵。仓库仅保留厂商安装件与夹具拟合的汇总指标。

## 电容与 U5 BGA 独立开窗

[四页对照报告](transitions/PadMask/Pad_Mask.pdf)沿用 J20 的覆油截面。顶铜 38.1 μm，内铜 35 μm，层间介质依次为 122、200、122、397 μm。铜上绿油厚 15.24 μm，铜间从基材起高 17.78 μm，Dk 3.50、Df 0.025。开窗按焊盘估算，电容两处约 0.330 × 0.300 mm，BGA 四处直径 0.320 mm。均为独立过渡试板。

| 新模型 | 28 GHz 反射（dB） | 28 GHz 传输（dB） | P1 或 DSP 端 TDR（Ω） |
|---|---:|---:|---:|
| [电容表层](transitions/PadMask/CapFlat115.pdf) | −44.70 | −0.145 | 48.85–50.14 |
| [电容换层](transitions/PadMask/CapVia12.pdf) | −25.03 | −0.179 | 49.51–51.04 |
| [BGA 表层](transitions/PadMask/BallPad.pdf) | −27.08 | −0.097 | 92.72–94.55 |
| [BGA 换层](transitions/PadMask/BallVia.pdf) | −27.61 | −0.105 | 91.01–93.49 |

电容按 50 Ω 单端 S11、S21 读数，保留铜端头、焊锡及 100 nF 集总电容。OpenFlat115、OpenVia12 为相同新层叠上的共用大窗对照，TinFlat115、TinVia12 为原 35 μm 顶铜旧层叠。独立开窗后 28 GHz 的 S11 比共用大窗分别降低 11.60、1.00 dB。表层深谷处直算与扫频相差 4.18 dB，以直算为准。换层 P2 有额外模式提示，扫频最大奇异值约 1.000023，高频仅供诊断。

BGA 按 93 Ω 差模 Sdd11、Sdd21 读数，共模 25 Ω，按 A11−A10、LINE_P−LINE_N 配对。四个单端端口开启寄生电感校准。BGA_Pad 与 BGA_Via13 对照取自 BGA122 版，同介质厚度、35 μm 顶铜，已有覆油。铜厚和开窗同时变化，不能单独归因于绿油。电容 PP 的 Df 沿用 0.0025，BGA 的 PP 2116、1078 分别为 0.0022、0.0020。

表中 S 参数取自 28 GHz 独立求解，TDR 从 50 MHz 至 56 GHz 复数扫频重建，采用 20 ps 高斯沿。橙色虚线取自 H036 图表，标签遮挡区插值，端序和参考面仍待核。

[关键读数](transitions/PadMask/Mask_metrics.csv) · [复数 S 参数](transitions/PadMask/Mask_S.csv) · [双端 TDR](transitions/PadMask/Mask_TDR.csv) · [PPT 曲线](transitions/PadMask/PPT_curves.csv) · [收敛与设置](transitions/PadMask/Mask_QA.csv) · [焊锡检查](transitions/PadMask/shape_checks.csv) · [锡球检查](transitions/PadMask/geometry.csv)

## J20 射频连接器与新版 L1–L5 试板

[壳下走线覆油与整段开窗的三页对照](transitions/J20/J20_Coating.pdf)采用相同的新版层叠和 9 → 10 mil 线宽。照片用于确定覆油形状，信号圆窗直径暂按焊盘直径 0.30 mm 试算。外壳接地范围保持裸铜。Coat_ 表示圆窗覆油，J20_ 表示原整段开窗。表中 S22 为 28 GHz 独立求解，峰值为射频端 20 ps TDR，箭头由整段开窗指向圆窗覆油。

| 模型 | S22（dB） | TDR 峰值（Ω） |
|---|---:|---:|
| [3.50 mm 主模型](transitions/J20/Coat_350.pdf) | −28.43 → −23.82 | 52.02 → 51.11 |
| [1.30 mm 局部针座](transitions/J20/Coat_130.pdf) | −38.33 → −28.25 | 51.86 → 51.19 |
| [4.40 mm 对接假设](transitions/J20/Coat_Mate.pdf) | −23.83 → −21.04 | 52.11 → 51.19 |

主模型的 S22 在 8.55 GHz 从 −29.72 降至 −40.73 dB，24 GHz 从 −27.54 升至 −24.42 dB。覆油未同时复现原图两处深谷。TH50J-16 手册限值仅用于对照，装板端口包含试板影响。

[独立频点对照](transitions/J20/Coating_spots.csv) · [宽带曲线](transitions/J20/Coating_S.csv) · [双端 TDR](transitions/J20/Coating_TDR.csv) · [峰值与时间](transitions/J20/Coating_peaks.csv) · [求解核验](transitions/J20/Coating_QA.csv)

[连接器与板上走线独立仿真，两页](transitions/J20/J20_Standalone.pdf)的第一页对照 TH50J-16 V1.0 第 1.3 条。橙色虚线为换算后的反射上限。手册没有实测曲线，也未注明测试参考面。底面波端口模型的射频端回波损耗在 22.5、28、50 GHz 分别为 17.12、16.42、11.45 dB，手册下限分别为 20、14、14 dB。弹针底面端口和材料近似都会影响结果，单体模型仅供诊断。[分段限值与单频余量](transitions/J20/TH50J_RL.csv)

第二页的[缩颈开窗线](transitions/J20/CPWG381.pdf)由 1.83 mm 长的 9 mil 裸铜和 1.74 mm 长的 10 mil 覆油线组成。[等宽线](transitions/J20/Uniform381.pdf)全长 3.57 mm、宽 10 mil、连续覆油。两者均去除连接器和焊盘。新旧指层叠，顶铜分别为 38.1 和 35 μm。数据中 CPWG381、Uniform381 为新版，CPWG_Only、CPWG_Uniform 为旧版。PinWave 和 PinRing 分别为弹针底面波端口和集总端口，P2 为 3.50 mm 射频端。另存的 TH50J_Only 是早期截短同轴段，射频端为 P1。

[独立仿真读数](transitions/J20/Standalone_metrics.csv) · [S 参数](transitions/J20/Standalone_S.csv) · [双端 TDR](transitions/J20/Standalone_TDR.csv) · [求解核验](transitions/J20/Standalone_QA.csv)

[六页仿真报告](transitions/J20/J20_Review.pdf)对照 H036 第 7 至 9 页。顶铜 38.1 μm，内铜 35 μm，四段介质自上而下为 122、200、122、397 μm。沿用上一版连接器的 PP 与芯板 Df 0.0025。表中 S 参数取 28 GHz 独立求解，TDR 采用 0–56 GHz 复数扫频和 20 ps 高斯上升沿。P1 为板端，P2 为射频端，均归一化至 50 Ω。

| 射频参考面 | S11 | S22 | S21 | 射频端 TDR |
|---|---:|---:|---:|---:|
| [3.50 mm 装板主模型](transitions/J20/J20_350.pdf) | −27.19 dB | −28.43 dB | −0.199 dB | 49.21–52.02 Ω |
| [1.30 mm 局部针座](transitions/J20/J20_130.pdf) | −36.16 dB | −38.33 dB | −0.163 dB | 49.71–51.86 Ω |
| [4.40 mm 上部补齐 PEEK](transitions/J20/J20_Mate.pdf) | −23.18 dB | −23.83 dB | −0.223 dB | 49.36–52.11 Ω |

第 3、4、6 页分别按 3.50、1.30、4.40 mm 参考面对照新旧层叠的板端与射频端 TDR。[双端峰值、时刻与差值](transitions/J20/TDR_comparison.csv)按未舍入数据计算，三组射频端峰值分别降低 0.83、1.10、0.81 Ω。PPT 只有一条 TDR 曲线，两端图共用这条虚线作参考，原端口顺序和 TDR 边沿未确认。

主模型 53.55 GHz 的 S11 扫频值为 −15.45 dB，独立求解为 −18.23 dB，暂不能据此确认谐振。短针座截去了部分结构，对接模型保留芯针台阶与下部气隙，均用于诊断。

数据中的 `main`、`short`、`mate` 依次对应上表三行，旧板依次为 `base`、`oldshort`、`oldmate`。`wave`、`ring` 为历史无板单体的弹针底面波端口和集总端口。

[层叠回读](transitions/J20/Stackup.csv) · [收敛与重叠设置](transitions/J20/Validation.csv) · [扫频](transitions/J20/S_parameters.csv) · [独立频点](transitions/J20/Spots.csv) · [双端 TDR](transitions/J20/TDR_20ps.csv) · [PPT 读图值](transitions/J20/PPT_reference.csv)

## U5 BGA 焊盘与换层过渡

[四页诊断报告](transitions/BGA/BGA_Review.pdf)对照 H036 第 17 至 23 页。四个 50 Ω 集总端口均开启寄生电感校准，按 A11−A10、LINE_P−LINE_N 转换为差模。93 Ω 差分参考由 PPT 的 TDR 尾部估计，共模保持 25 Ω。表中 S 参数为 28 GHz 单频直算，TDR 采用 50 MHz 至 56 GHz 的复数扫频数据和 20 ps 高斯上升沿。

| 模型 | Sdd11 | Sdd21 | DSP 端 TDR |
|---|---:|---:|---:|
| [表层直出，L2 双圆 R11 mil](transitions/BGA/BGA_Pad.pdf) | −23.79 dB | −0.106 dB | 93.08–96.76 Ω |
| [L1 至 L4 换层，长圆端部 R13.5 mil](transitions/BGA/BGA_Via13.pdf) | −26.55 dB | −0.105 dB | 91.25–94.81 Ω |

表层取自 RX8 五层 M2 裁片。换层试板沿用相同球位并重建 L4 局部地铜，以铜柱等效信号微孔。表层的高阻峰与 PPT 的低阻谷方向相反，换层的 28 GHz 直算与扫频 Sdd11 相差 1.65 dB。原端口参考面、叠孔结构和时域设置仍需核对。

报告第 2、3 页以橙色虚线叠加 [PPT 参考曲线](transitions/BGA/PPT_reference.csv)。原图双端反射几乎重合，虚线表示共同走势，28 GHz 取两端标注均值。标签遮挡处按标注值插值。TDR 沿用原图的 Diff1、Diff2 和时间轴，未对齐峰谷。参考曲线仅供读图比较。

[单频、扫频和校准对照](transitions/BGA/metrics.csv) · [55.45 GHz 复算](transitions/BGA/spot55.csv) · [几何检查](transitions/BGA/geometry.csv) · [求解与工程核验](transitions/BGA/validation.csv)

## 0201 100 nF 电容过渡

[六页反射与 TDR 诊断报告](transitions/Cap100nF/Cap_Diagnosis.pdf)对比了端头、焊锡、端口和参考层挖空。下表的 S11 取 28 GHz 独立求解值，TDR 取 50 MHz 至 56 GHz 扫频、20 ps 高斯上升沿下的双端最高值。

| 结构 | 原尺寸单页 | 调整后单页 | S11 变化 | TDR 峰值变化 |
|---|---|---|---|---|
| L1 表层，L2 矩形挖空宽度 | [14 mil](transitions/Cap100nF/TinFlat14.pdf) | [11.5 mil](transitions/Cap100nF/TinFlat115.pdf) | −28.67 → −44.75 dB | 51.47 → 50.42 Ω |
| L1 至 L4 换层，L2 过孔挖空半径 | [16 mil](transitions/Cap100nF/TinVia.pdf) | [12 mil](transitions/Cap100nF/TinVia12.pdf) | −23.36 → −32.90 dB | 53.33 → 51.99 Ω |

四个模型使用铜端头、30 μm 无铅焊锡和 100 nF 集总电容。焊锡形貌待切片确认。L4 端口有额外模式提示，52 GHz 附近的波动尚未确认为物理谐振。候选尺寸用于进一步验证。

[28 组对照数据](transitions/Cap100nF/metrics.csv) · [TDR 算法复核](transitions/Cap100nF/TDR_checks.csv) · [几何检查](transitions/Cap100nF/shape_checks.csv) · [材料、收敛与工程摘要](transitions/Cap100nF/audit.csv)

## RX8 五层裁剪工程

### M2 · 间隙略厚的绿油

[M2 裁剪单页及截面](cuts/RX8_5L/J15_RX8_5L_M2.pdf) · [12 个截面的 HFSS 取点记录](cuts/RX8_5L/M2_mask_check.csv)

本次使用 `J15_RX8_5L_M2.aedt`。L1 铜厚 35 μm。非开窗区的铜上绿油从铜面量起为 15.24 μm，差分线间和两侧对地间隙的绿油从基材量起为 17.78 μm。两者相差 2.54 μm，均为试建值。铜上覆油沿梯形铜的底面轮廓延伸到间隙填料，侧壁按阶梯近似。J15 与 DSP 处去掉开窗内高于间隙填料的阻焊。L4 无铜区仍填 PP 1078。其余层叠、端口和扫频设置沿用初版。

重新打开后，在 12 个截面各抽查 3 处间隙和 2 处铜上覆油。每处在目标表面上下各偏移 0.05 μm，60 处均内侧命中绿油、外侧仅为空气域。在 Y = 20 mm 另查两根线的侧壁和 L4 无铜区，均命中预期介质。HFSS 严格设计校验通过，尚未求解。

M2 工程 SHA-256 为 `eb9a924506118bc8dabf6094162fc535f37666aabc41808792ef07941433dac8`。

### 初版 · 保留供追溯

[RX8 五层单页](cuts/RX8_5L/J15_RX8_5L.pdf)对应 `J15_RX8_5L.aedt`。从原工程另存，保留 L1 至 L5、J15 加密连接器、DSP 侧 4 颗锡球和 107 个地孔。RX8 在 L1 直连，参考 L2。4 个 50 Ω 单端端口用于提取差分 S 参数，其他差分对未另加端接。

- 五层铜均为 35 μm。L1 走线和共面地按每侧退让 0.5 mil 试建梯形，主线宽面 9.3 mil、窄面 8.3 mil。内层保留原铜形。
- L1 铜间绿油从基材起高 35.56 μm，铜上覆油 15.24 μm。J15 区域在 Y ≤ 15.45 mm 处将阻焊截至铜面，DSP 四处开窗直径 0.38 mm。开窗为几何近似。绿油 Dk 3.50、Df 0.025，未启用 HVLP 铜箔粗糙度修正。
- L1–L2 和 L3–L4 各用 127 μm PP 2116，Dk 3.07、Df 0.0022。L2–L3 为 200 μm TU-933+ 芯板，供应商给出的 Dk 为 3.24、Df 为 0.0025。L4–L5 用 408 μm PP 1078（RC 72%），Dk 3.07、Df 0.0020。按上下各四层的压合假设，L4 无铜区也填 PP 1078。两种 PP 的 Df 暂按参考图取值。

工程重新打开后通过 HFSS 严格设计校验。BCM87803 使用 26.5625、28、56 GHz 自适应频率，Wideband 插值扫频范围为 62.5 MHz 至 56 GHz。尚未求解，后文的 RX8 阶段数据来自旧工程。

本地工程 SHA-256 为 `1fbf81e7003874dcc4c3ee0b645a9191585c4287763b662a3c4f46cbc4ec06c2`。

## TU-933+ 八层差分 CPWG 试件

[单页截面图](stackup/TU933P_CPWG_95.pdf) · [高清 PNG](stackup/TU933P_CPWG_95.png)

试件取 1208 阻抗表的 95 Ω 方案。外层铜按 35 μm，L1 铜间及铜上建阻焊，L4 铜间填 PP 2116。每侧 0.5 mil 蚀刻退让为试建假设。两处 0.2 mm 芯板按供应商数据取 Dk 3.24、Df 0.0025。铜箔 Rz 1.5 μm 仅记录。绿油与 PP 的 Df 暂取参考图。

HFSS 已回读独立 5 mm 直段试件的 32 个实体和介质参数。该试件未设置端口或求解。下列连接器裁剪工程和 RX8 数据仍对应原模型，100 Ω 为差分参考阻抗。评估原模型约 94 Ω 的 TDR 中段时应同时考虑 95 Ω 设计目标和原填充设置。

## 裁剪与端口

| 需要核对的内容 | 报告 | 配套数据 |
|---|---|---|
| 32 个单对工程 | [分通道单页](cuts/Single_Diff/) | [工程名、层、孔、端口、内存建议和文件摘要](cuts/Single_Diff.csv) |
| 两个联合工程 | [J15](cuts/ALL_DIFF/J15_All64/J15_All64.pdf) · [J20 与 J21](cuts/ALL_DIFF/J20_J21_All64/J20_J21_All64.pdf) | [激励顺序及针脚](cuts/ALL_DIFF_Port_Map.csv) |
| J15 裁边验证 | [边界与焊盘复核](ports/J15_Cut.pdf) | [裁剪端口](ports/Cut_Ports.csv) · [10 mm 与 20 mm 的几何检查](ports/Crop_Checks.csv) |
| 端口映射 | [全项目端口核对](ports/Port_Map.pdf) · [J15 映射图](checks/J15_mapping.svg) | [64 条路径](ports/Paths_64.csv) · [128 个端口](ports/Ports_128.csv) |
| 低频检查 | [光模块侧](checks/RX8_result.svg) · [射频侧](checks/RF_result.svg) · [10 mm 版](ports/Check62_Result.svg) | [夹具和通道对照](ports/Checks_62p5MHz.csv) · [10 mm 数据](ports/Local_10mm_62p5MHz.csv) · [Touchstone](checks/) |

以裁剪工程清单中的实际激励名为准。64 条单端路径的 DSP 球位、PCB 极性、连接器脚号、层别及模块导体或串联电容已交叉核对。端口复核表中的 R2 原端口用于追溯旧分组，尤其是 J15 的 RX 相邻通道错配。几何与映射一致不代表全部通道已完成电气验证。

单对工程用于分析本对传输和反射。联合工程仅覆盖同一工程内共同保留的通道间耦合。HFSS 设计校验和低频诊断各有适用范围，宽带收敛、串扰及内存峰值需要对应求解结果。清单中的工程路径为原交付包相对路径。归档表省略了部分几何坐标，Touchstone 已去除本地路径注释。

## RX8 阶段数据

### 2026-12-21 08:11 · 123 点

[三页分析报告](rx8/tdr_123/RX8_0811.pdf)采用[原始 .sd](rx8/tdr_123/J15_RX8_TOP_DV19839_SOL19617_M0_V19880_20261221_0811.sd)中的四端口复数矩阵。前一快照的 59 点全部保留，新增 64 点。28 GHz 以内的 66 个已采样点中，最大差模插损为 1.30 dB，位于 27.28125 GHz。20 ps 上升时间下，DSP 与 J15 近端的表观阻抗分别达到 112.8 Ω 和 90.3 Ω。快照不能证明宽带插值已收敛或预加重后的眼图合格。

差分 CPWG 主直段线宽 9.30 mil，两线净距 9.70 mil，P、N 至同层地铜的净距均为 10.02 mil。J15 端短直段两线净距为 14.32 mil。TOP 与 L2 间的介质厚度为 127 μm。本地交付工程中，TOP 铜层缝隙的填充材料名为 `AIR`，其相对介电常数实际为 4.3。应先核实实板阻焊和填充条件，再判断中段约 94 Ω 的表观阻抗偏低是否与材料设置有关。

[模型、叠层与求解参数](rx8/tdr_123/RX8_model.csv) · [四端口 Touchstone](rx8/tdr_123/RX8_raw_123.s4p) · [混合模复数及新增点标记](rx8/tdr_123/RX8_mixed_123.csv) · [反射系数网格](rx8/tdr_123/RX8_uniform_reflection.csv) · [双端 TDR 与前次对照](rx8/tdr_123/RX8_TDR_20ps.csv)

原始文件 SHA-256 为 `8ead5b2a2a60ffa4618b4caf2b67b97ccceabbee2b0253dcb442da971fde64b6`。两次分析沿用相同的端口极性和时域计算方法，详见下文。

### 2026-12-20 23:41 · 59 点对照基线

两份报告共用 `J15_RX8_TOP` 在 2026-12-20 23:41 的[服务器原始 .sd](rx8/tdr_59/J15_RX8_TOP_DV19839_SOL19617_M0_V19880_20261220_2341.sd)。文件中首个 DataPoint 与另 58 个 freq 块共提供 59 个频点，每点包含完整的 4 × 4 复数 SMatrix。该快照来自扫频过程，不能据此判定全频带收敛，也不能用于评估后续端接方案的改善幅度。

原始文件 SHA-256 为 `6e1ad77bd6f46f8827fd254529f2b0a4bd441998bff7d724021b76fda17c7927`。

| 分析 | 结论与限制 | 数据 |
|---|---|---|
| [混合模 S 参数](rx8/tdr_59/RX8_S_59.pdf) | 直接使用 .sd 复数矩阵。56 GHz 时，DSP 侧差模反射功率约 87.09%，传至 J15 的差模功率约 2.36%，两端共模功率合计约 0.25%。 | [16 项混合模复数与 dB](rx8/tdr_59/RX8_mixed_59.csv) · [同频点单端 Touchstone](rx8/tdr_59/RX8_raw_59.s4p) |
| [23:41 双端 TDR](rx8/tdr_59/RX8_TDR.pdf) | 从 59 个复数频点初估单程延时 184.4 ps。20 ps 上升时间下，DSP 侧近端峰值约 111.2 Ω，J15 侧近端谷值约 91.1 Ω。插值和端口寄生会影响读数，待最终扫频复核。 | [四端口采样](rx8/tdr_59/RX8_raw_59.s4p) · [差模复数](rx8/tdr_59/RX8_complex_59.csv) · [均匀反射网格](rx8/tdr_59/RX8_uniform_reflection.csv) · [时域阻抗](rx8/tdr_59/RX8_TDR_20ps.csv) |

四端口按 A10、A11、Pin42、Pin41 排列，单端参考 50 Ω。按 PCB 极性以 A11 减 A10、Pin42 减 Pin41，分别除以 √2。两端差分参考为 100 Ω。TDR 用 20 GHz 以下传输相位的斜率估计单程延时，补偿延时后对复反射系数线性插值，再恢复延时。网格从直流到 56 GHz，间隔 62.5 MHz。直流取最低频反射实部，虚部取零。施加高斯边沿和 45–56 GHz 余弦渐消窗，逆变换后积分得到阶跃反射系数 ρ，按 100 × (1 + ρ) / (1 − ρ) 换算表观阻抗。插值点数不代表独立求解点数。

[60 针检查](rx8/interfaces/J15_RX8_TOP_60pins.csv)和[厂商接口对照](rx8/interfaces/J15_Vendor_vs_RX8.csv)对应原四端口裁剪版。[DSP 双端端接表](rx8/interfaces/J15_RX8_DSP_Terminated_map.csv)对应另一个保留 16 对路径的工程，只有 RX8 主动激励，剩余 15 对在两端各以每线 50 Ω 端接。两版的板宽与叠层保留范围也有差别。

---

<div align="center"><a href="https://github.com/Aphranda/ADS_AUTO_SIM">ADS_AUTO_SIM</a>　·　<a href="https://github.com/Aphranda">https://github.com/Aphranda</a>　·　01 / 01</div>
<span style="color:#FFFFFF">Aphranda</span>
