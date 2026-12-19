# 从 Allegro 核心板到带连接器的 HFSS 求解

适用对象为当前 BCM87803 板。工作目录 H 为 [hfss_connectors](../projects/dsp_cpwg_baseline/allegro_core/hfss_connectors)，A 为其上级 allegro_core。所有 W 命令均在仓库根目录运行。先确定要复核已有工程，还是从新板重建。

## 已有工程的最短路径

1. 用 W22 重查现存的布局和 HFSS 回读证据，W23 重算交付包的哈希。两者均不启动求解。
2. 服务器上解压 H/RX1_1GHz_4port.zip，在解压目录运行 .\Run.ps1。脚本复制到独立 Run_ 目录，运行 Test1GHz 并导出 S4P。使用 AEDT 2026 R1。已启动的本地 RX1 任务不用重复启动。
3. 结果在 H 时跑 W24。在其他位置则将整个 Run_ 目录带回，使用下方带 --base 的命令。保留同名 .aedtresults。记录 JSON 在 projects/dsp_cpwg_baseline/runs 下。缺失结果、报错或超限都会失败。确认信号路径和极性后再安排高频求解。
4. 解压 H/HFSS_Server_35.zip。按需运行 Pair_01、其他各对或 All128。只有需要单独的串扰报告工程时才重复求解 NEXT、FEXT。详见 [服务器说明](../projects/dsp_cpwg_baseline/allegro_core/hfss_connectors/ServerGuide.md)。

~~~powershell
$env:PYTHONUTF8 = '1'
python tools/workflows/run_workflow.py w22_hfss_geometry
python tools/workflows/run_workflow.py w23_hfss_archive
python tools/workflows/run_workflow.py w24_hfss_rx1

# 仅对外部服务器运行目录使用以下两行，将示例目录替换为实际路径
$env:PYTHONPATH = "$PWD/.deps;$PWD/src;$PWD"
python tools/workflows/audit_hfss_board.py result .\rx1_review.json --base D:\HFSS\Run_Example
~~~

## 改板与重建顺序

使用独立目录，保留原始 BRD、厂商文件、上轮工程和日志。工具为 Allegro 24.1、Extracta、AEDT 2026 R1 及 Python 3.11+。主机端 Python 使用仓库 .deps、.simads/cadlib 和 src。含 ScriptEnv 的文件在 AEDT 内运行。H 内建模脚本是本板的分步脚本，部分写死工作路径、对象名、变换和已有文件名，部分会覆盖另存文件。换目录先校对 root、源文件名、坐标与单位。换版后重导出全部下游证据，勿把上次的 PASS 当作新板证据。

### 1. 原尺寸、Neck、过孔与铺地

- 以 Allegro 原生走线、圆弧和 padstack 为准。对照 routes.csv 和原图检查宽度变化，按网络、层、原宽列出命中段。A/settings.il 使用 mil，空规则保留原尺寸。相同宽度可能同时命中非颈缩段。运行 A/run.ps1 -Mode rect 或 conformal，在 edit.log 查命中数，并对 variant.brd 重新查 DRC 和过孔层跨。
- 用 W19 矩形、W20 随形，或一次运行 python tools/workflows/run_workflow.py w21_gnd_both --set margin_mm=10。保留原 L1–L5，BOTTOM 对应原 L5_GND。复核 TU933P 总厚 1.037 mm、上下外层各 35 µm。移除 L6–L8 后，按坐标整组处理叠孔，检查孔壁、焊环、避让及终止层。上游恢复过 14 个独立地孔，裁板不重建信号孔。
- 删元件后检查原生网络名，只有 ATR_RETAIN_NET_NAME 的路径需恢复同网名，再铺动态铜。端帽内补铜必须完全落在原同网铜内。检查 TOP 固定开窗。对照原板规则、坐标、网络、限值和实测值。当前两版均有 17 条原有 Neck 违规，新增为零，状态 REVIEW。
- 本次 HFSS 基线采用 workflows/20261218_223702_584313/rect/model.brd，3237 地孔和 80 信号孔。随形版有 2820 地孔，改用随形版需重查回流区和边界影响，不能直接复用矩形版的 3317 个孔或 W22 基准。详见 [裁板说明](../projects/dsp_cpwg_baseline/allegro_core/README.md)。

### 2. PCB 导入、焊盘与电气连接

1. 将审核后的 BRD 副本命名 PCB.brd，记录 SHA256。从 3D Layout 导入生成 PCB.aedb，layout.py 导出 PCB3D。对比板面 Z、层叠和过孔。参考 H/README.md 的初装流程。先恢复 J15 的 19、20 脚及开窗，再检查 RX7，避免保留早期缺脚装配。
2. build.py、finish.py 从 DSP_HFSS_Connectors 依次生成 DSP_Board_AC、DSP_Board_RLC。恢复 U5 高速和必要地焊盘，保留 C152–C183 的两侧焊盘，用 32 个串联 100 nF Lumped RLC 跨接。当前模型未含 ESR、ESL，后续用实测器件模型时先移除等效支路，防止并联重复。
3. 按每个接触面计算同网相交面积 A 与覆盖率 A/焊盘面积，另测异网地间隙。检查 overlap.csv 中的 160 个位置，零重叠、负间隙或异常小覆盖须定位到具体焊盘。非零相交只能做初筛，仍要看 Z 方向接触和导体名。vcheck.py 对板级副本回读。对照 HFSS_paths.csv 的 96 段与 hfss_vias.csv 的 80 孔，确认 40 组跨层孔两端共用正确内层导体。电容两端须保持不同直流网。全板 IdentifyNets 曾遇内存不足，逐孔检查无法排除所有短路。

### 3. 连接器分步装配

