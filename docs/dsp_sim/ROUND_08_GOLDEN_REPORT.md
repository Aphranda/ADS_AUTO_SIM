# 长期目标 ROUND 08 汇报（8 条 DSP 出线 golden 全部生成并通过约束门）

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| 批量生成 8 条 lane golden | 已完成 | W10 落地，8/8 PASS |

## 1. 本轮动作

新增 `tools/workflows/run_lane_goldens.py`（注册为 **W10**）：

1. 从 `diff_pairs_params.json` 按 `D1_TX([0-9]+)_IN` 选出 8 条 lane；
2. 对每条调用 `copy_board_geometry.py`（EDB 1:1 轮廓 + 弧段细分）生成 golden layout；
3. 每条必须过 `check_layout_constraints.py`（R1–R7，面积 ≤0.5%）；
4. 输出 `runs/lane_goldens.json`。

## 2. 结果（8/8 PASS）

| lane | pair | 多边形 | 过孔 | 最大面积误差 |
|---|---|---|---|---|
| TX1 | HTX1 | 4 | 0 | 0.019% |
| TX2 | HTX2 | 4 | 0 | 0.006% |
| TX3 | D1_TX3_IN | 4 | 0 | 0.015% |
| TX4 | DIFFPAIR60 | 2 | 0 | 0.003% |
| TX5 | DIFFPAIR19 | 4 | 0 | 0.009% |
| TX6 | DIFFPAIR59 | 2 | 0 | 0.003% |
| TX7 | DIFFPAIR17 | 4 | 0 | 0.016% |
| TX8 | HTX8 | 2 | 0 | 0.004% |

**全部远优于 0.5% 的判据**（最差 0.019%），约束门 0 违规。

## 3. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| golden 生成 | 8/8 | PASS |
| 约束门 R1–R7 | 0 违规 | PASS |
| 调度器门禁 | wf_w10_lane_goldens verdict=PASS，lanes_ok≥8 | PASS |
| 体系自检 | W7 128 项 | PASS |

## 4. 偏差与残余

| # | 残余 | 状态 |
|---|---|---|
| R38 | **过孔数全为 0**：换层 lane 也没抓到 via 图元 | OPEN（下一步首要） |
| R30 | golden 已生成，但尚未求解/校准 | OPEN |

## 5. 提交与凭证

| 类型 | 路径 |
|---|---|
| 工作流 | `tools/workflows/run_lane_goldens.py`（W10） |
| 配置 | `config/workflows.json`（w10_lane_goldens） |
| 产物 | `layout/lane_goldens/TX*_golden_layout.json` + `.svg` |
| 证据 | `runs/lane_goldens.json`、`runs/wf_w10_lane_goldens_*.json` |

## 6. 下一步

1. **R38**：查清换层 lane 的 via 图元为何没被计入（可能 via 的 `net_name` 为空或是 `Via` 之外的类型）；
2. 用 golden 求解（W2/W3 路径）得到真实 Zdiff；
3. 用 golden 结果校准参数化模型（等效 Dk / 线宽偏差），之后才做绝对判定。

## 7. 收口清单

- 8 条 lane golden 全部产出，面积误差 ≤0.019%
- 已工作流化（W10）并有调度器门禁
- 过孔缺失如实登记为下一步首要项