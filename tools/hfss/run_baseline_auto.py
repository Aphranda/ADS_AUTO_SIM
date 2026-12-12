#!/usr/bin/env python3
"""Build -> port -> solve -> export for the CPWG baseline (thin CLI).

All 3D Layout operations live in ``simads.hfss.layout_ops``; this script only
parses arguments, calls those operations and writes stage-by-stage evidence, so
a blocked AEDT close can no longer swallow the run context.

Ports are pin ports (TOP -> L2 reference): edge ports cannot be created on the
mirrored trace of a differential pair (only 3 of 4 succeed).

Usage:
    python tools/hfss/run_baseline_auto.py --mode diff --length 50 --w-mil 10 \
        --s-mil 10.5 --g-mil 10 --fmax 20 --points 21 \
        --s4p projects/dsp_cpwg_baseline/results/diff_10mil.s4p
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import traceback
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
MIL = 0.0254


class _BuildOnly(Exception):
    """Raised to leave the AEDT session before the isolated solve starts."""


def flush(path: Path, payload: dict) -> None:
    """Write evidence after every stage so a hang never loses the context."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["diff", "se"], default="diff")
    ap.add_argument("--length", type=float, default=50.0)
    ap.add_argument("--w-mil", type=float, default=10.0)
    ap.add_argument("--s-mil", type=float, default=10.5)
    ap.add_argument("--g-mil", type=float, default=10.0)
    ap.add_argument("--band-mm", type=float, default=2.0)
    ap.add_argument("--fmax", type=float, default=20.0)
    ap.add_argument("--points", type=int, default=41)
    ap.add_argument("--delta-s", type=float, default=0.02, help="convergence MaxDeltaS")
    ap.add_argument("--version", default="2026.1")
    ap.add_argument("--stackup", type=Path, default=REPO / "config/stackups/TU933P_2L_TOP.json")
    ap.add_argument("--port-type", choices=["pin", "edge"], default="pin")
    ap.add_argument("--solve-timeout-s", type=int, default=None,
                    help="hard wall-clock limit for analyze (default: env or 900)")
    ap.add_argument("--preclean", action="store_true", help="kill AEDT and clear stale locks first")
    ap.add_argument("--no-coplanar", action="store_true",
                    help="skip the coplanar ground strips (test for parallel-plate loss)")
    ap.add_argument("--signal-layer", default=None, help="defaults to the stackup geometry")
    ap.add_argument("--ref-layer", default=None, help="defaults to the stackup geometry")
    ap.add_argument("--isolated-solve", action="store_true",
                    help="solve+export in a child process (hard wall-clock timeout)")
    ap.add_argument("--skip-solve", action="store_true")
    ap.add_argument("--s4p", type=Path, default=REPO / "projects/dsp_cpwg_baseline/results/base.s4p")
    ap.add_argument("--out", type=Path, default=REPO / "projects/dsp_cpwg_baseline/runs/auto_baseline.json")
    args = ap.parse_args(argv)

    from simads.hfss import layout_ops


    w, s, g = args.w_mil * MIL, args.s_mil * MIL, args.g_mil * MIL
    yc = s / 2 + w / 2
    payload = {"status": "starting",
               "geometry_mil": {"w": args.w_mil, "s": args.s_mil, "g": args.g_mil},
               "mode": args.mode, "length_mm": args.length, "delta_s": args.delta_s,
               "port_type": args.port_type, "fmax_ghz": args.fmax, "points": args.points}
    if args.preclean:
        payload["preclean"] = layout_ops.clean_environment()

    proj = REPO / "projects/dsp_cpwg_baseline/baseline" / f"BL_{int(time.time())}.aedt"
    try:
        with layout_ops.open_layout(proj, "BL", version=args.version) as app:
            payload["stackup"] = layout_ops.apply_stackup(app, args.stackup)
            from simads.config.stackups import load_stackup_config as _load

            _cfg = _load(args.stackup)
            sig_layer = args.signal_layer or _cfg.geometry.signal_layer
            ref_layer = args.ref_layer or _cfg.geometry.reference_ground_layer
            payload["sig_layer"], payload["ref_layer"] = sig_layer, ref_layer
            payload["project"] = str(proj)

            # reference plane on L2 (never on TOP: a TOP rectangle under the
            # traces overlaps them and degenerates the port solution)
            layout_ops.draw_ground(app, f"gnd_{ref_layer.lower()}", "GND", ref_layer, -yc - w / 2 - g - args.band_mm,
                                   +yc + w / 2 + g + args.band_mm, args.length)
            if args.mode == "se":
                layout_ops.draw_trace(app, "trace", "SIG", sig_layer, 0.0, w, args.length)
            else:
                layout_ops.draw_trace(app, "trace_p", "SIG_P", sig_layer, yc, w, args.length)
                layout_ops.draw_trace(app, "trace_n", "SIG_N", sig_layer, -yc, w, args.length)
            if args.mode == "diff" and not args.no_coplanar:
                # Coplanar strips are only drawn for the pair: on a single-ended
                # model they make AEDT pick 'TOP:GND:coplanar_n' with three
                # ZReferences, which fails to solve in ~4 s (audit R1).
                y_out = yc + w / 2 + g
                layout_ops.draw_ground(app, "coplanar_p", "GND", sig_layer, y_out,
                                       y_out + args.band_mm, args.length)
                layout_ops.draw_ground(app, "coplanar_n", "GND", sig_layer, -y_out - args.band_mm,
                                       -y_out, args.length)
            payload["status"] = "geometry"
            flush(args.out, payload)

            ys = [0.0] if args.mode == "se" else [yc, -yc]
            if args.port_type == "pin":
                sites = [(f"P{ix}_{iy+1}", x, y)
                         for ix, x in enumerate((0.0, args.length)) for iy, y in enumerate(ys)]
                made = layout_ops.add_pin_ports(app, sites, top=sig_layer, bottom=ref_layer)
            else:
                traces = ("trace",) if args.mode == "se" else ("trace_p", "trace_n")
                sites = []
                for ix, _x in enumerate((0.0, args.length)):
                    for iy, trace in enumerate(traces):
                        ref = "coplanar_p" if iy == 0 else "coplanar_n"
                        # edge 1 and 3 are the two end faces of the drawn rectangle
                        sites.append((f"P{ix}_{trace}", trace, 1 if ix == 0 else 3, ref, 1))
                made = layout_ops.add_edge_ports(app, sites)
            payload["ports"] = made
            payload["port_list"] = list(app.port_list)
            payload["status"] = "ports"
            flush(args.out, payload)

            layout_ops.add_setup_sweep(app, "S20", args.fmax, args.points, delta_s=args.delta_s)
            app.save_project()
            payload["status"] = "built"
            try:
                try:
                    payload["sweeps"] = list(app.existing_analysis_sweeps)
                except Exception as exc:
                    payload["sweeps_error"] = f"{type(exc).__name__}: {exc}"
            except Exception as exc:
                payload["sweeps_error"] = f"{type(exc).__name__}: {exc}"
            flush(args.out, payload)

            need = 2 if args.mode == "se" else 4
            if args.isolated_solve and not args.skip_solve and len(app.port_list) >= need:
                payload["status"] = "built_isolated"
                flush(args.out, payload)
                raise _BuildOnly()
            if not args.skip_solve and len(app.port_list) >= need:
                payload["solve_timeout_s"] = args.solve_timeout_s or int(os.environ.get("SIMADS_SOLVE_TIMEOUT_S", "900"))
                result = layout_ops.solve(app, "S20", timeout_s=args.solve_timeout_s)
                payload.update(result)
                if result.get("timeout"):
                    # AEDT was killed; the worker thread is still blocked inside
                    # gRPC and release_desktop() would hang, so leave immediately.
                    payload["status"] = "solve_timeout"
                    flush(args.out, payload)
                    print(json.dumps({"status": "solve_timeout", "solve_s": result.get("solve_s"),
                                      "limit_s": result.get("limit_s")}, ensure_ascii=False))
                    os._exit(0)
                # Save right after solve: closing a dirty project blocks
                # non-graphical AEDT in CloseProject.
                try:
                    app.save_project()
                except Exception as exc:
                    payload["save_after_solve_error"] = f"{type(exc).__name__}: {exc}"
                try:
                    payload["sweeps"] = list(app.existing_analysis_sweeps)
                except Exception as exc:
                    payload["sweeps_error"] = f"{type(exc).__name__}: {exc}"
                flush(args.out, payload)

                exported = layout_ops.export(app, "S20", "SwS20", args.s4p)
                payload.update(exported)
                payload["s4p"] = str(args.s4p) if args.s4p.exists() else None
                payload["status"] = "solved" if payload["s4p"] else "export_failed"
                flush(args.out, payload)
    except _BuildOnly:
        pass
    except BaseException as exc:
        payload.update({"status": "failed", "error_type": type(exc).__name__,
                        "error": str(exc), "traceback": traceback.format_exc()})
        flush(args.out, payload)

    if args.isolated_solve and payload.get("status") == "built_isolated":
        limit = args.solve_timeout_s or int(os.environ.get("SIMADS_SOLVE_TIMEOUT_S", "900"))
        payload["solve_timeout_s"] = limit
        iso = layout_ops.solve_isolated(Path(payload["project"]), "BL", "S20", "SwS20",
                                        args.s4p, args.out.with_suffix(".solve.json"),
                                        timeout_s=limit)
        payload["isolated"] = iso
        payload["solve_s"] = iso.get("solve_s")
        payload["s4p"] = iso.get("s4p")
        payload["status"] = iso.get("status", "solve_failed")
        flush(args.out, payload)

    flush(args.out, payload)
    print(json.dumps({k: payload.get(k) for k in
                      ("status", "port_list", "s4p", "solve_s", "suspect_short", "error")},
                     ensure_ascii=False, indent=2, default=str)[:1500])
    ok = payload["status"] in ("built", "solved") and not payload.get("suspect_short")
    if payload["status"] == "solved" and not payload.get("s4p"):
        ok = False
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
