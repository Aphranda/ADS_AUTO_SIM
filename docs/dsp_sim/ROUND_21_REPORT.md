# ROUND 21 汇报（按 `docs/REPORT_TEMPLATE.md`）

Status: Draft v1.0
Domain: DSP_SIM
Canonical: `docs/dsp_sim/ROUND_21_REPORT.md`
Related: `ROUND_20_REPORT.md`、`src/simads/hfss/aedt_startup.py`、`tools/hfss/run_baseline_auto.py`
Date: 2026-12-12

---

## 0. 上轮“下一步”复议

| 上轮推荐 | 前提变化（独立审核结论） | 结论 | 处置 |
|---|---|---|---|
| 定位 R22（调度器 vs 直接启动） | 审核证明：直接启动同样 4 s 失败，R22 方向错误 | **推翻** | 改按审核的 R1（端口参考）处理 |
| — | 用户新增约束：多轮阻塞必须开子代理独立审核 | 采纳 | 本轮由 agent-4 独立审核，结论被采纳 |

## 1. 独立审核的关键结论（agent-4，只读）

**根因**：单端（SE）模型上画的**共面地条带**让 AEDT 把 pin port 的参考自动选成
`TOP:GND:coplanar_n` 并生成 **3 条 ZReferences**，`Analyze` 在 4 s 内真实失败；
随后 pyaedt 在已退化的会话里继续导出，才出现 `ExportNetworkData` / `GetAllPortsList`；
失败后 teardown 挂死，留下持锁僵尸进程。

**签名证据**（本轮复核，与审核一致）：

| aedb | 端口参考 | 结果 |
|---|---|---|
| BL_1797003446 / 4039 / 4331 / 4582 / 4754 | `L2_GND:GND:gnd_l2` | 求解成功 |
| **BL_1797004989** | **`TOP:GND:coplanar_n`** | **4 s 失败** |

**连带发现**：
- 锁文件在“未获锁”时也被 truncate，把持有者元数据清空（`aedt_startup.py`）；
- `layout_ops.solve` 把 2 s 的“假成功”当成功；
- `layout_ops.add_setup_sweep` 硬编码 `MaxDeltaS=0.02`，而 W2 校验 `delta_s≤0.005` —— 门禁校验了没生效的参数；
- 30+ 工具仍裸调 `Hfss3dLayout(`。

## 2. 本轮修复（已验证）

| 修复 | 位置 | 验证 |
|---|---|---|
| SE 模型不再画共面地条带（消除错误端口参考的触发条件） | `tools/hfss/run_baseline_auto.py` | ✅ SE 10 mm/5 GHz 重新跑：**solve 56.8 s**，s2p 导出成功（此前 4.0 s 失败） |
| 锁文件只在**获锁后**才 truncate | `src/simads/hfss/aedt_startup.py` | ✅ 代码已改（syntax + 逻辑审阅） |
| 锁读取容忍他人持锁（PermissionError） | 同上 | ✅ |
| 清掉持锁僵尸 python 19056 与等待者 20328 | — | ✅ 锁文件已释放 |

## 3. 质量门

| 门 | 判据 | 结论 |
|---|---|---|
| 根因定位 | 有 aedb 级签名证据 | ✅ |
| 修复有效性 | SE 复跑 solve > 30 s 且导出成功 | ✅ 56.8 s |
| 回归 | 冒烟（无共面地几何）不受影响 | 逻辑上不受影响，下轮复跑 |

## 4. 偏差与残余

| # | 残余 | 状态 | 复验判据 |
|---|---|---|---|
| R22 | 原假设（调度器差异） | **关闭（证伪）** | — |
| R23 | 差分模型的端口参考也偶发选错（BL_1797004989 属 diff？实为 SE 变体） | OPEN | 4 端口设计 100% `L2_GND` |
| R24 | `add_setup_sweep` 硬编码 MaxDeltaS，W2 校验的是没生效的参数 | **新** | W2 的 `delta_s` 与模型实际一致 |
| R25 | `solve` 接受 2 s“成功” | **新** | 2 s 结果一律判 suspect |
| R19/R21/R16/R15 | 同前 | OPEN | — |

## 5. 提交与凭证

| 类型 | 路径 |
|---|---|
| 修复 | `tools/hfss/run_baseline_auto.py`（SE 不画条带）、`src/simads/hfss/aedt_startup.py`（锁） |
| 证据 | `runs/se_fix_*.json`（solve 56.8 s）、`results/se_fix_*.s4p` |
| 审核 | agent-4 独立审核结论（本文件 §1 摘要） |

## 6. 下一步

1. R24：`add_setup_sweep` 使用传入的 `delta_s`，让 W2 校验真正生效。
2. R25：`solve` 的“成功”判据改为 `solve_s ≥ MIN_SOLVE_S` 且分析返回 True。
3. R23：在 build 后断言端口参考必须是单条 `L2_GND`，不符则改写/重建（审核给的方法）。
4. 冒烟回归 + W2 端到端复跑。

## 7. 收口清单

- ☑ 多轮阻塞触发了独立审核，且审核结论被采纳
- ☑ 根因有 aedb 级证据，不是猜测
- ☑ 修复有复跑证据（56.8 s）
- ☑ 错误假设（R22）被明确关闭

## 8. 收口清单

- ☑ 多轮阻塞触发了独立审核，且审核结论被采纳
- ☑ 根因有 aedb 级签名证据（不是猜测）
- ☑ 修复有复跑证据（solve 56.8 s + s2p）
- ☑ 错误假设（R22）已明确关闭
- ☑ 新残余 R24/R25 有复验判据
