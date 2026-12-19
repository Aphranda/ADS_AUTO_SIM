# DSP 核心走线和过孔

[矩形与随形 GND 工作流](../../../docs/WORKFLOWS.md) 从 core_TU933P_1oz_GND.brd 的副本重新铺铜。使用 workflows 下本次运行的 rect/model.brd 或 conformal/model.brd。根目录的旧矩形版和随形版存在无网名线路的 DRC 问题，仅供对照。

## 生成和复核

在仓库根目录执行下列任一命令。

```powershell
python tools/workflows/run_workflow.py w19_gnd_rect
python tools/workflows/run_workflow.py w20_gnd_conformal
python tools/workflows/run_workflow.py w21_gnd_both --set margin_mm=10
```

工作流输出保留原 L1 至 L5，铜厚均为 35 µm，TU-933+ 总厚 1.037 mm。BOTTOM 是原 L5_GND，贯通地孔终止于该层。根目录 stackup.csv 是八层源板叠层，五层输出以各模式目录内的 stackup.csv 为准。删除器件后部分信号线只剩 ATR_RETAIN_NET_NAME。重铺前在无网名路径端帽内部添加 4 mil 见方的同网铜，恢复原生网名。回读验证这些矩形完全在同网铜内。原有 TOP 固定开窗约 10 mil，修改参数后需复核。未设置 HFSS 端口。

原始 80 个信号过孔均保留。上游输入板中的 14 个 VIA0_25D0_5 接地孔是移除器件后按原坐标、孔型恢复的独立孔。工作流不新建过孔，仅删除焊盘超出边界的地孔，叠孔按坐标整组处理。all_vias.csv 为输入清单，输出以实际 readback.csv 为准。原板 17 条颈缩违规保存在 original_neck_drc.txt，审核时单列，不修改线宽或放宽规则。

## 参数修改

routes.csv 给出原始信号网名、层和线宽。运行 .\run.ps1 -Mode rect 或 .\run.ps1 -Mode conformal 默认选择相应模式最近一次 PASS 或 REVIEW 的板。可用 -RunId 指定 workflows 中的时间戳目录。参数修改产生独立副本，修改后重新检查 DRC。

1. 在 settings.il 取消所需示例行的分号并设置参数，单位 mil。线宽按网络列表、层、原宽匹配，覆盖所有满足条件的线段和圆弧。Neck 需要通过原宽选择，同宽的其他段也会改。规则按顺序应用。
2. 过孔按网络列表和原焊盘定义匹配。数字目标为成品孔径，脚本复制定义后修改。字符串目标为板内已有焊盘定义名，需自行确认层跨兼容。
3. 在装有 Allegro 24.1 的 PowerShell 中运行 .\run.ps1。脚本在独立运行目录使用副本，空规则只检查。启用规则后写入 variant.brd，检查 edit.log 中的命中数。修改后应重新做 DRC。
