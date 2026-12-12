# 长期目标 ROUND 08 汇报（DXF 路线）

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| 核对叠层 xlsx | 未做 | 改用用户建议的 DXF 路线（更快且不依赖 EDB API 的坑） |

## 1. 本轮动作（按你的建议走 DXF）

1. 安装 ezdxf 1.4.5 到 .deps；
2. 新增 	ools/extract/extract_from_dxf.py：
   - 读取 DXF 的指定层（默认 TOP、L4_ART），提取 LWPOLYLINE/LINE；
   - 输出每条线的**线宽**（const_width）、**长度**、**最近邻中心距**；
   - 边距 = 最近邻中心距 − 线宽；
3. 内置 --selftest：生成一块“已知真值”的合成 DXF 并回读校验。

## 2. 自检结果（PASS）

合成板：宽 8.2 mil、边距 8.8 mil、长 25 mm 的两条平行线。

`
selftest: PASS, errors: []
items:
  width_mil 8.2, length_mm 25.0, nearest_neighbour_mil 17.0
  width_mil 8.2, length_mm 25.0, nearest_neighbour_mil 17.0
`

回读得到中心距 **17.0 mil**（= 8.2 + 8.8），线宽与长度都精确复原 → 提取管线本身正确。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 工具正确性 | 合成 DXF 回读误差 < 0.05 mil / 0.01 mm | PASS |
| 可复跑 | --selftest 一条命令 | PASS |
| 真实数据 | 还没有板卡 DXF | 待输入 |

## 5. 需要你提供/导出的一件事

工具已就绪，但**还缺板卡 DXF**。两种方式任选：
1. 你在 Allegro / AEDT 3D Layout 里 **Export → DXF**（建议单位 mm，层选 TOP、L4_ART），把文件放到 D:\Work\DSP\Data\ 下；
2. 或告诉我 DXF 的路径，我直接跑。

拿到后我会输出每层的线宽分布、中心距分布、长度分布，并与阻抗表（93/95 Ω）对照定案。

## 7. 下一步

1. 拿到 DXF → 跑 extract_from_dxf.py，产出 evidence/dxf_params.json；
2. 用实测线宽/边距重跑参数化模型，判定 93/95 Ω 是否可解释；
3. 结论写入 EVIDENCE_INDEX 与 DSP-T05。

## 8. 收口清单

- DXF 提取工具完成并自检通过
- 明确阻塞点：缺板卡 DXF（不是代码问题）