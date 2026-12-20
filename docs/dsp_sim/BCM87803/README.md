# BCM87803 仿真报告与数据

2026-12-20 归档。先看[全板和精简模型说明](../BCM87803_HFSS_Models.pdf)、[单对裁剪合订本](cuts/Single_Diff_Cut_View.pdf)和[联合裁剪合订本](cuts/ALL_DIFF_Cut_View.pdf)。工程名用于与服务器任务核对。这里收录报告和结果数据，原始设计、求解工程和厂商模型留在本地。

## 裁剪与端口

| 需要核对的内容 | 报告 | 配套数据 |
|---|---|---|
| 32 个单对工程 | [分通道单页](cuts/Single_Diff/) | [工程名、层、孔、端口、内存建议和文件摘要](cuts/Single_Diff.csv) |
| 两个联合工程 | [J15](cuts/ALL_DIFF/J15_All64/J15_All64.pdf) · [J20 与 J21](cuts/ALL_DIFF/J20_J21_All64/J20_J21_All64.pdf) | [激励顺序及针脚](cuts/ALL_DIFF_Port_Map.csv) |
| 早期试裁 | [三份试裁单页合订本](pilot/BCM87803_Cut_Review.pdf) · [J15 边界与焊盘复核](ports/J15_Cut.pdf) | [试裁单页与地孔候选](pilot/) · [裁剪端口](ports/Cut_Ports.csv) |
| 端口映射 | [全项目端口核对](ports/Port_Map.pdf) · [J15 映射图](checks/J15_mapping.svg) | [64 条路径](ports/Paths_64.csv) · [128 个端口](ports/Ports_128.csv) |
| 低频检查 | [光模块侧](checks/RX8_result.svg) · [射频侧](checks/RF_result.svg) · [10 mm 版](ports/Check62_Result.svg) | [夹具和通道对照](ports/Checks_62p5MHz.csv) · [10 mm 数据](ports/Local_10mm_62p5MHz.csv) · [Touchstone](checks/) |
| 历史规划 | [单对目录草案](planning/single/Review.html) · [联合裁剪与内存试算](planning/all/Review.html) | 下载 HTML 后可离线查看。规划阶段的估算与端口候选以交付清单和实际回读为准。 |

单对工程用于分析本对传输和反射。联合工程仅覆盖同一工程内共同保留的通道间耦合。HFSS 设计校验和低频诊断各有适用范围，宽带收敛、串扰及内存峰值需要对应求解结果。清单中的工程路径为原交付包相对路径。归档表省略了部分几何坐标，Touchstone 已去除本地路径注释。

## RX8 阶段数据

下列两个快照来自早期四端口 `J15_RX8_TOP` 的服务器宽带扫频。两者均早于 DSP 双端端接对照工程，不能用于判断加负载后的改善幅度。

| 快照 | 结论与限制 | 数据 |
|---|---|---|
| [23:15 幅值分析](rx8/magnitude_56/RX8_56.pdf) | 56 个幅值采样点。896 点曲线用于展示频域趋势，缺少相位，不能重建 TDR。 | [原始幅值](rx8/magnitude_56/RX8_samples_56.csv) · [保形插值](rx8/magnitude_56/RX8_pchip_896.csv) |
| [23:41 双端 TDR](rx8/tdr_59/RX8_TDR.pdf) | 从 59 个复数频点初估单程延时 184.4 ps。20 ps 上升时间下，DSP 侧近端峰值约 111.2 Ω，J15 侧近端谷值约 91.1 Ω。插值和端口寄生会影响读数，待最终扫频复核。 | [四端口采样](rx8/tdr_59/RX8_raw_59.s4p) · [差模复数](rx8/tdr_59/RX8_complex_59.csv) · [均匀反射网格](rx8/tdr_59/RX8_uniform_reflection.csv) · [时域阻抗](rx8/tdr_59/RX8_TDR_20ps.csv) |

四端口按 A10、A11、Pin42、Pin41 排列，单端参考 50 Ω。按 PCB 极性以 A11 减 A10、Pin42 减 Pin41，分别除以 √2。两端差分参考为 100 Ω。TDR 用 20 GHz 以下传输相位的斜率估计单程延时，补偿延时后对复反射系数线性插值，再恢复延时。网格从直流到 56 GHz，间隔 62.5 MHz。直流取最低频反射实部，虚部取零。施加高斯边沿和 45–56 GHz 余弦渐消窗，逆变换后积分得到阶跃反射系数 ρ，按 100 × (1 + ρ) / (1 − ρ) 换算表观阻抗。插值点数不代表独立求解点数。

[60 针检查](rx8/interfaces/J15_RX8_TOP_60pins.csv)和[厂商接口对照](rx8/interfaces/J15_Vendor_vs_RX8.csv)对应原四端口裁剪版。[DSP 双端端接表](rx8/interfaces/J15_RX8_DSP_Terminated_map.csv)对应另一个保留 16 对路径的工程，只有 RX8 主动激励，剩余 15 对在两端各以每线 50 Ω 端接。两版的板宽与叠层保留范围也有差别。

---

<div align="center"><a href="https://github.com/Aphranda/ADS_AUTO_SIM">ADS_AUTO_SIM</a>　·　<a href="https://github.com/Aphranda">https://github.com/Aphranda</a>　·　01 / 01</div>
<span style="color:#FFFFFF">Aphranda</span>
