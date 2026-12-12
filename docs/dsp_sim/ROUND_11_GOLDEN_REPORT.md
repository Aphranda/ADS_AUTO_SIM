# 长期目标 ROUND 11 汇报（golden 建模第一关：缺端口）

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| golden 求解（建 AEDT 模型） | 已尝试第一步 | 卡在端口缺失 |

## 1. 本轮动作

新增 `tools/workflows/build_golden_model.py`（golden 求解第一步）：

1. 新建 3D Layout 工程；
2. 施加 `TU933P_8L`（8 层，含 L4_ART/L3_GND/L5_GND）；
3. 调 `replace_hfss3dlayout_layout_primitives.py` 把 TX1 golden 的多边形与过孔写入模型。

## 2. 结果：写入失败

```
ValueError: Layout port P1 not found
  simads/hfss/ports.py:48  resolve_gnd_boundary -> find_port(layout, 1)
```

**原因**：`copy_board_geometry.py` 生成的 golden **没有端口**（`ports: []`），
而建模器要求至少 P1/P2 才能解析参考地边界。

这不是几何问题——多边形与过孔都已就位，只是缺"电气入口"。

## 3. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 工程与叠层 | 8 层叠层施加成功 | PASS |
| 几何写入 | 需要端口 | **FAIL**（缺 P1/P2） |
| 失败可见 | 异常信息明确 | PASS |

## 4. 偏差与残余

| # | 残余 | 状态 | 复验判据 |
|---|---|---|---|
| **R46** | golden 缺少端口（每网络两端各一个） | OPEN | 建模器能创建 P1..P4 |
| R45 | 过孔 pad 直径/反焊盘未建模 | OPEN | 需要时补 |
| R30 | 求解与校准 | OPEN | Zdiff 出数 |

## 5. 下一步（明确）

1. 在 `copy_board_geometry.py` 里加端口生成：每网络的**最大多边形**取 x 最小/最大处的边界点，
   按该网络线宽、所在层生成两个 edge-gap 端口（P1_P/P2_P/P1_N/P2_N）；
2. 端口过约束门 R6（端口层必须有多边形）；
3. 重新生成 8 条 golden → 再过建模器；
4. 建好后求解、提 Zdiff、与 95 Ω 对照。

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 工具 | `tools/workflows/build_golden_model.py` |
| 证据 | `golden/run/apply_report.json`（本次未生成，异常在 stderr） |

## 7. 下一步

见 §5。

## 8. 收口清单

- golden 建模第一步跑通到"写几何"，卡点定位为端口缺失
- 异常信息具体（P1 not found），无需猜测
- 端口生成规则已写明