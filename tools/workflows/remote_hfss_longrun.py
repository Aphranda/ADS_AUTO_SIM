#!/usr/bin/env python3
"""W19 remote HFSS long-run post-flight audit.

This is the machine gate for a *remote, long-running* HFSS solve.  It reads
the evidence a remote runner leaves on disk (solve.json / solve.log / result
profile / EMConvData / exported Touchstone) and turns it into one JSON record
that the workflow dispatcher can judge.  It deliberately never talks to AEDT:
while a solve is running the only safe monitor is a read-only one.

Usage (through the dispatcher):
    python tools/workflows/run_workflow.py w19_remote_hfss_longrun \
        --set out_dir=<remote out dir> --set results=<*.aedtresults dir>

Usage (direct):
    python tools/workflows/remote_hfss_longrun.py --out <out_dir> \
        [--results <results_dir>] [--s4p <file.s4p>] [--json <audit.json>]

Exit codes follow docs/WORKFLOWS.md: 0 PASS, 2 argument error, 4 gate FAIL.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from datetime import datetime
from pathlib import Path


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _find_results_dir(out_dir: Path, solve: dict | None):
    """Locate the HFSS result dir from solve.json's project path, if possible."""
    project = (solve or {}).get("project")
    if not project:
        return None
    p = Path(str(project))
    # <work>\<design>.aedtresults\<design>.results
    cand = p.parent / (p.name + "results") / (p.stem + ".results")
    return cand if cand.exists() else None


_BASIS_RE = re.compile(
    r"Basis Element # (\d+), Frequency: ([0-9.]+)(GHz|MHz|Hz);.*?"
    r"S Matrix Error =\s+([0-9.]+)%"
)


def _parse_profile(path: Path):
    """Return every Basis Element record from an HFSS .profile file.

    A restarted interpolating sweep appends a second sequence to the same
    profile: the basis index repeats from an earlier checkpoint.  We keep the
    raw sequence and split it into branches on every non-increasing index, so
    an old high-water mark is never mistaken for current progress.
    """
    text = path.read_text(encoding="utf-8", errors="ignore")
    rows = []
    for m in _BASIS_RE.finditer(text):
        f = float(m.group(2))
        unit = m.group(3)
        if unit == "MHz":
            f /= 1000.0
        elif unit == "Hz":
            f /= 1e9
        rows.append({"basis": int(m.group(1)), "freq_ghz": f, "error_pct": float(m.group(4))})
    branches = []
    for row in rows:
        if not branches or row["basis"] <= branches[-1][-1]["basis"]:
            branches.append([])
        branches[-1].append(row)
    return rows, branches


def _parse_emconv(path: Path):
    text = path.read_text(encoding="utf-8", errors="ignore")
    out = {
        "is_converged": "IsConverged=true" in text,
    }
    m = re.search(r"ConvTarget='([0-9.]+)'", text)
    if m:
        out["delta_s_target"] = float(m.group(1))
    passes = [int(x) for x in re.findall(r"PassNo=(\d+)", text)]
    if passes:
        out["last_pass"] = max(passes)
    return out


def _parse_s4p(path: Path, expect_ports: int):
    """Parse the small Touchstone subset we own: GHz S MA R 50, N-port."""
    info = {
        "path": str(path),
        "size": path.stat().st_size,
        "option_line": None,
        "ports": [],
        "port_count": 0,
        "n_points": 0,
        "fmin_ghz": None,
        "fmax_ghz": None,
        "uniform_grid": False,
        "problems": [],
    }
    text = path.read_text(encoding="utf-8", errors="ignore")
    lines = text.splitlines()
    data = []
    ports = {}
    for line in lines:
        s = line.strip()
        if not s:
            continue
        if s.startswith("!"):
            m = re.match(r"!\s*Port\[(\d+)\]\s*=\s*(.+?)\s*$", s)
            if m:
                ports[int(m.group(1))] = m.group(2)
            continue
        if s.startswith("#"):
            info["option_line"] = s
            continue
        try:
            data.append([float(x) for x in s.split()])
        except ValueError:
            info["problems"].append("non-numeric Touchstone data line")
            break
    info["ports"] = [ports[k] for k in sorted(ports)]
    info["port_count"] = len(ports)
    opt = info["option_line"] or ""
    if "GHz" not in opt or " MA " not in (" " + opt + " ") and "MA" not in opt:
        info["problems"].append("Touchstone header is not GHz S MA")
    if info["port_count"] != expect_ports:
        info["problems"].append(f"port count {info['port_count']} != {expect_ports}")

    # GHz S MA: each frequency block starts with freq + expect_ports*2 values;
    # continuation lines carry expect_ports*2 values.  We accept both wrap styles.
    # The writer used here writes one full frequency block per line.
    n2 = expect_ports * 2
    freqs = []
    for toks in data:
        if len(toks) == n2 + 1:
            freqs.append(toks[0])
        elif len(toks) == n2:
            if not freqs:
                info["problems"].append("Touchstone continuation line before first frequency")
                break
        else:
            info["problems"].append(f"unexpected Touchstone row width {len(toks)}")
            break
    info["n_points"] = len(freqs)
    if freqs:
        info["fmin_ghz"] = min(freqs)
        info["fmax_ghz"] = max(freqs)
        bad = [i for i in range(1, len(freqs)) if freqs[i] <= freqs[i - 1]]
        if bad:
            info["problems"].append("Touchstone frequencies not strictly increasing")
        if len(freqs) >= 2:
            steps = [round(freqs[i + 1] - freqs[i], 9) for i in range(len(freqs) - 1)]
            info["uniform_grid"] = (max(steps) - min(steps)) <= 1e-6
            info["step_ghz"] = round(sum(steps) / len(steps), 9)
    if info["n_points"] < 2:
        info["problems"].append("Touchstone has fewer than 2 frequency points")
    return info


