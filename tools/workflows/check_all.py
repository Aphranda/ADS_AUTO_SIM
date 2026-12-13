#!/usr/bin/env python3
"""One-command round closure: W0 (contracts) -> W1 (smoke) -> W7 (system audit).

Every round is supposed to end with the same three gates; this script runs them
in order, stops at the first failure and prints a one-screen summary.

Usage:
    python tools/workflows/check_all.py            # full (starts AEDT for the smoke)
    python tools/workflows/check_all.py --no-smoke # skip the AEDT gate
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
RUNNER = REPO / "tools/workflows/run_workflow.py"


def run(workflow: str) -> tuple[int, dict]:
    proc = subprocess.run([sys.executable, str(RUNNER), workflow],
                          cwd=REPO, capture_output=True, text=True, timeout=1800)
    payload = {}
    try:
        payload = json.loads(proc.stdout[proc.stdout.index("{"):])
    except Exception:
        payload = {"raw": proc.stdout[-400:]}
    return proc.returncode, payload


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-smoke", action="store_true", help="skip W1 (needs AEDT)")
    args = ap.parse_args(argv)

    steps = [("w0_contracts", "契约门")]
    steps.append(("w14_script_registry", "脚本登记门"))
    steps.append(("w15_workflow_registry", "工作流登记门"))
    steps.append(("w13_log_conventions", "日志规范门"))
    if not args.no_smoke:
        steps.append(("w1_smoke", "冒烟门（启 AEDT）"))
    steps.append(("w7_system_audit", "体系自检"))

    results = []
    failed = None
    for wid, title in steps:
        rc, payload = run(wid)
        verdict = payload.get("verdict", "?")
        results.append({"workflow": wid, "title": title, "returncode": rc, "verdict": verdict})
        print(f"{'OK  ' if rc == 0 else 'FAIL'}  {wid:20} {title:18} {verdict}  ({payload.get('wall_s', '?')} s)")
        if rc != 0:
            failed = wid
            if payload.get("failed_checks"):
                for c in payload["failed_checks"]:
                    print(f"        - {c.get('detail')}")
            break

    summary = {"schema_version": "0.1.0", "kind": "check_all",
               "steps": results, "verdict": "PASS" if failed is None else "FAIL",
               "failed_at": failed}
    out = REPO / "projects/dsp_cpwg_baseline/runs/check_all.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"verdict: {summary['verdict']}  -> {out}")
    return 0 if failed is None else 4


if __name__ == "__main__":
    sys.exit(main())
