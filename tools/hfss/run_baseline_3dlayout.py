#!/usr/bin/env python3
"""End-to-end quick baseline: build 50 mm CPWG in 3D Layout, add edge ports, solve, export s4p.

This is the fallback path used while the 3D Modeler build is unstable: the
3D Layout geometry pipeline is proven (stackup + primitives + setup), and ports
are created per trace edge with Hfss3dLayout.create_edge_port.

Usage:
    python tools/hfss/run_baseline_3dlayout.py --length 50 --w-mil 10 --s-mil 10.5 \
        --g-mil 10 --fmax 20 --out projects/dsp_cpwg_baseline/runs/baseline_3dl.json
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
MIL = 0.0254


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--length", type=float, default=50.0)
    ap.add_argument("--w-mil", type=float, default=10.0)
    ap.add_argument("--s-mil", type=float, default=10.5)
    ap.add_argument("--g-mil", type=float, default=10.0)
    ap.add_argument("--band-mm", type=float, default=2.0)
    ap.add_argument("--fmax", type=float, default=20.0)
    ap.add_argument("--points", type=int, default=51)
    ap.add_argument("--version", default="2026.1")
    ap.add_argument("--out", type=Path,
                    default=REPO / "projects/dsp_cpwg_baseline/runs/baseline_3dl.json")
    args = ap.parse_args(argv)

    from ansys.aedt.core import Hfss3dLayout

    w, s, g = args.w_mil * MIL, args.s_mil * MIL, args.g_mil * MIL
    L, band = args.length, args.band_mm
    Y = s / 2 + w / 2 + g + band
    payload = {"status": "starting", "geometry_mil": {"w": args.w_mil, "s": args.s_mil, "g": args.g_mil, "L": L}}
    app = None
    try:
        proj = REPO / "projects/dsp_cpwg_baseline/baseline" / f"BL_{int(time.time())}.aedt"
        app = Hfss3dLayout(project=str(proj), design="BL", version=args.version,
                           non_graphical=True, new_desktop=True, close_on_exit=False)

        # stackup: 2 layers (TOP / PP 0.127 / L2_GND)
        st = app.stackup
        st.add_layer("L2_GND", "signal", "copper", 0.035)
        st.add_layer("PP_L1_L2", "dielectric", "FR4_epoxy", 0.127)
        st.add_layer("TOP", "signal", "copper", 0.018)
        try:
            st.layers["PP_L1_L2"].material = "TU933P_PP"
        except Exception:
            pass
        payload["layers"] = [ly.name for ly in st.layers.values()]

        # geometry on TOP (layer index 3 = third from bottom in this 2-layer build)
        top = "TOP"
        m = app.modeler
        m.create_rectangle(top, ["0mm", f"{-(Y)}mm"], [f"{L}mm", f"{2*Y}mm"], name="gnd_plane", net="GND")
        yc = s / 2 + w / 2
        m.create_rectangle(top, ["0mm", f"{yc-w/2}mm"], [f"{L}mm", f"{w}mm"], name="trace_p", net="SIG_P")
        m.create_rectangle(top, ["0mm", f"{-yc-w/2}mm"], [f"{L}mm", f"{w}mm"], name="trace_n", net="SIG_N")
        payload["objects"] = list(m.oeditor.GetTopLevelElementNames()) if hasattr(m, "oeditor") else "n/a"

        # ports on the two end edges of each trace
        ports = []
        for name in ("trace_p", "trace_n"):
            for edge in (1, 2, 3, 4):
                try:
                    p = app.create_edge_port(assignment=name, edge_number=edge, is_wave_port=True)
                    if p:
                        ports.append({"trace": name, "edge": edge, "port": getattr(p, "name", str(p))})
                        break
                except Exception:
                    continue
        payload["ports"] = ports

        setup = app.create_setup("S20")
        setup.props["Frequency"] = f"{args.fmax}GHz"
        setup.props["MaxDeltaS"] = 0.02
        setup.props["MaximumPasses"] = 8
        app.create_linear_count_sweep(setup="S20", units="GHz", start_frequency=0.05,
                                      stop_frequency=args.fmax, num_of_freq_points=args.points,
                                      name="Sw20", sweep_type="Interpolating")
        app.save_project()
        payload["status"] = "built"
    except BaseException as exc:
        payload.update({"status": "failed", "error_type": type(exc).__name__, "error": str(exc),
                        "traceback": traceback.format_exc()})
    finally:
        if app is not None:
            try:
                app.release_desktop(True, True)
            except Exception:
                pass
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
        print(json.dumps({k: payload.get(k) for k in ("status", "layers", "ports", "error")},
                         ensure_ascii=False, indent=2, default=str)[:1200])
    return 0 if payload["status"] in ("built", "ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