def build_report(args):
    out_dir = Path(args.out)
    problems = []
    report = {
        "schema_version": "0.1.0",
        "kind": "remote_hfss_longrun_audit",
        "generated_at": _now(),
        "out_dir": str(out_dir),
        "verdict": "FAIL",
        "state": "incomplete",
        "problems": problems,
    }
    solve_path = out_dir / "solve.json"
    if not solve_path.exists():
        problems.append("solve.json missing: run is still in progress or was interrupted")
        return report
    try:
        solve = _load_json(solve_path)
    except Exception as exc:  # noqa: BLE001
        problems.append(f"solve.json unreadable: {type(exc).__name__}: {exc}")
        return report
    report["run"] = {
        k: solve.get(k)
        for k in (
            "status", "analyze_ok", "solve_s", "elapsed_s", "started", "finished",
            "project", "design", "setup_names", "sweeps", "s4p", "s4p_size",
            "export_attempts",
        )
    }
    if solve.get("status") != "solved":
        problems.append(f"solve.json status is {solve.get('status')!r}, not 'solved'")
    if solve.get("analyze_ok") is not True:
        problems.append("analyze_ok is not true")
    report["state"] = "exported" if solve.get("status") == "solved" else str(solve.get("status"))

    # --- s4p -------------------------------------------------------------
    s4p_path = Path(args.s4p) if args.s4p else Path(str(solve.get("s4p") or ""))
    if not str(s4p_path) or not s4p_path.exists():
        problems.append("s4p missing from solve.json or on disk")
    else:
        try:
            s4p = _parse_s4p(s4p_path, args.expect_ports)
        except Exception as exc:  # noqa: BLE001
            s4p = {"problems": [f"s4p unreadable: {type(exc).__name__}: {exc}"]}
        report["s4p"] = s4p
        if s4p.get("size", 0) <= args.min_s4p_size:
            s4p["problems"].append(f"s4p size <= {args.min_s4p_size}")
        problems.extend(s4p.get("problems", []))

    # --- result/profile evidence ----------------------------------------
    results = Path(args.results) if args.results else _find_results_dir(out_dir, solve)
    report["results_dir"] = str(results) if results else None
    if results is None or not results.exists():
        problems.append("results dir not found (pass --results to point at *.aedtresults\\<design>.results)")
    else:
        profiles = sorted(results.glob("*.profile"), key=lambda p: p.stat().st_mtime, reverse=True)
        if not profiles:
            problems.append("no *.profile in results dir")
        else:
            rows, branches = _parse_profile(profiles[0])
            report["profile"] = {
                "file": profiles[0].name,
                "n_entries": len(rows),
                "n_branches": len(branches),
                "rollbacks": max(0, len(branches) - 1),
            }
            if not rows:
                problems.append("profile has no Basis Element records")
            else:
                last_branch = branches[-1]
                last = last_branch[-1]
                report["profile"].update(
                    {
                        "branch_start_basis": last_branch[0]["basis"],
                        "last_basis": last["basis"],
                        "last_freq_ghz": last["freq_ghz"],
                        "last_error_pct": last["error_pct"],
                        "branch_min_error_pct": min(r["error_pct"] for r in last_branch),
                    }
                )
                target = float(args.target_pct)
                report["profile"]["target_pct"] = target
                report["profile"]["target_met"] = last["error_pct"] <= target
                report["profile"]["completion"] = (
                    "tolerance_met" if last["error_pct"] <= target
                    else ("max_basis" if last["basis"] >= args.max_basis else "unconverged")
                )
                if args.require_target and last["error_pct"] > target:
                    problems.append(
                        f"require-target: last error {last['error_pct']:.3f}% > {target:g}%"
                    )
        em = sorted(results.glob("*.EMConvData"), key=lambda p: p.stat().st_mtime, reverse=True)
        if em:
            report["adaptive"] = _parse_emconv(em[0])
            if args.require_adaptive_converged and not report["adaptive"].get("is_converged"):
                problems.append("adaptive convergence flag is not true")

    report["verdict"] = "PASS" if not problems else "FAIL"
    return report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="W19 remote HFSS long-run post-flight audit")
    ap.add_argument("--out", required=True, help="remote runner out dir (contains solve.json)")
    ap.add_argument("--results", default=None, help="*.aedtresults\\<design>.results dir (optional override)")
    ap.add_argument("--s4p", default=None, help="Touchstone path (optional override)")
    ap.add_argument("--json", default=None, help="write audit JSON here (default: stdout)")
    ap.add_argument("--expect-ports", type=int, default=4)
    ap.add_argument("--target-pct", type=float, default=0.25)
    ap.add_argument("--max-basis", type=int, default=301)
    ap.add_argument("--min-s4p-size", type=int, default=1000)
    ap.add_argument("--require-target", action="store_true")
    ap.add_argument("--require-adaptive-converged", action="store_true")
    args = ap.parse_args(argv)

    try:
        report = build_report(args)
    except Exception as exc:  # noqa: BLE001
        report = {
            "schema_version": "0.1.0", "kind": "remote_hfss_longrun_audit",
            "generated_at": _now(), "verdict": "FAIL",
            "state": "error", "problems": [f"{type(exc).__name__}: {exc}"],
        }
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.json:
        p = Path(args.json)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text + "\n", encoding="utf-8")
    else:
        print(text)
    if args.json:
        print(json.dumps({"verdict": report["verdict"], "state": report.get("state"),
                          "problems": report.get("problems", [])}, ensure_ascii=False))
    return 0 if report["verdict"] == "PASS" else 4


if __name__ == "__main__":
    raise SystemExit(main())
