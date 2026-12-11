#!/usr/bin/env python3
"""Diagnose why the 4-port differential model solves in ~4 s.

Builds the same geometry as run_baseline_auto (--mode diff) but stops before
analyze; prints port list, validation result and the design messages so the
cause (invalid port / degenerate geometry / net short) is visible.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
MIL = 0.0254


def main() -> int:
    from ansys.aedt.core import Hfss3dLayout

    w, s, g, L, band = 10 * MIL, 10.5 * MIL, 10 * MIL, 50.0, 2.0
    Y = s / 2 + w / 2 + g + band
    proj = REPO / "projects/dsp_cpwg_baseline/baseline" / f"diag_{int(time.time())}.aedt"
    app = Hfss3dLayout(project=str(proj), design="DIAG", version="2026.1",
                       non_graphical=True, new_desktop=True, close_on_exit=False)
    out = {"project": str(proj)}
    try:
        from simads.config.stackups import load_stackup_config
        from simads.hfss.stackup import ensure_stackup_materials, reset_stackup_from_config

        cfg = load_stackup_config(REPO / "config/stackups/TU933P_2L_TOP.json")
        ensure_stackup_materials(app, cfg)
        reset_stackup_from_config(app, cfg)

        m = app.modeler
        yc = s / 2 + w / 2
        m.create_rectangle("L2_GND", ["0mm", f"{-Y}mm"], [f"{L}mm", f"{2*Y}mm"], name="gnd_l2", net="GND")
        def trace_poly(name, net, yc0):
            pts = [["0mm", f"{yc0 - w/2}mm"], [f"{L}mm", f"{yc0 - w/2}mm"],
                   [f"{L}mm", f"{yc0 + w/2}mm"], ["0mm", f"{yc0 + w/2}mm"]]
            m.create_polygon("TOP", pts, name=name, net=net)

        trace_poly("trace_p", "SIG_P", yc)
        trace_poly("trace_n", "SIG_N", -yc)
        y_out = yc + w / 2 + g
        m.create_rectangle("TOP", ["0mm", f"{y_out}mm"], [f"{L}mm", f"{band}mm"], name="cop_p", net="GND")
        m.create_rectangle("TOP", ["0mm", f"{-y_out - band}mm"], [f"{L}mm", f"{band}mm"], name="cop_n", net="GND")

        made = []
        for name, x in (("P1", 0.0), ("P2", L)):
            for tag, y in (("p", yc), ("n", -yc)):
                before = set(app.port_list)
                try:
                    app.create_pin_port(name=f"{name}_{tag}", x=x, y=y, rotation=0,
                                        top_layer="TOP", bottom_layer="L2_GND")
                except Exception as exc:
                    made.append({"port": f"{name}_{tag}", "error": f"{type(exc).__name__}: {exc}"})
                    continue
                new = sorted(set(app.port_list) - before)
                made.append({"port": f"{name}_{tag}", "x": x, "y": round(y, 4), "created": new})
        out["ports"] = made
        out["port_list"] = list(app.port_list)

        setup = app.create_setup("S20")
        setup.props["Frequency"] = "20GHz"
        setup.props["MaxDeltaS"] = 0.02
        app.create_linear_count_sweep(setup="S20", unit="GHz", start_frequency=0.05,
                                      stop_frequency=20.0, num_of_freq_points=11,
                                      name="Sw20", sweep_type="Interpolating")
        app.save_project()
        try:
            out["validate"] = bool(app.validate_full_design())
        except Exception as exc:
            out["validate_error"] = f"{type(exc).__name__}: {exc}"
        try:
            msgs = app.odesign.GetMessages("")
            out["messages"] = str(msgs)[:2000]
        except Exception as exc:
            out["messages_error"] = f"{type(exc).__name__}: {exc}"
        try:
            t0 = time.time()
            out["analyze_ret"] = bool(app.analyze("S20"))
            out["analyze_s"] = round(time.time() - t0, 1)
        except Exception as exc:
            out["analyze_error"] = f"{type(exc).__name__}: {exc}"
    finally:
        try:
            app.release_desktop(True, True)
        except Exception:
            pass
    print(json.dumps(out, indent=2, ensure_ascii=False, default=str)[:2500])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
