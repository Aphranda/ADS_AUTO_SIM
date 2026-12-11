#!/usr/bin/env python3
"""Build -> port -> solve -> export for the 50 mm CPWG baseline, fully non-graphical.

Ports: Hfss3dLayout.create_edge_port returns None even on success, so success is
detected by diffing app.port_list. Each trace gets one port at each end.

Usage:
    python tools/hfss/run_baseline_auto.py --length 50 --w-mil 10 --s-mil 10.5 --g-mil 10 \
        --fmax 20 --points 41 --s4p projects/dsp_cpwg_baseline/results/base.s4p
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
import traceback
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
MIL = 0.0254




def _flush(path: Path, payload: dict) -> None:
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
    ap.add_argument("--version", default="2026.1")
    ap.add_argument("--skip-solve", action="store_true")
    ap.add_argument("--s4p", type=Path, default=REPO / "projects/dsp_cpwg_baseline/results/base.s4p")
    ap.add_argument("--out", type=Path, default=REPO / "projects/dsp_cpwg_baseline/runs/auto_baseline.json")
    args = ap.parse_args(argv)

    from ansys.aedt.core import Hfss3dLayout

    w, s, g = args.w_mil * MIL, args.s_mil * MIL, args.g_mil * MIL
    Y = s / 2 + w / 2 + g + args.band_mm
    payload = {"status": "starting", "geometry_mil": {"w": args.w_mil, "s": args.s_mil, "g": args.g_mil}}

    app = None
    try:
        proj = REPO / "projects/dsp_cpwg_baseline/baseline" / f"BL_{int(time.time())}.aedt"
        app = Hfss3dLayout(project=str(proj), design="BL", version=args.version,
                           non_graphical=True, new_desktop=True, close_on_exit=False)

        # stackup via the repo helper that is known to work with this install
        from simads.config.stackups import load_stackup_config
        from simads.hfss.stackup import ensure_stackup_materials, reset_stackup_from_config
        stackup = load_stackup_config(REPO / "config/stackups/TU933P_2L_TOP.json")
        ensure_stackup_materials(app, stackup)
        reset_stackup_from_config(app, stackup)
        payload["stackup"] = stackup.stackup_id

        m = app.modeler
        yc = s / 2 + w / 2
        # reference plane on L2 (never on TOP: a TOP rectangle under the traces
        # overlaps them and degenerates the port solution - see ROUND_01 R1)
        m.create_rectangle("L2_GND", ["0mm", f"{-Y}mm"], [f"{args.length}mm", f"{2*Y}mm"],
                           name="gnd_l2", net="GND")
        if args.mode == "se":
            m.create_rectangle("TOP", ["0mm", f"{-w/2}mm"], [f"{args.length}mm", f"{w}mm"],
                               name="trace", net="SIG")
        else:
            m.create_rectangle("TOP", ["0mm", f"{yc - w/2}mm"], [f"{args.length}mm", f"{w}mm"],
                               name="trace_p", net="SIG_P")
            m.create_rectangle("TOP", ["0mm", f"{-yc - w/2}mm"], [f"{args.length}mm", f"{w}mm"],
                               name="trace_n", net="SIG_N")
        # coplanar ground strips on TOP, outside the pair only (no middle strip:
        # s < 2g leaves no room between the traces)
        band = args.band_mm
        y_out = yc + w / 2 + g
        m.create_rectangle("TOP", ["0mm", f"{y_out}mm"], [f"{args.length}mm", f"{band}mm"],
                           name="coplanar_p", net="GND")
        m.create_rectangle("TOP", ["0mm", f"{-y_out - band}mm"], [f"{args.length}mm", f"{band}mm"],
                           name="coplanar_n", net="GND")

        # ports: pin ports (TOP -> L2) at both ends of every trace. Edge ports were
        # unreliable for the mirrored second trace (only 3 of 4 could be created).
        made = []
        ys = [0.0] if args.mode == "se" else [yc, -yc]
        for name, x in (("P1", 0.0), ("P2", args.length)):
            for i, y in enumerate(ys):
                tag = f"{name}_{i+1}"
                prev = set(app.port_list)
                try:
                    app.create_pin_port(name=tag, x=x, y=y, rotation=0,
                                        top_layer="TOP", bottom_layer="L2_GND")
                except Exception as exc:
                    made.append({"port": tag, "error": f"{type(exc).__name__}: {exc}"})
                    continue
                made.append({"port": tag, "x": x, "y": round(y, 4),
                             "created": sorted(set(app.port_list) - prev)})
        payload["ports"] = made
        payload["port_list"] = list(app.port_list)

        setup = app.create_setup("S20")
        setup.props["Frequency"] = f"{args.fmax}GHz"
        setup.props["MaxDeltaS"] = 0.02
        # NOTE: setup.props["MaximumPasses"] is silently ignored by 3D Layout
        # (it lives under AdaptiveSettings/.../MaxPasses); leave it at the default
        # rather than pretending it was applied.
        app.create_linear_count_sweep(setup="S20", unit="GHz", start_frequency=0.05,
                                      stop_frequency=args.fmax, num_of_freq_points=args.points,
                                      name="Sw20", sweep_type="Interpolating")
        app.save_project()
        payload["project"] = str(proj)
        payload["status"] = "built"
        _flush(args.out, payload)

        need = 2 if args.mode == "se" else 4
        if not args.skip_solve and len(app.port_list) >= need:
            t0 = time.time()
            app.analyze("S20")
            payload["solve_s"] = round(time.time() - t0, 1)
            if payload["solve_s"] < 30:
                payload["solve_suspect_short"] = True
            # Save right after the solve: closing a dirty project is what blocks
            # non-graphical AEDT in CloseProject and hides every later message.
            try:
                app.save_project()
            except Exception as exc:
                payload["save_after_solve_error"] = f"{type(exc).__name__}: {exc}"
            payload["sweeps"] = list(app.existing_analysis_sweeps)
            _flush(args.out, payload)

            from simads.hfss.aedt_startup import stable_export_touchstone

            args.s4p.parent.mkdir(parents=True, exist_ok=True)
            exported, attempts = stable_export_touchstone(app, setup="S20", sweep="Sw20",
                                                          output_file=str(args.s4p), attempts=3)
            payload["exported"] = str(exported)
            payload["export_attempts"] = attempts
            payload["s4p"] = str(args.s4p) if args.s4p.exists() else None
            payload["s4p_size"] = args.s4p.stat().st_size if args.s4p.exists() else 0
            payload["status"] = "solved" if payload["s4p"] else "export_failed"
            _flush(args.out, payload)
    except BaseException as exc:
        payload.update({"status": "failed", "error_type": type(exc).__name__, "error": str(exc),
                        "traceback": traceback.format_exc()})
        _flush(args.out, payload)
    finally:
        # Release last: a blocked close used to swallow the whole evidence JSON.
        if app is not None:
            try:
                app.release_desktop(True, True)
            except Exception as exc:
                payload["release_error"] = f"{type(exc).__name__}: {exc}"
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
        print(json.dumps({k: payload.get(k) for k in
                          ("status", "port_list", "ports", "s4p", "solve_s", "error")},
                         ensure_ascii=False, indent=2, default=str)[:1500])
    ok = payload["status"] in ("built", "solved")
    if ok and payload.get("solve_suspect_short"):
        ok = False
    if ok and payload["status"] == "solved" and not payload.get("s4p"):
        ok = False
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
