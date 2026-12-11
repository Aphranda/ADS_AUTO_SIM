#!/usr/bin/env python3
"""Workflow dispatcher: run a workflow from config/workflows.json under contract.

Every run writes ``projects/dsp_cpwg_baseline/runs/wf_<id>_<stamp>.json`` with
status, tool versions, stage timings and the produced artifacts, so a workflow
is reproducible evidence, not just a document.

Usage:
    python tools/workflows/run_workflow.py w0_contracts
    python tools/workflows/run_workflow.py w2_build_solve_export --set mode=se --set length=50
    python tools/workflows/run_workflow.py --list
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MANIFEST = REPO / "config" / "workflows.json"
RUNS = REPO / "projects" / "dsp_cpwg_baseline" / "runs"


def load_manifest() -> dict:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("workflow", nargs="?", help="workflow id, see --list")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--set", action="append", default=[], metavar="K=V", help="fill {placeholders}")
    args = ap.parse_args(argv)

    manifest = load_manifest()
    wfs = manifest["workflows"]
    if args.list or not args.workflow:
        for wid, wf in wfs.items():
            print(f"{wid:24} {wf['title']}")
        return 0 if args.list else 2
    if args.workflow not in wfs:
        print(f"unknown workflow: {args.workflow}", file=sys.stderr)
        return 2

    wf = wfs[args.workflow]
    values = {k: v for k, v in (item.split("=", 1) for item in args.set if "=" in item)}
    values.setdefault("mode", "se")
    values.setdefault("length", "50")
    values.setdefault("w", "10")
    values.setdefault("s", "10.5")
    values.setdefault("g", "10")
    values.setdefault("fmax", "20")
    values.setdefault("points", "21")
    stamp = time.strftime("%H%M%S")
    values.setdefault("s4p", str(RUNS.parent / "results" / f"{args.workflow}_{stamp}.s4p"))
    values.setdefault("run_json", str(RUNS / f"{args.workflow}_{stamp}.json"))
    values.setdefault("score_json", str(RUNS.parent / "results" / f"{args.workflow}_{stamp}_score.json"))
    values.setdefault("candidate", args.workflow)

    cmd = [sys.executable, str(REPO / wf["entry"])] + [str(a).format(**values) for a in wf["args"]]
    env = dict(**{k: v for k, v in manifest.get("env", {}).items()})
    import os
    run_env = os.environ.copy()
    for k, v in env.items():
        run_env[k] = str(REPO / v) if k == "PYTHONPATH" else v

    record = {"schema_version": "0.1.0", "workflow": args.workflow, "title": wf["title"],
              "argv": cmd, "started_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
              "params": values}
    t0 = time.time()
    try:
        proc = subprocess.run(cmd, cwd=REPO, env=run_env, capture_output=True, text=True,
                              timeout=wf.get("timeout_s", 1800))
        record.update({"returncode": proc.returncode,
                       "stdout_tail": proc.stdout[-2000:], "stderr_tail": proc.stderr[-2000:]})
    except subprocess.TimeoutExpired as exc:
        record.update({"returncode": -1, "error": f"timeout after {exc.timeout}s"})
    record["wall_s"] = round(time.time() - t0, 1)

    artifacts = []
    for pattern in wf.get("artifacts", []):
        p = Path(str(pattern).format(**values))
        artifacts.append({"path": str(p), "exists": p.exists(),
                          "size": p.stat().st_size if p.exists() else 0})
    record["artifacts"] = artifacts
    gates_ok = record.get("returncode") == 0 and all(a["exists"] for a in artifacts)
    record["verdict"] = "PASS" if gates_ok else "FAIL"

    RUNS.mkdir(parents=True, exist_ok=True)
    (RUNS / f"wf_{args.workflow}_{stamp}.json").write_text(
        json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"workflow": args.workflow, "verdict": record["verdict"],
                      "returncode": record.get("returncode"), "wall_s": record["wall_s"],
                      "artifacts": artifacts}, ensure_ascii=False, indent=2))
    return 0 if gates_ok else 4


if __name__ == "__main__":
    raise SystemExit(main())
