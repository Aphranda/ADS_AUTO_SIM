#!/usr/bin/env python3
"""Solve a parametric HFSS 3D channel and export Touchstone.

The channel is built by tools/hfss/build_diff_via_channel.py from a spec whose
geometry lives in 33 HFSS design variables (Via_r, Pad_r, Anti_r, Pitch,
Trace_w, Trace_gap, Gnd_*, L_top, ...). This script only solves it: open, run the
setup that the builder created, export, and write a run record with the variable
set, so a parametric rebuild always carries proof of *which* parameters produced
which S-parameters.

Usage:
    python tools/hfss/solve_param_channel.py --project <aedt> --setup Setup_0to38G \
        --s4p out.s4p --out run.json [--cores 10]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
from pathlib import Path

REPO = Path(r"D:\Work\ADS_AUTO_SIM")
sys.path.insert(0, str(REPO / "src"))

from ansys.aedt.core import Hfss, settings  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", type=Path, required=True)
    ap.add_argument("--design", default="DiffViaChannel")
    ap.add_argument("--setup", default="Setup_0to38G")
    ap.add_argument("--sweep", default="Sweep_0to38G_401pt")
    ap.add_argument("--s4p", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--cores", type=int, default=int(os.environ.get("SIMADS_CORES", "0")))
    ap.add_argument("--limit-s", type=int, default=21600)
    args = ap.parse_args(argv)

    settings.aedt_log_file = str(args.out.with_suffix(".aedt.log"))
    t0 = time.time()
    payload = {"status": "starting", "project": str(args.project), "setup": args.setup,
               "cores": args.cores}
    app = None
    try:
        app = Hfss(project=str(args.project), design=args.design, version="2026.1",
                   non_graphical=True, new_desktop=True, close_on_exit=True)
        # Hfss (3D) exposes `ports`; `port_list` only exists on Hfss3dLayout
        # (design.py:634 vs analysis_3d_layout.py:332).
        payload["ports"] = list(app.ports)
        variables = {}
        try:
            manager = app.variable_manager
            source = getattr(manager, "design_variables", None) or manager.variables
            variables = {k: str(v) for k, v in source.items()}
        except Exception as exc:  # noqa: BLE001
            payload["variables_error"] = f"{type(exc).__name__}: {exc}"[:160]
        payload["variables"] = variables
        payload["variables_count"] = len(variables)
        if args.cores:
            try:
                app.set_custom_hpc_options(cores=args.cores, tasks=1)
                payload["hpc"] = f"cores={args.cores}"
            except Exception as exc:  # noqa: BLE001
                payload["hpc_error"] = f"{type(exc).__name__}: {exc}"[:160]

        box = {}

        def worker():
            try:
                box["ok"] = bool(app.analyze_setup(args.setup))
            except Exception as exc:  # noqa: BLE001
                box["error"] = f"{type(exc).__name__}: {exc}"[:300]

        th = threading.Thread(target=worker, daemon=True)
        t_solve = time.time()
        th.start()
        th.join(args.limit_s)
        payload["solve_s"] = round(time.time() - t_solve, 1)
        payload["analyze"] = box.get("ok", False)
        payload["timeout"] = th.is_alive()
        payload["analyze_error"] = box.get("error")
        if payload["analyze"]:
            args.s4p.parent.mkdir(parents=True, exist_ok=True)
            sweep = args.sweep or None
            exported = app.export_touchstone(setup=args.setup, sweep=sweep,
                                             output_file=str(args.s4p))
            payload["export"] = str(exported)
            payload["s4p"] = str(args.s4p)
            payload["s4p_bytes"] = args.s4p.stat().st_size if args.s4p.exists() else 0
            payload["status"] = "solved" if payload["s4p_bytes"] > 0 else "export_failed"
            try:
                app.save_project()
            except Exception:
                pass
        else:
            payload["status"] = "solve_failed"
    except BaseException as exc:  # noqa: BLE001
        payload.update(status="failed", error=f"{type(exc).__name__}: {exc}"[:400])
    finally:
        if app is not None:
            try:
                app.release_desktop(False, True)
            except Exception:
                pass
        payload["wall_s"] = round(time.time() - t0, 1)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps({k: payload.get(k) for k in
                          ("status", "analyze", "solve_s", "s4p_bytes", "variables_count")},
                         ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
