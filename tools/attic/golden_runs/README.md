# attic / golden_runs — 2026-12-12 golden 模型探针脚本（已退役）

这些脚本原先散落在**仓库根目录**（`D:\Work\ADS_AUTO_SIM\runs_*.py`），
是 2026-12-12 做 TX1 golden 模型时的一次性探针/求解脚本。2026-12-13 统一移入这里：

- 根目录不再放 `*.py`（W14 脚本登记门会 FAIL）；
- 全部标 `maintenance` + `production_allowed=false`，只读留档；
- 功能上的替代：`tools/hfss/` 与 `tools/workflows/` 的正式入口（见 `tools/README.md`）。

## 原路径 → 现路径

| 原 | 现 | 当时用途 |
|---|---|---|
| `runs_ablate_2l.py` | `tools/attic/golden_runs/runs_ablate_2l.py` | 2 层模型消融（去孔/去参考） |
| `runs_build_master_4p.py` | `tools/attic/golden_runs/runs_build_master_4p.py` | 建 4 端口 master 工程 |
| `runs_conv_3g.py` | `tools/attic/golden_runs/runs_conv_3g.py` | 3 GHz 收敛性检查 |
| `runs_export_only.py` | `tools/attic/golden_runs/runs_export_only.py` | 只导出不重解 |
| `runs_inspect_2l.py` | `tools/attic/golden_runs/runs_inspect_2l.py` | 2 层工程只读检查 |
| `runs_make_4ports.py` | `tools/attic/golden_runs/runs_make_4ports.py` | 建 4 个端面端口 |
| `runs_make_diff_wave_ports.py` | `tools/attic/golden_runs/runs_make_diff_wave_ports.py` | 差分波端口 |
| `runs_make_wave_ports.py` | `tools/attic/golden_runs/runs_make_wave_ports.py` | 波端口 |
| `runs_param_grid.py` | `tools/attic/golden_runs/runs_param_grid.py` | 参数网格扫描 |
| `runs_probe_open.py` | `tools/attic/golden_runs/runs_probe_open.py` | 开路探针 |
| `runs_probe_step.py` | `tools/attic/golden_runs/runs_probe_step.py` | 阶段性探针 |
| `runs_solve_cutout.py` | `tools/attic/golden_runs/runs_solve_cutout.py` | cutout 求解 |
| `runs_solve_with_var.py` | `tools/attic/golden_runs/runs_solve_with_var.py` | 带变量求解 |
| `runs_sweep_dense.py` | `tools/attic/golden_runs/runs_sweep_dense.py` | 密集扫频 |

> 历史报告（`docs/dsp_sim/ROUND_*.md`、`HANDOVER.md`）里出现的 `runs_*.py` 命令，
> 按上表换算路径；报告本身不重写（历史记录）。
