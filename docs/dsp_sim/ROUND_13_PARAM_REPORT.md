# 长期目标 ROUND 13 汇报

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| 查材料读回 | 用户提示：仓库里已有 PCB 参数化脚本 | 先复用既有脚本 |

## 1. 本轮动作：复用既有 PCB 参数化脚本

找到并对 `D:\Work\DSP\DSP.aedt` 运行了仓库自带工具：

```
tools/hfss/extract_hfss3dlayout_parameterized_layout.py
  --project D:\Work\DSP\DSP.aedt --design DSP
  --layer TOP --signal-net CL0_ON ... --output evidence/board_param_layout.json
```

## 2. 结果：被 gRPC API 限制挡住

输出 `signal_object_count = 0`，并给出明确原因：

> No primitive point/bbox geometry was exposed by the current 3D Layout gRPC API
> for selected objects.

即：**该脚本依赖的 3D Layout gRPC 几何接口在 2026.1 上不返回图元几何**，
所以它在这台机器上取不到 PCB 参数（不是脚本写错，是接口不支持）。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 复用既有工具 | 能运行并输出结构化结果 | PASS（运行成功） |
| 取得几何 | signal_object_count > 0 | FAIL（0，接口限制） |
| 替代路径 | EDB 路径可拿到几何 | PASS（`extract_board_pairs.py` 已成功） |

## 5. 结论

- 仓库里的 PCB 参数化脚本**存在且可用逻辑完整**，但在 AEDT 2026.1 + pyaedt 1.10 上
  受 gRPC 几何接口限制，取不到图元；
- **EDB 路径是当前唯一可用的参数化来源**（`tools/extract/extract_board_pairs.py` 已产出 52 对参数）；
- 下一步应把 EDB 提取结果**对齐到该脚本的 layout JSON schema**，供下游参数化建模使用。

## 7. 下一步

1. 读 `extract_hfss3dlayout_parameterized_layout.py` 的 JSON schema，把我的 `diff_pairs_params.json`
   转成同样结构（字段名/单位/坐标）；
2. 用转换后的 layout JSON 驱动 `run_baseline_auto` / 布局生成器；
3. 若后续换到 AEDT 2026.1.2+（gRPC 几何接口修复），再切回该脚本。

## 8. 收口清单

- 既有脚本的运行状态与失败原因有证据
- 明确了当前唯一可用路径（EDB）
- 下一步是 schema 对齐，不是重写