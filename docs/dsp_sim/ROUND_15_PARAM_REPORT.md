# 长期目标 ROUND 15 汇报

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| 用真实参数跑模型 | 先按用户要求把代码工作流化 | 本轮完成 W5 |

## 1. 本轮动作：把提取链路做成工作流

新增 `tools/workflows/run_board_intake.py`（W5 板卡导入与参数化），链式执行三步：

```
extract  (extract_board_pairs.py)   EDB -> diff_pairs_params.json
stats    (pairs_stats.py)           分层统计 + 异常对剔除
schema   (params_to_layout.py)      转成仓库 layout JSON schema
```

并注册进 `config/workflows.json`（0.6.0），带机读 checks：
`verdict == PASS` 且 `pair_count >= 10`。

## 2. 实跑结果

```
OK    extract
OK    stats
OK    schema
verdict: PASS  pairs=52  -> runs/board_intake.json
```

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 工作流注册 | 入口/产物/checks 齐全 | PASS |
| 可复跑 | 一条命令跑完三步 | PASS（52 对） |
| 产物 | runs/board_intake.json + 3 份 evidence | PASS |

## 5. 说明

- W5 不进 `check_all` 默认链（它依赖板卡数据、耗时约 1–2 分钟），但可用
  `python tools/workflows/run_workflow.py w5_board_intake` 单独触发；
- 至此 W0–W7 八个工作流全部有入口、有机读 checks、有实跑证据。

## 7. 下一步

1. 用 `board_param_layout.json` 的真实参数（TOP 与 L4 各选一对）跑 W2+W3，得到与板卡几何对应的 Zdiff；
2. 与 95 ohm 目标对照，判定 5% 偏差来源；
3. 弯折（R30）继续挂起。

## 8. 收口清单

- 提取链路已工作流化（W5）
- 有实跑证据与机读 checks
- 未把 W5 塞进每轮默认链（避免拖慢收口）