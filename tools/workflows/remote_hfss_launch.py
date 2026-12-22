#!/usr/bin/env python3
"""W20 preflight + launch a remote HFSS long run.

The launch is deliberately boring: prove the previous run is really gone,
prove the license is the 2026 PLE one, then create the already-tested solve
script through WMI with ``Win32_Process.Create``.  We never open AEDT from
this script.

Spec (JSON):
    {
      "host": "169.254.22.84",
      "user": "administrator",
      "identity_file": "C:\\\\Users\\\\Administrator\\\\.ssh\\\\p000094_sim",
      "remote_script": "D:\\\\...\\\\out\\\\...\\\\solve_xxx.py",
      "remote_python": "D:\\\\...\\\\.venv\\\\Scripts\\\\python.exe",
      "remote_out": "D:\\\\...\\\\out\\\\...",
      "remote_results": "D:\\\\...\\\\work\\\\...aedtresults\\\\<design>.results",
      "remote_lock": "D:\\\\...\\\\work\\\\...\\\\<design>.aedt.lock",
      "expected_design": "J15_RX8_5L_M2"
    }

Exit codes: 0 PASS/launched, 4 gate FAIL (preflight or launch), 2 bad input.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _ps_quote(s: str) -> str:
    return "'" + s.replace("'", "''") + "'"


def _run_ps(spec: dict, ps: str, timeout: int = 90):
    """Run PowerShell locally or on the remote host through ssh."""
    enc = base64.b64encode(ps.encode("utf-16-le")).decode("ascii")
    host = spec.get("host")
    if host:
        ssh_exe = shutil.which("ssh.exe") or shutil.which("ssh") or r"C:\Program Files\OpenSSH\ssh.exe"
        cmd = [
            ssh_exe,
            "-i", str(spec.get("identity_file", "")),
            "-T", "-o", "BatchMode=yes",
            f"{spec.get('user', 'administrator')}@{host}",
            "powershell -NoProfile -EncodedCommand " + enc,
        ]
    else:
        cmd = ["powershell.exe", "-NoProfile", "-EncodedCommand", enc]
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                          encoding="utf-8", errors="replace")


def _last_json(text: str):
    """Return the last JSON object line printed by the PowerShell probe."""
    for line in reversed((text or "").splitlines()):
        s = line.strip()
        if s.startswith("{") and s.endswith("}"):
            try:
                return json.loads(s)
            except Exception:  # noqa: BLE001
                continue
    return None


def preflight(spec: dict):
    """Return (state_dict, problems).  Only read-only checks happen here."""
    ps = "\n".join([
        "$ErrorActionPreference='SilentlyContinue'",
        "$r=@{}",
        "$r.script_exists = Test-Path " + _ps_quote(spec["remote_script"]),
        "$r.solve_json = Test-Path (Join-Path " + _ps_quote(spec["remote_out"]) + " 'solve.json')",
        "$r.lock = Test-Path " + _ps_quote(spec.get("remote_lock", "")),
        "$r.out_dir = Test-Path " + _ps_quote(spec["remote_out"]),
        "$r.design_pids = @(Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { $_.CommandLine -like ('*' + (Split-Path " + _ps_quote(spec["remote_script"]) + " -Leaf) + '*') } | ForEach-Object { $_.ProcessId })",
        "$r.ansys_pids = @(Get-Process ansysedt,hf3d,HFSSCOMENGINE -ErrorAction SilentlyContinue | ForEach-Object { $_.Id })",
        "$c = Get-NetTCPConnection -LocalPort 1055 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1",
        "$r.license_owner = ''",
        "if ($c) { $p = Get-CimInstance Win32_Process -Filter ('ProcessId=' + $c.OwningProcess); if ($p) { $r.license_owner = [string]$p.ExecutablePath } }",
        "$r | ConvertTo-Json -Compress",
    ])
    proc = _run_ps(spec, ps, timeout=90)
    st = _last_json(proc.stdout)
    problems = []
    if st is None:
        problems.append("preflight probe returned no JSON (ssh/powershell failure?)")
        return {"raw_stdout": proc.stdout[-500:], "raw_stderr": proc.stderr[-500:]}, problems
    if not st.get("script_exists"):
        problems.append("remote solve script missing")
    if not st.get("out_dir"):
        problems.append("remote out dir missing")
    if st.get("solve_json"):
        problems.append("solve.json already exists: previous run finished or was interrupted")
    if st.get("lock"):
        problems.append("remote .aedt.lock exists: inspect processes and move stale lock first")
    if st.get("design_pids"):
        problems.append("solve script is already running: pids=" + repr(st.get("design_pids")))
    if st.get("ansys_pids"):
        problems.append("HFSS processes already running: pids=" + repr(st.get("ansys_pids")))
    lic = str(st.get("license_owner") or "")
    if not lic or "2026" not in lic:
        problems.append("port 1055 is not served by the 2026 PLE license: " + repr(lic))
    st["license_owner_ok"] = bool(lic and "2026" in lic)
    return st, problems


def launch(spec: dict):
    ps = "\n".join([
        "$ErrorActionPreference='Stop'",
        "$p = " + _ps_quote(spec["remote_python"]),
        "$s = " + _ps_quote(spec["remote_script"]),
        "$cmd = '\"' + $p + '\" \"' + $s + '\"'",
        "$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = $cmd }",
        "Start-Sleep -Seconds 3",
        "$alive = $false",
        "if ($r.ProcessId -gt 0) { $alive = [bool](Get-Process -Id $r.ProcessId -ErrorAction SilentlyContinue) }",
        "@{return_code=$r.ReturnValue; pid=$r.ProcessId; alive=$alive} | ConvertTo-Json -Compress",
    ])
    proc = _run_ps(spec, ps, timeout=90)
    res = _last_json(proc.stdout)
    if res is None:
        return None, ["launch probe returned no JSON: " + proc.stderr[-300:]]
    if res.get("return_code") != 0 or not res.get("pid"):
        return res, ["WMI Win32_Process.Create failed: " + json.dumps(res)]
    if not res.get("alive"):
        return res, ["launched process is not alive after 3 s"]
    return res, []


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="W20 remote HFSS preflight + WMI launch")
    ap.add_argument("--spec", required=True, help="launch spec JSON (host/key/remote paths)")
    ap.add_argument("--json", required=True, help="launch receipt JSON (workflow artifact)")
    ap.add_argument("--dry-run", action="store_true", help="preflight only; never create a process")
    args = ap.parse_args(argv)

    report = {
        "schema_version": "0.1.0", "kind": "remote_hfss_longrun_launch",
        "generated_at": _now(), "verdict": "FAIL", "state": "preflight",
        "dry_run": bool(args.dry_run), "problems": [],
    }
    try:
        spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        report["problems"].append(f"spec unreadable: {type(exc).__name__}: {exc}")
        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return 2

    report["spec"] = {k: spec.get(k) for k in ("host", "user", "remote_script", "remote_python", "remote_out", "expected_design")}
    st, problems = preflight(spec)
    report["preflight"] = st
    report["problems"] = problems
    if problems:
        report["state"] = "preflight_failed"
    elif args.dry_run:
        report["state"] = "preflight_ok"
        report["verdict"] = "PASS"
    else:
        res, lproblems = launch(spec)
        report["launch"] = res
        report["problems"] = lproblems
        if lproblems:
            report["state"] = "launch_failed"
        else:
            report["state"] = "launched"
            report["verdict"] = "PASS"
    out = Path(args.json)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"verdict": report["verdict"], "state": report["state"],
                      "problems": report["problems"], "pid": (report.get("launch") or {}).get("pid")},
                     ensure_ascii=False))
    return 0 if report["verdict"] == "PASS" else 4


if __name__ == "__main__":
    raise SystemExit(main())
