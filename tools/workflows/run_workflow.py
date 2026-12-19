#!/usr/bin/env python3
"""Workflow dispatcher: run a workflow from config/workflows.json under contract.

A workflow passes only when (a) the entry script exits 0, (b) every declared
artifact exists, and (c) every machine-readable check in ``checks`` holds for
the produced JSON. Checks are evaluated here, not in prose, so a 3.9 s
"solution" cannot pass just because an s4p file appeared.

Usage:
    python tools/workflows/run_workflow.py w0_contracts
    python tools/workflows/run_workflow.py w2_build_solve_export --set mode=se --set length=50
    python tools/workflows/run_workflow.py --list
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MANIFEST = REPO / "config" / "workflows.json"
RUNS = REPO / "projects" / "dsp_cpwg_baseline" / "runs"


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def load_manifest() -> dict:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def dig(data, dotted: str):
    cur = data
    for part in dotted.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            raise KeyError(dotted)
    return cur


def evaluate(check: dict, values: dict) -> tuple[bool, str]:
    """Return (ok, detail). Paths in checks are resolved against REPO."""
    op = check.get("op", "exists")
    target = str(check.get("file", "")).format(**values)
    path = (REPO / target).resolve() if target else None
    if op == "exists":
        return (path is not None and path.exists(), f"{target} exists")
    if op == "size_gt":
        ok = path is not None and path.exists() and path.stat().st_size > int(check["value"])
        return ok, f"{target} size>{check['value']}"
    if path is None or not path.exists():
        return False, f"{target} missing"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        return False, f"{target} unreadable: {type(exc).__name__}"
    if op == "policy_port_freq":
        # A pin port is only trustworthy below the limit (see R19/R20): above it
        # the port itself absorbs power, so the run must not pass silently.
        limit = float(check.get("limit_ghz", 30.0))
        try:
            port = str(dig(data, check.get("port_path", "port_type")))
            fmax = float(dig(data, check.get("freq_path", "fmax_ghz")))
        except (KeyError, TypeError, ValueError):
            return False, "port_type/fmax_ghz missing in evidence"
        ok = (fmax <= limit) or (port in check.get("high_freq_port_types", ["edge", "wave"]))
        return ok, f"fmax={fmax:g} GHz, port={port} (limit {limit:g} GHz)"
    try:
        actual = dig(data, check["path"])
    except (KeyError, TypeError):
        return False, f"{target}:{check['path']} missing"
    expected = check.get("value")
    if isinstance(expected, str) and expected.startswith("{"):
        expected = values.get(expected.strip("{}"), expected)
        if isinstance(expected, str) and expected.isdigit():
            expected = int(expected)
    if op == "eq":
        return actual == expected, f"{check['path']}={actual!r} == {expected!r}"
    if op == "in":
        return actual in expected, f"{check['path']}={actual!r} in {expected!r}"
    if op == "le":
        return float(actual) <= float(expected), f"{check['path']}={actual} <= {expected}"
    if op == "ge":
        return float(actual) >= float(expected), f"{check['path']}={actual} >= {expected}"
    if op == "gt":
        return float(actual) > float(expected), f"{check['path']}={actual} > {expected}"
    if op == "len_eq":
        return len(actual) == int(expected), f"len({check['path']})={len(actual)} == {expected}"
    if op == "len_ge":
        return len(actual) >= int(expected), f"len({check['path']})={len(actual)} >= {expected}"
    return False, f"unknown op {op}"


def build_env(manifest: dict) -> dict:
    env = os.environ.copy()
    prepend = [str(REPO / p) for p in manifest.get("env", {}).get("PYTHONPATH_PREPEND", [])]
    missing = [p for p in prepend if not Path(p).exists()]
    env["PYTHONPATH"] = os.pathsep.join(prepend + ([env["PYTHONPATH"]] if env.get("PYTHONPATH") else []))
    if missing:
        env["SIMADS_ENV_WARNING"] = "missing:" + ",".join(missing)
    return env


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #
def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("workflow", nargs="?", help="workflow id, see --list")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--set", action="append", default=[], metavar="K=V")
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
    values = dict(item.split("=", 1) for item in args.set if "=" in item)
    values.setdefault("mode", "se")
    values.setdefault("margin_mm", "10")
    values.setdefault("rules", "config/allegro_params_example.json")
    values.setdefault("length", "50")
    values.setdefault("w", "10")
    values.setdefault("s", "10.5")
    values.setdefault("g", "10")
    values.setdefault("fmax", "20")
    values.setdefault("points", "21")
    values.setdefault("widths", "8.5,9.0,10.0")
    values.setdefault("reviewer", "unassigned")
    values.setdefault("delta_s", "0.005")
    values.setdefault("solve_timeout_s", "600")
    values.setdefault("ports", "2" if values["mode"] == "se" else "4")
    stamp = time.strftime("%Y%m%d-%H%M%S")
    values.setdefault("s4p", str(RUNS.parent / "results" / f"{args.workflow}_{stamp}.s4p"))
    values.setdefault("run_json", str(RUNS / f"{args.workflow}_{stamp}.json"))
    values.setdefault("score_json", str(RUNS.parent / "results" / f"{args.workflow}_{stamp}_score.json"))
    values.setdefault("candidate", args.workflow)

    cmd = [sys.executable, str(REPO / wf["entry"])] + [str(a).format(**values) for a in wf["args"]]
    record = {"schema_version": "0.2.0", "kind": "workflow_run",
              "workflow": args.workflow, "title": wf["title"],
              "tool": {"python": sys.version.split()[0]},
              "argv": cmd, "started_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "params": values,
              "inputs": wf.get("inputs", []), "checks": []}

    t0 = time.time()
    try:
        proc = subprocess.run(cmd, cwd=REPO, env=build_env(manifest), capture_output=True,
                              text=True, timeout=wf.get("timeout_s", 1800))
        record.update({"returncode": proc.returncode,
                       "stdout_tail": proc.stdout[-2000:], "stderr_tail": proc.stderr[-2000:]})
    except subprocess.TimeoutExpired as exc:
        record.update({"returncode": -1, "error": f"timeout after {exc.timeout}s"})
    except BaseException as exc:  # noqa: BLE001 - must still write evidence
        record.update({"returncode": -2, "error": f"{type(exc).__name__}: {exc}"})
    record["wall_s"] = round(time.time() - t0, 1)

    artifacts = []
    for pattern in wf.get("artifacts", []):
        p = (REPO / str(pattern).format(**values)).resolve()
        artifacts.append({"path": str(p), "exists": p.exists(),
                          "size": p.stat().st_size if p.exists() else 0})
    record["artifacts"] = artifacts

    checks = []
    for check in wf.get("checks", []):
        ok, detail = evaluate(check, values)
        checks.append({"check": check, "ok": ok, "detail": detail})
    record["checks"] = checks

    passed = (record.get("returncode") == 0
              and all(a["exists"] and a["size"] > 0 for a in artifacts)
              and all(c["ok"] for c in checks))
    record["verdict"] = "PASS" if passed else "FAIL"

    RUNS.mkdir(parents=True, exist_ok=True)
    wf_path = RUNS / f"wf_{args.workflow}_{stamp}.json"
    wf_path.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"workflow": args.workflow, "verdict": record["verdict"],
                      "returncode": record.get("returncode"), "wall_s": record["wall_s"],
                      "failed_checks": [c for c in checks if not c["ok"]],
                      "artifacts": artifacts}, ensure_ascii=False, indent=2))
    return 0 if passed else 4


if __name__ == "__main__":
    raise SystemExit(main())
