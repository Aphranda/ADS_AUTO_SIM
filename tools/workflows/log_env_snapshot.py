#!/usr/bin/env python3
"""环境快照（environment log）：把"结论在什么环境里成立"固化下来。

依据 `docs/dsp_sim/LOG_CONVENTIONS.md`（六类日志之一：环境）与
`arch/ADS版图自动仿真项目框架设计.md` §8.3（版本/环境属于记录的一部分）。

产出两份、同一份数据：
  projects/dsp_cpwg_baseline/runs/env_snapshot.json   机器可读（提交）
  docs/dsp_sim/ENV_LOG.md                             人读（自动生成，勿手改）

用法：
    python tools/workflows/log_env_snapshot.py [--note "为什么现在快照"]
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import platform
import subprocess
import sys
from pathlib import Path

REPO = Path(r"D:\Work\ADS_AUTO_SIM")
OUT_JSON = REPO / "projects/dsp_cpwg_baseline/runs/env_snapshot.json"
OUT_MD = REPO / "docs/dsp_sim/ENV_LOG.md"

PACKAGES = ["ansys-aedt-core", "scikit-rf", "numpy", "scipy", "pandas", "matplotlib"]


def pkg_version(name: str) -> str | None:
    try:
        from importlib.metadata import version
        return version(name)
    except Exception:  # noqa: BLE001
        pass
    # the distribution name does not always match the import name
    fallback = {"ansys-aedt-core": ("ansys.aedt.core", "__version__")}
    if name in fallback:
        mod, attr = fallback[name]
        try:
            import importlib
            return getattr(importlib.import_module(mod), attr, None)
        except Exception:  # noqa: BLE001
            return None
    return None


def aedt_info() -> dict:
    root = os.environ.get("ANSYSEM_ROOT261", "")
    info = {"root": root, "exe": None, "version_string": None}
    exe = Path(root) / "ansysedt.exe" if root else None
    if exe and exe.exists():
        info["exe"] = str(exe)
        try:
            ps = subprocess.run(
                ["powershell", "-NoProfile", "-Command",
                 f"(Get-Item '{exe}').VersionInfo.FileVersion"],
                capture_output=True, text=True, timeout=30)
            info["version_string"] = (ps.stdout or "").strip() or None
        except Exception as exc:  # noqa: BLE001
            info["version_string"] = f"error: {type(exc).__name__}"
    return info


def aedt_processes() -> list[dict]:
    try:
        ps = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "Get-Process ansysedt,hf3d,ansyslmd -ErrorAction SilentlyContinue | "
             "Select-Object Name,Id | ConvertTo-Json -Compress"],
            capture_output=True, text=True, timeout=30)
        raw = (ps.stdout or "").strip()
        if not raw:
            return []
        data = json.loads(raw)
        return data if isinstance(data, list) else [data]
    except Exception:  # noqa: BLE001
        return []


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--note", default="routine snapshot")
    args = ap.parse_args(argv)

    snap = {
        "schema_version": "0.1.0",
        "kind": "env_snapshot",
        "timestamp": datetime.datetime.now().isoformat(timespec="seconds"),
        "note": args.note,
        "os": {"platform": platform.platform(), "machine": platform.machine(),
               "release": platform.release()},
        "python": {"version": sys.version.split()[0], "executable": sys.executable,
                   "path": os.environ.get("PYTHONPATH", "")},
        "packages": {p: pkg_version(p) for p in PACKAGES},
        "aedt": aedt_info(),
        "license": {
            "ANSYSLMD_LICENSE_FILE": os.environ.get("ANSYSLMD_LICENSE_FILE"),
            "ANSYSLIC_DIR": os.environ.get("ANSYSLIC_DIR"),
            "convention": "1055@localhost",
        },
        "cores": {"SIMADS_CORES": os.environ.get("SIMADS_CORES"),
                  "OMP_NUM_THREADS": os.environ.get("OMP_NUM_THREADS")},
        "running_ansys_processes": aedt_processes(),
        "git": {"head": None, "branch": None},
    }
    try:
        snap["git"]["head"] = subprocess.run(["git", "rev-parse", "--short", "HEAD"],
                                             cwd=REPO, capture_output=True, text=True,
                                             timeout=30).stdout.strip()
        snap["git"]["branch"] = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"],
                                               cwd=REPO, capture_output=True, text=True,
                                               timeout=30).stdout.strip()
    except Exception:  # noqa: BLE001
        pass

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(snap, ensure_ascii=False, indent=2), encoding="utf-8")

    rows = "\n".join(f"| {k} | {v} |" for k, v in snap["packages"].items())
    procs = ", ".join(f'{p.get("Name")}#{p.get("Id")}' for p in snap["running_ansys_processes"]) or "无"
    md = f"""# 环境日志（ENV LOG，自动生成）

Status: Active
Domain: DSP_SIM / ENV
Canonical: `docs/dsp_sim/ENV_LOG.md`
Related: `docs/dsp_sim/LOG_CONVENTIONS.md`、`docs/TOOL_REGISTRY.md`、`projects/dsp_cpwg_baseline/runs/env_snapshot.json`
Last updated: {snap['timestamp'][:10]}
Owner: DSP_SIM

> 由 `tools/workflows/log_env_snapshot.py` 生成，**勿手改**。机器可读版：`runs/env_snapshot.json`。
> 结论（尤其 S 参数/收敛）只在这个环境里成立；换机器/换版本必须重新快照。

## 1. 本次快照

| 项 | 值 |
|---|---|
| 时间 | `{snap['timestamp']}` |
| 说明 | {snap['note']} |
| OS | {snap['os']['platform']} |
| Python | {snap['python']['version']}（`{snap['python']['executable']}`） |
| PYTHONPATH | `{snap['python']['path']}` |
| AEDT 根目录 | `{snap['aedt']['root']}` |
| AEDT 版本 | `{snap['aedt']['version_string']}` |
| 许可 | `{snap['license']['convention']}`（ANSYSLMD_LICENSE_FILE={snap['license']['ANSYSLMD_LICENSE_FILE']}） |
| 核数 | SIMADS_CORES={snap['cores']['SIMADS_CORES']} |
| 当前 Ansys 进程 | {procs} |
| Git | `{snap['git']['head']}` on `{snap['git']['branch']}` |

## 2. 关键包版本

| 包 | 版本 |
|---|---|
{rows}

## 3. 使用规则

1. 任何"可引用结论"必须能对上一个 `env_snapshot.json`（本文件是其人读版本）；
2. 换 AEDT/pyaedt 版本后**必须**重跑快照，并在 `PARAM_ATTEMPT_LOG.md` 记一行；
3. 快照超过 90 天，`check_log_conventions.py` 会判 FAIL（见日志规范 §3）。
"""
    OUT_MD.write_text(md, encoding="utf-8")
    print(json.dumps({"wrote": [str(OUT_JSON), str(OUT_MD)],
                      "python": snap["python"]["version"],
                      "pyaedt": snap["packages"].get("ansys-aedt-core"),
                      "aedt": snap["aedt"]["version_string"]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
