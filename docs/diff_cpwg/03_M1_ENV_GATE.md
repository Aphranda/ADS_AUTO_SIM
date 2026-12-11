# M1 环境门：流程固化与现场演示脚本

Status: Active v1.0
Domain: SIM
Canonical: `docs/03_M1_ENV_GATE.md`
Related: `docs/TOOL_REGISTRY.md`、`tools/hfss/smoke_hfss3dlayout.py`、`docs/00_DESIGN_PROPOSAL.md` §8、`tools/env/preflight.py`、`tools/env/m1_measure.py`
Last updated: 2026-12-11

> M1 不是建模门，是**环境门**：在花几小时建 HFSS 模型之前，先用 3–5 分钟证明
> 「AEDT 能非图形起来、pyaedt 能驱动它、连接器模型能导入且尺寸和图纸对得上」。
> 这一门不过，后面所有几何讨论都可能是把环境问题误判成设计问题。
---
## 1. 固化成什么

三条硬约束，任何一条破了就不算 M1：

| 约束 | 判据 |
|---|---|
| **一条命令** | `tools/env/run_m1.ps1` 一次跑完，不需要手工点 AEDT |
| **一份收据** | 每次运行都产出 `evidence/M1/preflight.json` + `receipt_m1.json`，带输入哈希与时间戳 |
| **可复跑** | 同一台机器、同一份 STEP，重跑结论一致；不一致要能解释（版本/许可/路径） |

流程只有四步，顺序固定：

```
preflight.py  ──►  m1_measure.py  ──►  receipt_m1.json  ──►  判定 PASS / FAIL
（13 项检查，不占许可）   （起 AEDT、导 STEP、量尺、截图）      （门禁判据）        （写入证据目录）
```
---
## 2. 判据

| 项 | 判据 | 来源 |
|---|---|---|
| 包与工具链 | numpy / PyYAML / psutil / `ansys.aedt.core 1.3.0` 均可导入 | preflight |
| AEDT | `ansysedt.exe` 存在，版本 2026.1，当前无残留实例 | preflight |
| 输入 | STEP / Outline PDF / Spec PDF 三个文件存在且记录 SHA256 | preflight |
| 导入 | STEP 里的实体全部导入，无 unit mismatch | m1_measure |
| 本体外径 | 9.91 mm ± 0.06 | Outline `.390 in` |
| 总长 | 12.64 mm ± 0.12 | Outline `.498 in` |

> 接地环 Ø4.34 目前在 STEP 里不是独立实体（是 Housing 上的一段面），所以 M1 只量 bbox；
> 环尺寸靠 Outline 的标注，进 M2 再按焊盘落地几何复现。
---
## 3. 现场演示脚本（4 分钟）

| 时间 | 动作 | 屏幕上出现什么 | 要讲的一句话 |
|---|---|---|---|
| 0:00 | 打开 `docs/03_M1_ENV_GATE.md` 第 1 节 | 四步流程 | “这是门，不是建模；门不过就不许往下走” |
| 0:30 | 跑 `run_m1.ps1 -PreflightOnly` | 13 行检查表，最后 `verdict: PASS` | “13 项里任何一项红，就停在这里” |
| 1:10 | 跑 `run_m1.ps1` | AEDT 非图形启动（无窗口），随后打印导入实体与量尺结果 | “注意没有窗口——它是批处理的，这也是以后跑候选的方式” |
| 2:40 | 打开 `evidence/M1/receipt_m1.json` | 检查项、量测值、判定、耗时 | “结论不是我说了算，是这份收据说了算” |
| 3:20 | 故意跑一次 `--rehearse` 或把 STEP 改名 | 报 `missing STEP` / `rehearse only` | “失败也是证据：它告诉我们卡在哪一步，而不是猜” |
| 4:00 | 回到方案 M2 | 下一门 | “M2 才开始建 L1/L2 模型” |

演示前 10 分钟自检：`run_m1.ps1 -PreflightOnly` 必须 PASS；AEDT 许可空闲（无残留 `ansysedt.exe`）。
---
## 4. 失败模式与处置

