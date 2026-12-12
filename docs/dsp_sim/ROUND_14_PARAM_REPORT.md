# 长期目标 ROUND 14 汇报

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| 把 EDB 参数对齐到既有 layout JSON schema | 已完成 | 新工具 `params_to_layout.py` |

## 1. 本轮动作

新增 `tools/extract/params_to_layout.py`：把 EDB 提取的 `diff_pairs_params.json` 转成
仓库既有参数化布局脚本的顶层结构（`project/design/layers/objects/api_limits/distilled`），
并在 `api_limits` 里写明数据来源与“edge_gap = pitch - width”的假设。

## 2. 结果

`evidence/board_param_layout.json`：**52 个差分对**，样例：

```
D1_RX1_OUT: layer L4_ART, width 7.2 mil, pitch 17.0,
            edge_gap 9.8, length 25.36/25.04 (mismatch 0.31)
```

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| schema 对齐 | 顶层字段与既有脚本一致 | PASS |
| 数据完整 | 52 对全部转换 | PASS |
| 假设可见 | api_limits 写明来源与 gap 推导 | PASS |

## 5. 结论

- 参数化“数据源”问题已解决：EDB → layout JSON，下游无需关心 gRPC 限制；
- 既有脚本仍保留，等 AEDT 2026.1.2+ 修复后可直接切回。

## 7. 下一步

1. 用 `board_param_layout.json` 里的真实参数驱动参数化模型（选 2–3 对代表值：TOP 与 L4 各一）；
2. 与 95 ohm 目标对照，明确“全波比表高约 5%”是否由 Dk 口径造成；
3. 弯折模型（R30）继续挂起，等 EDB 多边形或 DXF。

## 8. 收口清单

- 参数化数据链路打通（EDB → layout JSON）
- 数据来源与假设可追
- 下一步指向“用真实参数跑模型”