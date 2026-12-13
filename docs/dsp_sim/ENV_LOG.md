# 环境日志（ENV LOG，自动生成）

Status: Active
Domain: DSP_SIM / ENV
Canonical: `docs/dsp_sim/ENV_LOG.md`
Related: `docs/dsp_sim/LOG_CONVENTIONS.md`、`docs/TOOL_REGISTRY.md`、`projects/dsp_cpwg_baseline/runs/env_snapshot.json`
Last updated: 2026-12-13
Owner: DSP_SIM

> 由 `tools/workflows/log_env_snapshot.py` 生成，**勿手改**。机器可读版：`runs/env_snapshot.json`。
> 结论（尤其 S 参数/收敛）只在这个环境里成立；换机器/换版本必须重新快照。

## 1. 本次快照

| 项 | 值 |
|---|---|
| 时间 | `2026-12-13T09:24:06` |
| 说明 | 日志体系收敛：首次环境快照（含 pyaedt 版本回退） |
| OS | Windows-10-10.0.26300-SP0 |
| Python | 3.11.9（`D:\Aphranda\Python\python.exe`） |
| PYTHONPATH | `D:\Work\ADS_AUTO_SIM\.deps;D:\Work\ADS_AUTO_SIM\src` |
| AEDT 根目录 | `D:\Hardware\ANSYS\ANSYS Inc\v261\AnsysEM` |
| AEDT 版本 | `2026.1.0.1` |
| 许可 | `1055@localhost`（ANSYSLMD_LICENSE_FILE=1055@localhost） |
| 核数 | SIMADS_CORES=None |
| 当前 Ansys 进程 | ansyslmd#5664 |
| Git | `0f5d80f` on `main` |

## 2. 关键包版本

| 包 | 版本 |
|---|---|
| ansys-aedt-core | 1.10.0 |
| scikit-rf | 2.3.0 |
| numpy | 1.26.4 |
| scipy | 1.17.1 |
| pandas | 3.0.6 |
| matplotlib | 3.8.2 |

## 3. 使用规则

1. 任何"可引用结论"必须能对上一个 `env_snapshot.json`（本文件是其人读版本）；
2. 换 AEDT/pyaedt 版本后**必须**重跑快照，并在 `PARAM_ATTEMPT_LOG.md` 记一行；
3. 快照超过 90 天，`check_log_conventions.py` 会判 FAIL（见日志规范 §3）。