- J20 单通道先查截面和连续性。机械 STEP 芯针相隔 2 mm，使用厂商 HFSS 单元补齐，避免外观正常但内部断路。按 [射频模型记录](../projects/dsp_cpwg_baseline/allegro_core/hfss_connectors/RF_notes.md) 设置黄铜、铍铜和 PEEK。rf_run.py、arrayrun.py 依次验证单通道和 16 通道，28 GHz 两端各 50 Ω，核查 S2P、S32P 和自适应 ΔS。原始独立模型阵列最终 ΔS 为 0.004737。独立模型不含装板接触。
- 保留厂商 OSFP 原件。merge_vendor.py、restore_material.py 检查设计复制与材料冲突，复开确认铜材。just.py、one.py 从 DSP_OSFP_Integrated 建立可编辑的连接器设计。曾遇截图导出失败，检查另存和重新打开记录，不凭截图判断复制成功。独立设计只保留一件 J20 供调材。
- board_ports.py 在板级替换 J20、J21，板侧用直径 0.10 mm 的等效接触面，检查芯针至信号铜、外壳至地和芯针对外导体隔离。板侧撤除测试端口，外侧各留 16 个。board_ports.txt 应有 32 个接触成功记录。
- install_j15.py 生成 DSP_J15_MCB_RF。保留加密组件与模块侧 MCB，去除板侧 HCB，避免重复 PCB。清点 MCB 122、HCB 0、可见接触 52。原厂 64 个夹具端口没有自动继承，模块端另设 32 个集总端口。8 个电源和控制脚未建模。若加密组件载入失败，先核对版本、组件路径和许可，再在独立副本验证厂商设计。未确认参考面前不级联带夹具的 S 参数。

### 4. U5 锡球与端口母版

- balls.py 用 features.json 生成 DSP_Balls.step、DSP_Lands.step、launch.json。64 个信号球和 320 个地球，采用无铅 SnAgCu 截球。直径 0.30 mm、高 0.20 mm、球顶铜焊盘 0.15 mm 见方、厚 0.025 mm 都是建模假设。0.5 mm 球距不能充当球高。
- PCB 焊盘面 Z=1.037 mm，锡球至 Z=1.237 mm。端口片从封装侧信号焊盘侧壁跨到邻近地焊盘，Z=1.2495 mm，宽 0.08 mm。积分线从信号指向地。RX1 的 D2 参考 D3，D1 参考 C1。这样保留完整锡球路径，未加入封装走线或有源 DSP。若要对齐裸板参考面，须另建裸板副本。
- master2.py 生成 Master_1GHz。复制已保存的母版到 ReadBase.aedt 再执行 readbase.py。核对 4498 个实体、1 个加密组件、384 个锡球、128 个激励、32 个电容。MaterialOverride=True，SkipIntersection=False，EntityChecks=Strict。允许导体覆盖介质不能解决异网短接。执行 W22，失败时查看 JSON 指明的位置及原始日志。

### 5. 两对端口与服务器工程

1. diagnose.py 在缺少全矩阵时写入 Staging/ports.json 和 pairs.csv。verified=false 表示几何推断。保持此标记，勿用单条 RX1 结果证明全部 32 对。将关闭后的母版副本放入独立 Staging，按当前映射使用 optstage.py 生成 All128、NEXT、FEXT 和前 16 对，prepare.py 生成射频 16 对。prepare2.py 仅用于从已有 Pair_17 恢复 18–32，正常首跑不用。先检查同名输出是否已存在。已获实测全矩阵的分支再用 generate_server.py。
2. 本地从 Pair_01 副本生成 RX1_1GHz.aedt，rxpilot.py 将扫频改为 1 GHz 单点。解压验证包则直接运行 Run.ps1。4 个 50 Ω 单端口按 PCB 极性分组，连接器端 MCB_TX1N / MCB_TX1P，DSP 端 D2 / D1，其余 124 个匹配端接。RX1 本身没有 AC 电容。共计 156 个 RLC。HFSS 仍会检查整板几何和网格。查看 .profile、.EMConvData 和日志，只有锁文件或脚本返回不能证明成功。
3. W24 按端口名排序，差分变换为 (P−N)/√2。要求 1 GHz、有限值、50 Ω、至少两轮、最大 ΔS ≤ 0.035。附加排障阈值为最大奇异值 ≤ 1.01、最大互易偏差 ≤ 0.01、双向差分传输高于 −20 dB。这些是本次初筛值，不能代替器件指标。用 check_rx.py 输出幅相 CSV，核对单端直通与交叉耦合、极性、Sdd11 和 Sdd21。若传输过弱，依次查 MCB 通道号、积分方向、接地短路、锡球接触和过孔层跨。仅修改诊断副本。
4. 服务器设置为 26.5625、28、56 GHz 多频自适应，62.5 MHz 至 56 GHz 插值扫频，步长 62.5 MHz。对应 BCM87803 的 53.125 GBd 标称和 56 GBd 上限所取奈奎斯特频率，56 GHz 为分析扩展。各分对工程保留 4 个端口。NEXT 观察激励同侧、FEXT 观察异侧，DSP 和连接器两个方向各 32 份报告。用同一激励下其余 31 对作为受扰对。
5. 在新交付目录运行 pack35.py，勿覆盖历史 ZIP。W23 解压流式复核 43 个 SHA256、35 个工程、32 对映射和验证包 CRC。portability.py 将每个 Staging 文件单独复制重开，检查设置、端口、材料和报告。换包时使用新日志，避免按旧文件名跳过。reopen_pending 仅汇总已有日志，尚未完成重开时不得宣称全部迁移通过。解压到服务器后仍需确认许可及加密组件可用。
