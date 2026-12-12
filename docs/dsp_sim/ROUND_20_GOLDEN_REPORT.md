# 长期目标 ROUND 20 汇报（COM 写入 8/8：多边形 + 过孔全部落地）

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| 用正确签名写过孔 | **成功** | 8/8 写入 |

## 1. 修复

`create_via` 的真实签名是：

```python
create_via(padstack='PlanarEMVia', x, y, rotation=0, hole_diam=None,
           top_layer=None, bot_layer=None, name=None, net=None)
```

改成 `create_via(padstack="PlanarEMVia", x, y, hole_diam=<直径>, top_layer="TOP", bot_layer="L4_ART", name, net)`。

## 2. 结果

```
layout: 4 polygons, 4 vias, 4 ports
stackup: TU933P_8L
written: 8   failed: 0
```

**TX1 golden 的全部几何（4 个走线多边形 + 4 个过孔）已 1:1 写入 AEDT 3D Layout**，零失败。

## 3. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 多边形写入 | 4/4 | PASS |
| 过孔写入 | 4/4 | PASS |
| 写入失败 | 0 | PASS |

## 4. 偏差与残余

| # | 残余 | 状态 |
|---|---|---|
| R48 | 几何写入（多边形+过孔） | **关闭** |
| R49 | 端口尚未写入（layout 里有 4 个，写入器还没实现） | OPEN |
| R47 | 端口方向假设 | OPEN |
| R30 | 求解与校准 | OPEN |

## 5. 下一轮

1. 实现端口写入（`P1_P/P2_P/P1_N/P2_N`，edge-gap，按端口所在层与宽度）；
2. 8 条 lane 批量写（每条约 8 个图元，预计很快）；
3. 建 setup + 扫频 + 求解 → 提 Zdiff → 与 95 Ω 对照 → 校准参数化模型。

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 工具 | `tools/workflows/write_golden_com.py` |
| 证据 | 本轮输出：`written: 8  failed: 0` |

## 7. 下一步

见 §5。

## 8. 收口清单

- 3D Layout 建模层 1:1 已打通（多边形 + 过孔）
- 端口是最后一小步
- 求解与校准路径无未知障碍