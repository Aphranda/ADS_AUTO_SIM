# 长期目标 ROUND 24 汇报（首次求解：setup 建成，求解报错）

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| 7 条 lane 批量 + setup + 求解 | 先做 TX1 的 setup 与求解 | 求解报错 |

## 1. 本轮结果

TX1（`porttest.aedt`，4 多边形 + 4 过孔 + 4 端口）：

```
ports: 4
setup: (GOLD with 1 Sweeps, GOLD : SwGOLD)
PyAEDT ERROR: Error in Solving Setup GOLD
analyze: False  (11.0 s)
```

- 端口识别正常（4 个）；
- setup + 扫频创建成功；
- **求解在 11 秒内报错**（不是超时，是模型本身问题）。

另外确认 `layout_ops.export` 的签名是 `export(app, sweep, out)`（我先前少传了两个参数）。

## 2. 判读

11 秒即报错，典型原因（按可能性）：
1. **端口不在金属边缘**（我们按中心线端点放 pin port，可能落在多边形内部/外部）；
2. **过孔层范围**（`top_layer=TOP, bot_layer=L4_ART`）与实际叠层/网络冲突；
3. 多边形与过孔重叠导致网格自相交；
4. 缺少 GND 网络连接（我们把地平面抑制了，但过孔 net=GND 可能悬空）。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 端口识别 | 4 个 | PASS |
| setup | 建成 | PASS |
| 求解 | analyze=True | **FAIL** |

## 5. 偏差与残余

| # | 残余 | 状态 |
|---|---|---|
| **R50** | golden 模型求解报错（11 s） | OPEN（首要） |
| R47 | 端口位置假设 | 高度可疑，与 R50 相关 |
| R30 | Zdiff 与校准 | OPEN |

## 6. 提交与凭证

| 类型 | 路径 |
|---|---|
| 工程 | `golden/run/porttest.aedt`（含 setup GOLD / sweep SwGOLD） |
| 证据 | 本轮输出（setup 成功、analyze False、11 s） |

## 7. 下一步

1. 打开 `porttest.aedt` 检查端口与走线的连接（端口数量、每条走线两端是否有 port、是否有 floating net 警告）；
2. 优先修端口位置（R47）：把 pin port 放到**多边形端面中点**，而不是中心线端点；
3. 修好后重解；能解则批量 8 条 → Zdiff → 校准。

## 8. 收口清单

- setup 与扫频已验证可建
- 求解失败被如实记录（11 s 报错，非超时）
- 首要怀疑对象（端口位置）与 R47 关联，下一步直接可查