| 现象 | 原因 | 处置 |
|---|---|---|
| `pkg:ansys.aedt.core FAIL` | PYTHONPATH 没带 `.deps` 或没带 pyaedt 的 site-packages | 用 `run_m1.ps1`（它已设好两条路径），别直接 `python m1_measure.py` |
| `pkg:yaml / psutil FAIL` | `.deps` 缺依赖 | `pip install pyyaml psutil --target .deps` |
| `aedt_exe FAIL` | 注册表与候选路径都没有 | 改 `tools/env/preflight.py` 的 `AEDT_CANDIDATES` |
| `aedt_running ~`（warn） | 有别的 AEDT 占着许可 | 关掉再跑；批量求解时同时只允许 1 个实例 |
| 导入后尺寸是 0.390 而不是 9.91 | STEP 头单位被当成 inch | 导入时显式指定单位，并在 receipt 里记 `unit=mm` |
| 量出来是 2 倍 / 0.5 倍 | 导入缩放 | 检查 `import_3d_cad` 的 scale 参数 |
| `verdict: FAIL` 但数值只差一点 | 期望值取错版本图纸 | 先更新 `config/connectors/TLF50-001.json`，再重跑 |
---
## 5. 证据落在哪

```
projects/diff_cpwg_tlf50/evidence/M1/
├─ preflight.json      # 13 项检查、输入 SHA256、时间戳
├─ receipt_m1.json     # 导入实体、量测值、判定、耗时
└─ m1_model.png        # HFSS 里导出的模型截图（答辩用）
```

`receipt_m1.json` 是 M2 的**进入条件**：没有 PASS 的 M1 收据，M2 的几何审计不接受。
---
## 6. 与培训“五道门”的对应

| 培训里的门 | 本项目的门 | 判据 |
|---|---|---|
| 环境与基线 | **M1** | 本文 §2 |
| 几何/材料 | G1 | 审计脚本 0 error |
| 数值质量 | G2 | ΔS ≤ 0.02、端口阻抗稳定 |
| 指标 | G3–G5 | TDR / 回损 / 模式转换 |
| 证据 | G6 | 五工件齐全 + 独立复核 |

M1 单独成门，是因为它最容易把“工具没起来”伪装成“设计不行”——这正是培训里那句“结果依赖输入与设置”。---
## 7. 2026-12-11 现场失败记录（pyaedt 1.10 + AEDT 2026.1）

| # | 现象 | 根因 | 处置 |
|---|---|---|---|
| F1 | `.brd` 导入报 `Extracta version could not be identified` | Cadence `extracta.exe` 不在 PATH | 把 `...\SPB_24.1\tools\bin` 加入用户 PATH（对照实验：只加 PATH 即恢复） |
| F2 | `Hfss3dLayout(...)` 报 `AEDT is not installed` | pyaedt 1.3.0 的版本表没有 2026.1 | 升到 1.10.0（1.6.0 同样缺 `stackup`） |
| F3 | `app.stackup` 不存在 | 1.10 改用 `app.modeler.layers` | 走 `simads.hfss.stackup.reset_stackup_from_config` |
| F4 | `create_edge_port` 返回 None，误判为失败 | 成功时就是返回 None | 用 `app.port_list` 前后差分判断 |
| F5 | `create_linear_count_sweep(units=...)` 报错 | 参数名是 `unit` | 改 `unit="GHz"` |
| F6 | `CreatePolyline` / `CreateBox` 随机失败 | 僵尸 ansysedt 进程持有工程锁 | 统一走 `simads.hfss.session`（锁 + reaper），脚本禁止裸启动 |
| F7 | `export_touchstone` 报 `oanalysis is None`、`export_results` 返回空 | sweep 未真正求解或导出接口未对齐 1.10 | 未解决；由 `tools/hfss/smoke_hfss3dlayout.py` 持续标红 |

**结论**：F1–F6 属于“工具/工作流边界没守住”，F7 属于版本接口差异。两者都由 `docs/TOOL_REGISTRY.md` + 冒烟测试前置暴露。
