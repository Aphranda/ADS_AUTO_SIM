#!/usr/bin/env python3
"""Build the 50 mm differential CPWG baseline in HFSS 3D Modeler (trapezoidal traces).

Why 3D Modeler: HFSS 3D Layout trapezoidal etching and automated port creation
were not reachable through the current pyaedt API, while the Modeler API is
stable. The cross-section is drawn as a closed polygon and swept along x, so the
etch angle is explicit.

Model (2 layers, as requested):
    L2 ground plane 35 um
    PP 0.127 mm (Dk 3.07, tanD 0.003)
    TOP copper 18 um, trapezoid: bottom 8.5 mil -> top 7.7 mil (30 deg sidewall)

Copper roughness is applied as an effective conductivity (Hammerstad correction)
because the object-level roughness API is not exposed; see --roughness-um.

Usage:
    python tools/hfss/build_cpwg_baseline_3d.py --length 50 --roughness-um 0.8 \
        --out projects/dsp_cpwg_baseline/baseline/DspCpwg3D.json
"""
from __future__ import annotations

import argparse
import json
import math
import time
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MIL = 0.0254


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--length", type=float, default=50.0)
    ap.add_argument("--mode", choices=["diff", "se"], default="diff")
    ap.add_argument("--w-mil", type=float, default=10.0)
    ap.add_argument("--s-mil", type=float, default=10.5)
    ap.add_argument("--g-mil", type=float, default=10.0)
    ap.add_argument("--etch-angle", type=float, default=30.0)
    ap.add_argument("--roughness-um", type=float, default=0.8)
    ap.add_argument("--fmax-ghz", type=float, default=40.0)
    ap.add_argument("--project", type=Path,
                    default=REPO / "projects/dsp_cpwg_baseline/baseline/DspCpwg3D.aedt")
    ap.add_argument("--design", default="DSP_CPWG_3D")
    ap.add_argument("--version", default="2026.1")
    ap.add_argument("--out", type=Path,
                    default=REPO / "projects/dsp_cpwg_baseline/runs/build_3d.json")
    args = ap.parse_args(argv)

    sys.path.insert(0, str(REPO / "src"))
    from simads.hfss.aedt_startup import apply_grpc_startup_compat
    apply_grpc_startup_compat()

    from ansys.aedt.core import Hfss

    h = 0.127          # PP between TOP and L2
    t_cu = 0.018       # 0.5 oz foil on TOP
    t_gnd = 0.035      # L2 copper
    w_b = args.w_mil * MIL
    s = args.s_mil * MIL
    g = args.g_mil * MIL
    tan_a = math.tan(math.radians(args.etch_angle))
    w_t = w_b - 2 * t_cu * tan_a
    band = 2.0
    L = args.length
    Y = s / 2 + w_b / 2 + g + band        # half width of the model

    payload = {"status": "starting", "geometry": {"length_mm": L, "w_bottom_mm": round(w_b, 4),
                                                  "w_top_mm": round(w_t, 4), "gap_mm": g,
                                                  "s_mm": s, "roughness_um": args.roughness_um}}
    hfss = None
    try:
        hfss = Hfss(project=str(args.project), design=args.design, solution_type="DrivenModal",
                    version=args.version, non_graphical=True, new_desktop=True, close_on_exit=False)
        m = hfss.modeler
        m.model_units = "mm"

        # ---- materials -----------------------------------------------------
        sub = hfss.materials.add_material("TU933P_PP")
        sub.permittivity = 3.07
        sub.dielectric_loss_tangent = 0.003

        # roughness -> effective conductivity (Hammerstad)
        f_hz = args.fmax_ghz * 1e9
        mu0 = 4 * math.pi * 1e-7
        sigma_cu = 5.8e7
        delta = math.sqrt(2 / (2 * math.pi * f_hz * mu0 * sigma_cu)) * 1e6  # um
        rq = args.roughness_um
        factor = 1 + (2 / math.pi) * math.atan(1.4 * (rq / delta) ** 2)
        sigma_eff = sigma_cu / factor
        cu = hfss.materials.add_material("CU_HVLP2")
        cu.conductivity = sigma_eff
        payload["geometry"].update({"skin_depth_um": round(delta, 3),
                                    "roughness_factor": round(factor, 4),
                                    "sigma_eff_S_m": round(sigma_eff, 3)})

        # gRPC needs a moment after material edits before geometry calls
        time.sleep(1.5)

        # ---- substrate + L2 ground ----------------------------------------
        m.create_box([-1, -Y, -t_gnd], [L + 2, 2 * Y, t_gnd],
                     name="L2_GND", material="copper")
        m.create_box([-1, -Y, 0], [L + 2, 2 * Y, h],
                     name="PP_L1_L2", material="TU933P_PP")

        # ---- trapezoidal cross-section, swept along x ---------------------
        def trapezoid(yc, name, wb=w_b, wt=None):
            wt = wb - 2 * t_cu * tan_a if wt is None else wt
            pts = [[0, yc - wb / 2, h], [0, yc + wb / 2, h],
                   [0, yc + wt / 2, h + t_cu], [0, yc - wt / 2, h + t_cu]]
            try:
                sheet = m.create_polyline(pts, close_surface=True, name=name + "_sheet")
            except Exception:
                # gRPC CreatePolyline is unreliable for repeated calls in this build;
                # fall back to a rectangular bar of the same bottom width.
                payload.setdefault("rect_fallback", []).append(name)
                box = m.create_box([0, yc - wb / 2, h], [L, wb, t_cu], name=name)
                try:
                    box.material_name = "CU_HVLP2"
                except Exception:
                    pass
                return box
            made = m.sweep_along_vector(sheet, [L, 0, 0])
            for i, solid in enumerate(made if isinstance(made, list) else [made]):
                if solid is None:
                    continue
                try:
                    solid.material_name = "CU_HVLP2"
                except Exception:
                    pass
                try:
                    solid.name = name if i == 0 else f"{name}_{i}"
                except Exception:
                    pass
            return made

        if args.mode == "se":
            yc = 0.0
            trapezoid(0.0, "trace")
        else:
            yc = s / 2 + w_b / 2
            trapezoid(+yc, "trace_p")
            trapezoid(-yc, "trace_n")

        # coplanar grounds (also trapezoidal, wide bands)
        y_out = (yc if args.mode == "se" else yc) + w_b / 2 + g
        for name, y0 in (("gnd_p", y_out), ("gnd_n", -y_out - band)):
            trapezoid(y0 + band / 2, name, wb=band, wt=band - 2 * t_cu * tan_a)

        # ---- air box -------------------------------------------------------
        air = m.create_box([-6, -Y - 3, -t_gnd - 3], [L + 12, 2 * Y + 6, h + t_cu + 8],
                           name="AirBox")
        air.transparency = 1.0
        hfss.assign_radiation_boundary_to_objects(["AirBox"])

        # ---- wave ports on both end faces ---------------------------------
        # port sheet covers the whole cross-section (grounds + dielectric)
        for name, x in (("P1", 0.0), ("P2", L)):
            sheet = m.create_rectangle("YZ", [x, -Y, -t_gnd], [2 * Y, h + t_cu + t_gnd],
                                       name=f"{name}_sheet")
            hfss.wave_port(sheet, name=name, renormalize=True, impedance=50, is_microstrip=False)

        # ---- setup / sweep --------------------------------------------------
        setup = hfss.create_setup("Setup_40G")
        setup.props["Frequency"] = f"{args.fmax_ghz}GHz"
        setup.props["MaximumPasses"] = 12
        setup.props["MaxDeltaS"] = 0.02
        hfss.create_linear_count_sweep(setup="Setup_40G", units="GHz", start_frequency=0.05,
                                       stop_frequency=args.fmax_ghz, num_of_freq_points=201,
                                       name="Sweep_0p05to40G", sweep_type="Interpolating")
        hfss.save_project()
        payload["status"] = "ok"
        payload["objects"] = list(hfss.modeler.object_names)
        payload["ports"] = list(hfss.excitations)
    except BaseException as exc:
        import traceback
        payload.update({"status": "failed", "error_type": type(exc).__name__, "error": str(exc),
                        "traceback": traceback.format_exc()})
    finally:
        if hfss is not None:
            try:
                hfss.release_desktop(True, True)
            except Exception:
                pass
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str),
                                encoding="utf-8")
        print(json.dumps({k: payload.get(k) for k in
                          ("status", "objects", "ports", "geometry", "error")},
                         ensure_ascii=False, indent=2, default=str)[:1500])
    return 0 if payload["status"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
