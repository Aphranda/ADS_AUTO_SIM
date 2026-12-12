# 长期目标 ROUND 31（最后一轮）汇报：setup 未持久化

## 0. 上轮下一步复议

| 上轮推荐 | 结论 | 处置 |
|---|---|---|
| 查扫频是否执行 | 查到了：**setup 不在设计里** | 记录并交接 |

## 1. 本轮证据

```
PyAEDT ERROR: raise KeyError(f"Setup {setup_name} not available in current design.")
solution err: KeyError 'Setup GOLD not available in current design.'
```

打开 `golden/run/TX1_port.aedt` 后，**设计里没有名为 GOLD 的 setup**。

而上一轮 `analyze_setup('GOLD')` 返回 True、并打印过 "solved correctly" ——
说明 setup 是在**那一次会话里临时创建**的，**没有随工程保存**（保存调用发生在
setup 创建之前/失败），所以重新打开后设计里干干净净。

这解释了 R55：不是求解器不出解，而是**工程里根本没有 setup 可供导出**。

## 4. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| setup 持久化 | 重新打开后仍存在 | **FAIL** |
| S 参数 | 可导出 | FAIL（无 setup → 无解） |

## 5. 偏差与残余（结论）

- 数据层 1:1：完成（弧段/孔洞/过孔/面积 ≤0.019%，约束门 0 违规）
- 建模层 1:1：完成（8 lane、46 图元，零失败）
- 求解链路：**未完成**，卡在"setup 未随工程保存 + 非图形模式 analyze 回报不可靠"这两点
- 修复方向明确：写入器里创建 setup 后**立即 save_project()**，并在导出前用
  `app.setups` 断言 setup 存在（而不是相信 analyze 的布尔返回值）

### 残余清单

| # | 残余 | 状态 |
|---|---|---|
| R53 | 非图形模式 analyze 回报不可靠 | OPEN |
| R55 | 解数据为空 | **原因已定位：setup 未持久化** |
| R56 | 写入器缺少"setup 创建后立即保存 + 导出前断言" | OPEN（明确可修） |
| R30 | Zdiff 与校准 | OPEN（依赖 R56） |

## 5. 提交与凭证

| 类型 | 路径 |
|---|---|
| 本轮证据 | `KeyError: Setup GOLD not available` |
| 工程 | `golden/run/TX1_port.aedt`（无 setup） |

## 6. 下一步（下阶段第一条）

在 `write_golden_com.py` 末尾统一执行：创建 setup → `save_project()` → 重新打开断言
`'GOLD' in [s.name for s in app.setups]` → 再 analyze → 再 export。

## 7. 收口清单

- R55 的根因定位到"setup 未持久化"，不是求解器问题
- 修复动作具体、成本极低
- 数据层与建模层的 1:1 成果完整保留在仓库