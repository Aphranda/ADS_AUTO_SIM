#!/usr/bin/env python3
"""Parametric grid: build -> differential wave ports -> solve -> score, per (w, s).

This is the "参数化建模" loop: the pair is generated from parameters (w, s, g,
length), not edited by hand. Each grid point is a complete evidence set
(build json, s4p, score json) under results/param/, and the aggregate table is
written to results/param/param_grid.json for the heatmap tool.

Why the extra port step: the builder's pin ports are fine for lumped checks but
DSP-T07 requires wave ports above 30 GHz, and ROUND_26 showed that a single
differential wave port per end is the only geometry that validates
(per-line faces overlap at this pitch).

Usage:
    python runs_param_grid.py --w-mil 7.4,8.2,9.0 --s-mil 7.9,8.8,9.7 \
        --fmax 20 --points 15 --cores 10
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(r"D:\Work\ADS_AUTO_SIM")
PY = sys.executable
RUNS = REPO / "projects/dsp_cpwg_baseline/runs"
RESULTS = REPO / "projects/dsp_cpwg_baseline/results"
PARAM = RESULTS / "param"


def run(cmd: list[str]) -> tuple[int, str]:
    proc = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True)
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--w-mil", default="7.4,8.2,9.0")
    ap.add_argument("--s-mil", default="7.9,8.8,9.7")
    ap.add_argument("--g-mil", type=float, default=10.0)
    ap.add_argument("--length", type=float, default=50.0)
    ap.add_argument("--fmax", type=float, default=20.0)
    ap.add_argument("--points", type=int, default=15)
    ap.add_argument("--cores", type=int, default=10)
    ap.add_argument("--out", type=Path, default=PARAM / "param_grid.json")
    args = ap.parse_args(argv)
    PARAM.mkdir(parents=True, exist_ok=True)

    ws = [float(x) for x in args.w_mil.split(",")]
    ss = [float(x) for x in args.s_mil.split(",")]
    rows, started = [], time.time()
    for w in ws:
        for s in ss:
            tag = f"w{w:g}_s{s:g}"
            build = RUNS / f"param_{tag}_build.json"
            s4p = PARAM / f"param_{tag}.s4p"
            score = PARAM / f"param_{tag}_score.json"
            row = {"tag": tag, "w_mil": w, "s_mil": s, "status": "starting"}
            print(f"== {tag}", flush=True)

            rc, out = run([PY, str(REPO / "tools/hfss/run_baseline_auto.py"),
                           "--mode", "diff", "--length", str(args.length),
                           "--w-mil", str(w), "--s-mil", str(s), "--g-mil", str(args.g_mil),
                           "--fmax", str(args.fmax), "--points", str(args.points),
                           "--delta-s", "0.005", "--port-type", "pin", "--skip-solve",
                           "--out", str(build), "--s4p", str(s4p)])
            if rc != 0 or not build.exists():
                row.update(status="build_failed", detail=out[-300:])
                rows.append(row)
                continue
            proj = Path(json.loads(build.read_text(encoding="utf-8"))["project"])
            edb = proj.with_suffix(".aedb")
            row["project"] = str(edb)

            rc, out = run([PY, str(REPO / "runs_make_diff_wave_ports.py"),
                           str(edb), str(args.length), str(w), str(s), "3", "3"])
            if rc != 0:
                row.update(status="port_failed", detail=out[-300:])
                rows.append(row)
                continue
            # drop the stale AEDT wrapper so the EDB edits are what AEDT loads
            for suffix in (".aedt", ".aedtresults"):
                p = proj.with_suffix(suffix)
                if p.is_dir():
                    import shutil

                    shutil.rmtree(p, ignore_errors=True)
                elif p.exists():
                    p.unlink()

            env = {**__import__("os").environ, "SIMADS_CORES": str(args.cores)}
            proc = subprocess.run([PY, str(REPO / "runs_conv_3g.py"), str(edb),
                                   str(args.fmax), str(args.fmax), str(args.points), str(s4p)],
                                  cwd=REPO, capture_output=True, text=True, env=env)
            if not s4p.exists():
                row.update(status="solve_failed", detail=(proc.stdout or "")[-300:])
                rows.append(row)
                continue

            rc, out = run([PY, str(REPO / "tools/score_diff_cpwg_skrf.py"),
                           "--s4p", str(s4p), "--candidate", f"param_{tag}",
                           "--length-mm", str(args.length), "--w-mm", str(w * 0.0254),
                           "--out", str(score)])
            if score.exists():
                sc = json.loads(score.read_text(encoding="utf-8"))
                m = sc.get("metrics") or {}
                row.update(status="solved", zdiff_mean_ohm=m.get("zdiff_mean_ohm"),
                           zdiff_min_ohm=m.get("zdiff_min_ohm"),
                           sdd11_worst_db=m.get("sdd11_worst_db"),
                           sdd21_min_db=m.get("sdd21_min_db"),
                           gates=sc.get("gates"), verdict=sc.get("verdict"))
            else:
                row.update(status="score_failed", detail=out[-300:])
            rows.append(row)
            args.out.write_text(json.dumps({"settings": vars(args), "rows": rows,
                                            "elapsed_s": round(time.time() - started, 1)},
                                           indent=2, ensure_ascii=False, default=str),
                                encoding="utf-8")
            print(f"   -> {row.get('status')} Zdiff={row.get('zdiff_mean_ohm')}", flush=True)

    args.out.write_text(json.dumps({"settings": vars(args), "rows": rows,
                                    "elapsed_s": round(time.time() - started, 1)},
                                   indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    print(f"wrote {args.out} ({sum(1 for r in rows if r.get('status') == 'solved')}/{len(rows)} solved)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
