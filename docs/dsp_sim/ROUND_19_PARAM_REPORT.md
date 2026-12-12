# 长期目标 ROUND 19 汇报（参数化建模工作流化）

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| 梳理参数化能力并形成工作流 | 已完成 | 新增 W8 |

## 1. 目标

把"参数化布局建模"从散落脚本变成可判定工作流，并复用既有代码，而不是新造。

## 2. 做了什么

| 项 | 结果 |
|---|---|
| 能力盘点 | 7 个既有脚本（生成/校验/DXF/AEDT 建模/SVG）全部定位 |
| 新增 W8 入口 | `tools/workflows/run_layout_build.py`：generate → validation → dxf →（可选）AEDT |
| 校验复用 | 改用生成器自带 `metadata.geometry_validation`（status/simple_polygon_count/最小间距/过孔数） |
| 撤销错误配置 | 删除临时造的 `config/pipelines/diff_cpwg_tlf50_w8.json`（项目本无此配置） |
| 注册 | `config/workflows.json` 0.7.0 增加 `w8_layout_build`（checks: verdict==PASS） |
| 调度器实跑 | `run_workflow.py w8_layout_build` → **PASS** |

## 3. 结论

参数化建模现在有明确链路与门禁：

```
参数 -> layout JSON（多边形/扇出/过孔/端口）-> 生成器自校验 -> DXF ->（可选）AEDT -> 求解 -> 评分
```

- 多边形/扇出/渐变（taper）**本来就支持**（`trace_polygon` + `Polygon`），不必等 DXF 或新 API；
- 之前"只能画矩形"的判断作废，原因是只看了 `Hfss3dLayout.create_polygon`。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 链路可跑 | generate/validation/dxf 三步 OK | PASS |
| 调度器门禁 | wf_w8_layout_build verdict=PASS | PASS |
| 体系自检 | W7 109 项 | PASS |

## 5. 偏差与残余

| # | 残余 | 状态 | 复验判据 |
|---|---|---|---|
| R30 | 板卡真实折线（含过渡/曲率）入模 | **路径已明确** | 用 Polygon + 生成器把 board.dxf 中心线转 layout JSON 并求解 |
| R35 | `check_layout_contract` 需要 pipeline 配置 | 已绕开（用生成器自校验） | 若要用该工具，需为 diff_cpwg 正式编写 pipeline 配置 |
| — | W8 的 AEDT 阶段 | 未实跑 | `--with-aedt` 跑通并出 s4p |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 工作流入口 | `tools/workflows/run_layout_build.py` |
| 配置 | `config/workflows.json`（w8_layout_build） |
| 证据 | `runs/layout_build.json`、`runs/wf_w8_layout_build_*.json` |
| 文档 | `docs/WORKFLOWS.md`（W8 章节） |

## 7. 下一步

1. 跑 W8 的 `--with-aedt`，把 layout JSON 真正建成 3D Layout 并求解，接 W3 评分；
2. 用 `board.dxf` 的真实中心线生成 layout JSON（Polygon 变宽带），完成 R30（弯折/过渡）；
3. 把 W8 纳入 `check_all --with-layout`（可选链），避免拖慢常规收口。

## 8. 收口清单

- 参数化链路已工作流化且有门禁
- 复用既有校验，撤销了自造配置
- 下一步（AEDT 阶段 + 板卡折线）明确