#!/usr/bin/env python3
"""Port + solve the CPWG baseline design and export Touchstone.

Ports are created with ``Hfss3dLayout.create_ports_by_nets`` (the 3D Layout API
does not accept an x/y point), then the existing setup is solved and the
4-port S-parameters are exported for scoring.

Usage:
    python tools/hfss/run_cpwg_baseline.py --project projects/dsp_cpwg_baseline/baseline/DspCpwgBaseline.aedt \
        --design DSP_CPWG_BASELINE --nets SIG_P SIG_N --setup Setup_0p1to40G --sweep Sweep_0p1to40G_201pt \
        --s4p projects/dsp_cpwg_baseline/results/baseline.s4p --out projects/dsp_cpwg_baseline/runs/solve_baseline.json
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", type=Path, required=True)
    ap.add_argument("--design", required=True)
    ap.add_argument("--nets", nargs="+", default=["SIG_P", "SIG_N"])
    ap.add_argument("--setup", default="Setup_0p1to40G")
    ap.add_argument("--sweep", default="Sweep_0p1to40G_201pt")
    ap.add_argument("--s4p", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--version", default="2026.1")
    ap.add_argument("--ports-only", action="store_true")
    args = ap.parse_args(argv)

    from ansys.aedt.core import Hfss3dLayout

    t0 = time.time()
    payload = {"status": "starting", "project": str(args.project), "design": args.design}
    try:
        app = Hfss3dLayout(project=str(args.project), design=args.design,
                           version=args.version, non_graphical=True, new_desktop=True,
                           close_on_exit=False)
        existing = list(app.port_list)
        payload["ports_before"] = existing
        if not existing:
            made = app.create_ports_by_nets(list(args.nets))
            payload["ports_created"] = [getattr(p, "name", str(p)) for p in (made or [])]
        payload["ports_after"] = list(app.port_list)
        app.save_project()

        if not args.ports_only:
            payload["analyze_start"] = time.strftime("%H:%M:%S")
            app.analyze_setup(args.setup)
            payload["analyze_ok"] = True
            args.s4p.parent.mkdir(parents=True, exist_ok=True)
            out = app.export_touchstone(setup=args.setup, sweep=args.sweep,
                                        output_file=str(args.s4p)) if hasattr(app, "export_touchstone") else None
            payload["touchstone"] = str(out or args.s4p)
        payload["status"] = "ok"
    except BaseException as exc:
        payload.update({"status": "failed", "error_type": type(exc).__name__,
                        "error": str(exc), "traceback": traceback.format_exc()})
    finally:
        payload["wall_s"] = round(time.time() - t0, 1)
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
        print(json.dumps({k: payload.get(k) for k in
                          ("status", "ports_before", "ports_after", "touchstone", "wall_s", "error")},
                         ensure_ascii=False, indent=2, default=str))
    return 0 if payload["status"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
