# RX1 双差分端口验证 · AEDT 2026 R1
解压至本地短路径。可以直接打开 RX1_1GHz.aedt 求解 Test1GHz，也可在该目录打开 Windows PowerShell 执行以下命令。

    .\Run.ps1

未配置 ANSYSEM_ROOT261 时请用 -Aedt 参数指定 ansysedt.exe 完整路径。脚本每次创建独立 Run_ 时间目录，复制工程并调用 AEDT 自带脚本环境，导出 50 Ω 的 RX1_1GHz.s4p。运行期间查看 status.txt 和 solve.log。请另查收敛曲线，导出文件本身不能证明收敛。

可选后处理需 Python 3、numpy 和 scikit-rf。执行 python check_rx.py <S4P文件路径> 得到同名 CSV。差分端口 1 按 PCB 极性取 MCB_TX1N / MCB_TX1P，端口 2 为 DSPPORT_D2 / DSPPORT_D1。J15 映射为几何推断。该通道无串联电容，板上保留全部 32 个 100 nF 理想电容。124 个其余端口以 50 Ω 端接。J20、J21 保留几何，未激励。

1 GHz 单点，零阶基函数，最多三轮，最大 ΔS 目标 0.035，仅用于验证。高频结果请另跑服务器包内的对应工程。本压缩包仅含输入及脚本。
