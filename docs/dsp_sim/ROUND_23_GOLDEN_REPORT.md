# 长期目标 ROUND 23 汇报（端口写入成功：TX1 完整模型 = 几何 + 过孔 + 端口）

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| 端口写入复用既有 helper | 已完成 | R49 关闭 |

## 1. 实现

`write_golden_com.py` 增加端口写入，复用仓库既有 `layout_ops.add_pin_ports`：

```python
add_pin_ports(app, sites: Iterable[tuple[str, float, float]], top: str, bottom: str)
```

端口按所在层分组，参考层取 `L4_ART → L3_GND`、`TOP → L2_GND`。

## 2. 结果（TX1）

```
stackup: TU933P_8L
ports written: 4
written: 8  failed: 0
```

即：**4 个多边形 + 4 个过孔 + 4 个端口 = 完整模型**，零失败。
这是一个 lane 第一次具备"可求解"的全部要素。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 几何 | 8/8 | PASS |
| 端口 | 4/4 | PASS |
| 失败 | 0 | PASS |

## 5. 偏差与残余

| # | 残余 | 状态 |
|---|---|---|
| R49 | 端口写入 | **关闭** |
| R47 | 端口位置假设（端点连线方向） | 待求解后由 S11 检验 |
| R30 | 求解 + Zdiff + 校准 | OPEN（最后一步） |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 工具 | `tools/workflows/write_golden_com.py`（含端口） |
| 工程 | `golden/run/porttest.aedt` |

## 7. 下一步

1. 对 8 条 lane 批量执行"几何+过孔+端口"写入；
2. 加 setup（10 GHz / 5 点 / δs 0.005）+ 扫频 + 求解；
3. 提 Zdiff，与 95 Ω 对照；再用 golden 校准参数化模型。

## 8. 收口清单

- TX1 完整模型建成（几何 + 过孔 + 端口，零失败）
- 端口复用既有 helper，未新造逻辑
- 求解与校准是最后一步