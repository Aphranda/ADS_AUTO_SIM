# 重构计划：收敛重复代码

Status: Active v1.0
Domain: REFACTOR
Canonical: `docs/REFACTOR_PLAN.md`
Related: `docs/WORKFLOWS.md`、`src/simads/hfss/layout_ops.py`、`docs/TOOL_REGISTRY.md`
Last updated: 2026-12-11

## 1. 现状（2026-12-11 盘点）

`tools/hfss/` 下 **80 个脚本**，其中大量是 `probe_*` / `try_*` / `inspect_*` 的一次性探针。
同一条调用在多个脚本里重复出现：

| 重复调用 | 出现次数 |
|---|---|
| `app.create_edge_port(...)` | 8 |
| `app.export_touchstone(...)` | 9 |
| `app.create_setup(...)` | 6 |
| `app.create_linear_count_sweep(...)` | 6 |
| `reset_stackup_from_config(...)` | 6 |
| 直接 `Hfss3dLayout(...)`（绕过会话封装） | 30+ |

后果：一处 API 变更要改 N 个文件；探针脚本混在正式路径里，评审时无法区分“契约代码”和“当时的临时验证”。

## 2. 目标结构

```
src/simads/hfss/
  layout_ops.py      # 唯一实现：会话/叠层/走线/端口/setup/solve/export
  stackup.py         # 已有：叠层装载与重置
  session.py         # 已有：会话封装（锁 + reaper）
tools/
  contracts/check_contracts.py   # W0
  workflows/run_workflow.py      # 统一入口（读 config/workflows.json）
  hfss/
    run_baseline_auto.py         # 薄 CLI：参数 -> layout_ops -> 证据 JSON
    smoke_hfss3dlayout.py        # 薄 CLI：门禁
    attic/                       # 一次性探针归档（不进工作流路径）
```

## 3. 规则

1. **一个操作只有一个实现**：新脚本不得再直接调 `create_edge_port` / `export_touchstone` / `create_setup`，
   一律经 `layout_ops`。评审时用 `Select-String` 就能查。
2. **探针归 attic**：`probe_*`、`try_*`、`inspect_*` 移到 `tools/hfss/attic/`，不参与门禁，不写进 `config/workflows.json`。
3. **薄 CLI**：正式脚本 ≤ 150 行，只做参数解析 + 调 layout_ops + 写 `runs/*.json`。
4. **删除优于注释**：被 attic 化的脚本半年内无人引用即删除（git 历史可查）。

## 4. 收敛批次

| 批次 | 范围 | 状态 |
|---|---|---|
| B1 | 新增 `layout_ops`，`run_baseline_auto` / `smoke` 改为调用它 | ✅ 完成（提交 `8a7cf38` 之后；两脚本分别 133/136 行，`layout_ops` 调用点 14/11） |

| B3 | `probe_*` / `try_*` / `inspect_*` 共 30+ 个移到 attic | 下一轮 |
| B4 | `run_existing_hfss3dlayout_verdict.py` 与 `run_baseline_auto` 合并（同职责） | 待评估 |

## 5. 验收

- `python tools/workflows/run_workflow.py w0_contracts` PASS
- `python tools/workflows/run_workflow.py w1_smoke` PASS（重构后回归）
- `tools/hfss/` 顶层只剩薄 CLI + attic/；两个正式脚本内的重复调用已为 0（其余计数来自尚未 attic 化的历史脚本，属 B2/B3）
## 6. B1 完成后的实测（2026-12-12）

| 指标 | B1 前 | B1 后 |
|---|---|---|
| `run_baseline_auto.py` 行数 | 176 | **133** |
| `smoke_hfss3dlayout.py` 行数 | 183 | **136** |
| 两脚本内 `create_setup`/`export_touchstone`/`reset_stackup_from_config` 调用 | 各 ≥1，且互相重复 | **0**（全部经 `layout_ops`） |
| 冒烟回归 | PASS | **PASS**（solve 58.8 s，export 2310 B） |
| 其余历史脚本的裸 `Hfss3dLayout(` | 33 | 32（B2/B3 处理） |
## 7. B3 完成后的实测（2026-12-12）

| 指标 | B3 前 | B3 后 |
|---|---|---|
| `tools/hfss/` 顶层脚本数 | 73 | **53** |
| `tools/hfss/attic/` | 不存在 | **20 个脚本 + README** |
| 工作流引用 attic 脚本 | 0 | 0（`run_workflow --list` 与 `config/workflows.json` 均不含） |
| 冒烟/契约门 | PASS | PASS（未受影响） |
