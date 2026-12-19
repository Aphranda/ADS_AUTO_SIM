> 本文保留早期中间工程记录。当前母版已加入 384 颗锡球、封装侧铜焊盘及 128 个激励。装配、两对端口验证和服务器交付请使用[完整工作流](../../../../docs/HFSS_BOARD_WORKFLOW.md)。

# HFSS 连接器装配

在 AEDT 2026 R1 打开 DSP_HFSS_Connectors.aedt。PCB.aedt 为 3D Layout，PCB3D.aedt 为裸板三维导出。DSP_Assembly.aedt 和 check_copy.aedt 是未恢复 RX7 的中间文件，请勿用于仿真。

- PCB.brd 来自 workflows/20261218_223702_584313/rect/model.brd，SHA256 相同。板面 Z = 1.036999958 mm，原有 3317 个 via 实体。模型沿用矩形 GND、五层导体和原走线。
- J15 使用 OSFP.a3dcomp 加密模型，局部轴 X、Y、Z 对应板坐标 Y、Z、X。供方文件标识 UE62 A1020 与原封装 UE62A10123000T 不完全相同。可见接触排中心与焊盘排中心纵向相差约 0.049 mm。可见端子覆盖 32 个高速和 20 个地脚，不含 14–17、44–47 的电源和控制脚。
- J20、J21 各用 16 个 TH_HFSS.step 单通道，按原板正负 45° 排列。单元外壳按 4 mm 节距裁切合并，省略机械定位柱。TH50J-16 文件与原 TH40J 封装命名不同。外壳使用 brass，绝缘体 TH_PEEK 相对介电常数 3.2、损耗角正切 0.0013，内外导体以铜近似铍铜。
- 仅在 HFSS 补 J15 的 19、20 脚矩形焊盘，尺寸 0.30 × 1.20 mm，合并到 TOP_L127、TOP_L113，顶层地共同开窗 1.15 × 1.45 mm。其他位置沿用精简板铜形。
- pin_check.csv 按原板接触中心在板内 Z=1.025 mm 和触点内 Z=1.047 mm 采样。Allegro net 为源板网名。该检查不证明端子接触面积、全链路连通性或阻抗。TH 弹针尖端接触、缺失器件及焊盘、材料参数和加密组件端口需在求解前核实。未设置外部激励，未求解。

## 本机生成顺序

layout.py 由 PCB.aedb 导出裸板。make_th.py 用 gmsh 生成 TH 分组 STEP。AEDT 内运行 assemble.py 装配，待关闭后复制 DSP_Assembly.aedt 为 check_copy.aedt，再在 AEDT 内运行 restore_rx7.py。check_pins.py 读取 final_contacts.txt 输出 CSV。脚本使用本机绝对路径，日志追加写入，重跑前请另存旧结果并移走旧日志。
