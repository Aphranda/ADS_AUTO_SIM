# tools/hfss/attic —— 一次性探针归档

这些脚本是**当时的临时验证**（`probe_*` / `try_*` / `inspect_*` 以及一次性的
`diagnose_diff_ports.py`），已经完成使命，**不在任何工作流路径上**：

- 不被 `config/workflows.json` 引用；
- 不被 `tools/workflows/*`、`src/simads/**` 引用；
- 不参与冒烟门与契约门。

保留原因：它们记录了“某个 API 当时怎么试出来的”，排查同类问题时可查；
**不要再基于它们开发**，需要复用的操作请加到 `src/simads/hfss/layout_ops.py`。

归档时间：2026-12-12（`docs/REFACTOR_PLAN.md` 的 B2 批次）。

> 注：`docs/archive/` 里的旧计划文档（`ARCH_REFACTOR_TASK_PROGRESS.md`、
> `PYTHON_SCRIPT_MANAGEMENT.md` 等）仍按原路径提到其中几个脚本，属于历史记录，
> 不是可执行契约。
