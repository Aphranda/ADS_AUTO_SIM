# J15 RX1 至 U5 · HFSS 2026 R1 精简验证版

解压到本地短路径，打开 RX1_Slim.aedt 的 HFSSDesign1，运行 Test1GHz。也可在 PowerShell 运行 .\Run.ps1，程序在独立 Run_ 目录求解副本并导出 RX1_Slim.s4p。若 ANSYSEM_ROOT261 未配置，使用 -Aedt 指定 ansysedt.exe。运行 python check_rx.py <S4P路径> 导出差分幅相 CSV，需 numpy 和 scikit-rf。应再核对 HFSS 自适应收敛记录。

- 从原尺寸 RX1_1GHz 副本筛选。保留原五层地平面、介质、辐射边界、J15 加密组件、122 个 MCB 实体，以及两条 RX1 信号线。完整母版和服务器工程独立保留。
- 4 个单端集总端口每个 50 Ω。按 PCB 极性排列为 MCB_TX1N / MCB_TX1P 及 DSPPORT_D2 / DSPPORT_D1。模块侧极性依几何推定。DSP 信号锡球、49 颗附近地球和球顶焊盘保留。D2 参考 D3，D1 参考 C1。球径 0.30 mm、高 0.20 mm 为假设。
- 保留距 RX1 走线铜、焊盘和端口投影 3 mm 内的地孔，并保留 J15 各地脚中心 1.5 mm 内的地孔。孔心按原始 Allegro XY 筛选，同坐标整组保留。4 个信号孔与 374 个地孔共 378 个。via_selection.csv 包含所有原孔和筛选结果。via_selection.png 为板面投影，图中端口在不同高度。
- 移除 J20、J21、无关信号、负载和端口面。RX1 本身无 AC 电容。其余网络的 32 颗电容随通道移除。板上原有的铜层开窗未重新填补。保留的 J15 非目标触点不再匹配端接。适合快速检查，无法代替全板串扰和插损结果。
- 总实体 625。允许材料覆盖，严格实体检查，保留相交检查。1 GHz 零阶单点，最多 3 轮，最大 ΔS 目标 0.035。slim.log.txt 记录保存及重开后的接触采样。包中不含已求解结果。
