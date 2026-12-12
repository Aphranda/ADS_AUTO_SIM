# 长期目标 ROUND 09 汇报

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| 拿到板卡 DXF 后跑提取 | 尝试自己导出 DXF | 脚本导出不可用（见下） |

## 1. 本轮动作

尝试用 pyaedt 从 D:\Work\DSP\DSP.aedt 脚本化导出 DXF：

- 在 oeditor 上探测 ExportDXF / ExportToDXF / ExportDXF2；
- 结果：**gRPC 不暴露任何 DXF 导出方法**，访问即抛 AttributeError / GrpcApiError（Failed to retrieve attribute ExportToDXF from gRPC API）。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 脚本导出 | 存在可调用的 DXF 导出接口 | FAIL（不存在） |
| 提取工具 | extract_from_dxf.py --selftest | PASS（上一轮已验证） |

## 5. 结论

**DXF 需要从 GUI 或 Allegro 导出**，脚本这条路走不通：
- AEDT 3D Layout：File → Export → DXF（单位 mm，层选 TOP / L4_ART）；
- 或 Allegro：Export → DXF。

工具已经就绪并自检通过，拿到 DXF 后一条命令即可出参数表。

## 7. 下一步

1. 你导出 DXF（或告诉我已有 DXF 的路径）；
2. 我跑 extract_from_dxf.py → 线宽/中心距/长度分布；
3. 用实测值重跑参数化模型，判定 93/95 ohm 是否可解释，并写入 EVIDENCE_INDEX 与 DSP-T05。

## 8. 收口清单

- 脚本导出路线被证伪（有明确报错证据）
- 提取工具就绪、自检通过
- 阻塞点明确且只需一次 GUI 操作