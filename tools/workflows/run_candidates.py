#!/usr/bin/env python3
"""W4 candidate sweep: run W2 (build/solve/export) + W3 (score) per candidate.

Each candidate gets its own run/s4p/score evidence under
``projects/dsp_cpwg_baseline/candidates/<id>/`` plus one comparison table, so a
width/impedance study is reproducible instead of a set of ad-hoc runs.

Usage:
    python tools/workflows/run_candidates.py --mode diff --length 50 \
        --w-mil 8.5,9.0,10.0 --s-mil 10.5 --g-mil 10 --fmax 10 --points 5
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PY = sys.executable
RUNNER = REPO / "tools/hfss/run_baseline_auto.py"
SCORER = REPO / "tools/score_diff_cpwg_skrf.py"
ROOT = REPO / "projects/dsp_cpwg_baseline/candidates"


def run(cmd: list[str]) -> tuple[int, str]:
    proc = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True)
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["diff", "se"], default="diff")
    ap.add_argument("--length", type=float, default=50.0)
    ap.add_argument("--w-mil", default="8.5,9.0,10.0")
    ap.add_argument("--s-mil", type=float, default=10.5)
    ap.add_argument("--g-mil", type=float, default=10.0)
    ap.add_argument("--fmax", type=float, default=10.0)
    ap.add_argument("--points", type=int, default=5)
    ap.add_argument("--delta-s", type=float, default=0.005, help="convergence MaxDeltaS")
    ap.add_argument("--out", type=Path, default=ROOT / "comparison.json")
    args = ap.parse_args(argv)

    widths = [float(x) for x in str(args.w_mil).split(",") if x.strip()]
    rows = []
    for w in widths:
        cid = f"w{w:g}_s{args.s_mil:g}"
        cdir = ROOT / cid
        cdir.mkdir(parents=True, exist_ok=True)
        s4p = cdir / "sparams.s4p"
        run_json = cdir / "run.json"
        score_json = cdir / "score.json"
        record = {"candidate": cid, "w_mil": w, "s_mil": args.s_mil, "g_mil": args.g_mil,
                  "mode": args.mode, "length_mm": args.length, "fmax_ghz": args.fmax,
                  "points": args.points}

        t0 = time.time()
        rc, out = run([PY, str(RUNNER), "--mode", args.mode, "--length", str(args.length),
                       "--w-mil", str(w), "--s-mil", str(args.s_mil), "--g-mil", str(args.g_mil),
                       "--fmax", str(args.fmax), "--points", str(args.points),
                       "--delta-s", str(args.delta_s),
                       "--s4p", str(s4p), "--out", str(run_json)])
        record["build_rc"] = rc
        record["build_s"] = round(time.time() - t0, 1)
        if run_json.exists():
            data = json.loads(run_json.read_text(encoding="utf-8"))
            record["solve_s"] = data.get("solve_s")
            record["port_list"] = data.get("port_list")
            record["status"] = data.get("status")
        if rc != 0 or not s4p.exists():
            record["verdict"] = "BUILD_FAILED"
            record["tail"] = out[-800:]
            rows.append(record)
            continue

        rc2, out2 = run([PY, str(SCORER), "--s4p", str(s4p), "--candidate", cid,
                         "--length-mm", str(args.length), "--out", str(score_json)])
        record["score_rc"] = rc2
        if score_json.exists():
            score = json.loads(score_json.read_text(encoding="utf-8"))
            record.update({"metrics": score.get("metrics"), "gates": score.get("gates"),
                           "verdict": score.get("verdict")})
        else:
            record["verdict"] = "SCORE_FAILED"
            record["tail"] = out2[-800:]
        rows.append(record)
        print(json.dumps({k: record.get(k) for k in ("candidate", "solve_s", "verdict")},
                         ensure_ascii=False), flush=True)

    payload = {"schema_version": "0.1.0", "kind": "candidate_sweep",
               "params": {"mode": args.mode, "length_mm": args.length, "s_mil": args.s_mil,
                          "g_mil": args.g_mil, "fmax_ghz": args.fmax, "points": args.points,
                          "delta_s": args.delta_s},
               "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
               "candidates": rows}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")

    print("\n| w (mil) | solve_s | Zdiff (Ω) | SDD11 (dB) | SDD21 (dB) | verdict |")
    print("|---|---|---|---|---|---|")
    for r in rows:
        m = r.get("metrics") or {}
        print(f"| {r['w_mil']:g} | {r.get('solve_s', '-')} | {m.get('zdiff_mean_ohm', '-')} | "
              f"{m.get('sdd11_worst_db', '-')} | {m.get('sdd21_min_db', '-')} | {r.get('verdict')} |")
    print(f"\nwrote {args.out}")
    return 0 if all(r.get("verdict") in ("PASS", "FAIL") for r in rows) else 4


if __name__ == "__main__":
    raise SystemExit(main())
