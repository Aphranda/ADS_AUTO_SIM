# 直接在 Allegro 上做参数化

让 Allegro 管理走线、圆弧、过孔定义、网络名、动态地铜和 DRC。脚本只负责定位对象、传递尺寸、运行命令和比较结果。这样可以保留原板走线拓扑，避开从图片或坐标重新拟合圆弧、重建过孔和猜测颈缩长度的误差。

## 复用入口

在仓库根目录使用 PowerShell，需 Allegro 24.1、Extracta、Python 和 Shapely 2。当前规则指向 W21 已审核的 20261218_223702_584313 版。全部操作在 allegro_core/param_runs 的时间戳目录中完成，W26 不覆盖基线。

~~~powershell
$env:PYTHONUTF8 = '1'
# 预览示例中的一对 Neck 和一对孔，导出当前板全部可定位的 Neck 违规
python tools/workflows/run_workflow.py w25_allegro_preview

# 只将 Neck 提升到各自的 DRC 下限，保留所有原孔径。两种边界各生成一个副本
python tools/workflows/run_workflow.py w26_allegro_variant --set rules=config/allegro_neck_rect.json
python tools/workflows/run_workflow.py w26_allegro_variant --set rules=config/allegro_neck_conformal.json
~~~

需要同时试改孔径时，使用 [尺寸示例](../config/allegro_params_example.json)。复制为自己的 JSON，将 W25 和 W26 的参数都设置为 --set rules=自己的文件路径。示例中 D1_TX1_IN 正负线从 9.00 改为 9.72 mil，CL1_D_IN、CL1_D_IP 各一颗指定过孔从 6.00 改为 6.10 mil。示例仅演示选取与副本编辑，不能直接判定为最佳阻抗或推荐钻孔尺寸。未指定规则文件时，W26 使用该示例。

## 如何更换尺寸与选取范围

| 对象 | 选择依据 | 原生操作与防错 |
|---|---|---|
| 直线、Neck | net、kind=line、layer、xy 两端点、from_mil | axlChangeWidth 仅修改命中线段。对调首尾仍能命中。不能用线宽单独判断 Neck。 |
| 圆弧 | kind=arc，其余同直线 | 改宽后从 Extracta 比对圆心、半径、端点和方向。相同选择对应多个圆弧会停止。 |
| 过孔 | kind=via、net、padstack、xy 孔心、start、end、from_mil | 复制 padstack，修改 drillDiameter，再替换该孔。原始共享孔型保留，检查邻孔孔径及层跨。 |
| 地平面和层叠 | W19–W21 的 mode、margin_mm 及层表 | [裁板流程](WORKFLOWS.md)负责边界、五层叠层和整组地孔。改板后使用新的 run_id。 |

1. 新基线可先将 edits 设为 []，运行 W25。查返回的 JSON 中 directory，打开该目录 objects.csv。尺寸和 XY 均为 mil，层名包括 ETCH/ 前缀。readback.csv 的过孔坐标和孔径为 mm，勿混用。输出的 neck_candidates.json 根据原生 Minimum Neck Width 的对象端点、实际值与限值生成，仅覆盖已违规且唯一匹配的对象。未违规的设计 Neck 也可以从 objects.csv 手工指定。无法定位的记录见 unresolved_neck。
2. 对目标对象设 to_mil，按 0.01 mil 精度填写。保持成对调整或明确记录单边实验目的。W25 查 hits，重复选择、零命中和多命中均会失败。检查短段、过渡段、同宽段和同坐标叠孔。W26 会再次核对源板。旧版 settings.il 按整个网络及宽度批改的入口仍保留，详见 [原脚本说明](../projects/dsp_cpwg_baseline/allegro_core/README.md)。
3. W26 调用 axlShapeDynamicUpdate 后保存 variant.brd，重开副本并重新运行 axlDRCUpdate，比较网络、端点、线宽、孔位、层跨、未选孔型和叠层。再用 Extracta 提取各层信号和 GND，确认原生网名、中心线、地铜边界和对地间隙。孔盘按本板已知圆形外径计算，改孔径不能省略加工能力与残环审核。
4. 在 result.json 核对 readback_match、drc.new、drc.total 和 copper.layers。PASS 表示修改符合计划且无新增 DRC。只有 total 为 0 才能称 DRC 清零。失败时保留现场，查看 allegro.jrl、cadence.log、reopen/details.txt。若改宽后地间隙不足，先检查固定开窗、同网端帽和动态铜更新。不要放宽规则掩盖违规。
5. 修改后的 BRD 与当前 HFSS 基线分开保存。需要比较电气性能时，在新目录按[全板工作流](HFSS_BOARD_WORKFLOW.md)重新导入，使用同样的端口参考面、材料和扫频。比较 Sdd11、Sdd21、NEXT 和 FEXT 后再决定是否采纳。W22 的固定矩形基线匹配不适用于改版，请按新板更新证据与基准。

## 本板复核要点

- 矩形基线有 553 条直线、270 段圆弧、3317 个过孔。17 条 Neck 违规散布在不同网络，9.00 mil 对应的下限有 9.30 和 9.72 mil。D1_TX5_IN- 存在约 0.022 mil 的短线，按长度过滤会漏掉。
- 矩形副本仅修改这 17 处，原生 DRC 从 17 降到 0。独立提取的最小信号对地距离在 TOP 为 0.1311 mm、L2 与 L3 各为 0.1951 mm、L4 为 0.1172 mm。BOTTOM 没有信号铜。几何复核无法替代阻抗和串扰仿真。
