#!/usr/bin/env python3
"""Build a 100 mm CPWG baseline (single-ended or differential) on TU-933+ L1.

Purpose: verify the differential baseline in
``DSP_SIM/800G_V21_差分阻抗匹配表.xlsx`` against a full-wave model, using the
stackup from ``config/stackups/TU933P_8L.json`` (L1 -> L2 = 0.127 mm PP, Dk 3.07).

Geometry is straight (no bends) so that only the cross-section is under test:
    - differential: two traces, width w, gap s, coplanar ground at gap g
    - single-ended: one trace, width w, coplanar ground both sides at gap g

Usage:
    python tools/layout/generate_cpwg_baseline_layout.py --mode diff --w-mil 8.5 \
        --s-mil 10.5 --g-mil 10 --length 100 --out projects/dsp_cpwg_baseline/baseline/layout.json
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MIL = 0.0254


def build(mode: str, w_mil: float, s_mil: float, g_mil: float, length: float,
          band_mm: float, port_w_mil: float) -> dict:
    w, s, g = w_mil * MIL, s_mil * MIL, g_mil * MIL
    shapes = [{"kind": "boundary", "layer": "EM_BOUNDARY", "name": "board_outline",
               "x": -5.0, "y": -(s / 2 + w + g + band_mm + 5.0),
               "w": length + 10.0, "h": 2 * (s / 2 + w + g + band_mm + 5.0)}]
    shapes.append({"kind": "reference_ground_plane", "layer": "L2_GND", "name": "gnd_l2",
                   "x": -5.0, "y": -(s / 2 + w + g + band_mm + 5.0),
                   "w": length + 10.0, "h": 2 * (s / 2 + w + g + band_mm + 5.0),
                   "metadata": {"net": "GND"}})

    def rect(name, net, x, y, wid, hei):
        return {"kind": "rect", "layer": "cond", "name": name, "x": round(x, 4), "y": round(y, 4),
                "w": round(wid, 4), "h": round(hei, 4), "metadata": {"net": net}}

    if mode == "diff":
        yc = s / 2 + w / 2
        shapes.append(rect("trace_p", "SIG_P", 0.0, yc - w / 2, length, w))
        shapes.append(rect("trace_n", "SIG_N", 0.0, -yc - w / 2, length, w))
        # coplanar ground: outside both traces
        y_out = yc + w / 2 + g
        shapes.append(rect("gnd_p", "GND", 0.0, y_out, length, band_mm))
        shapes.append(rect("gnd_n", "GND", 0.0, -y_out - band_mm, length, band_mm))
        ports = [
            {"name": "P1", "number": 1, "x": 0.0, "y": yc, "width": w, "layer": "cond",
             "orientation_deg": 180.0, "reference": None, "kind": "port", "metadata": {"pair": "DIFF_IN"}},
            {"name": "P2", "number": 2, "x": 0.0, "y": -yc, "width": w, "layer": "cond",
             "orientation_deg": 180.0, "reference": None, "kind": "port", "metadata": {"pair": "DIFF_IN"}},
            {"name": "P3", "number": 3, "x": length, "y": yc, "width": w, "layer": "cond",
             "orientation_deg": 0.0, "reference": None, "kind": "port", "metadata": {"pair": "DIFF_OUT"}},
            {"name": "P4", "number": 4, "x": length, "y": -yc, "width": w, "layer": "cond",
             "orientation_deg": 0.0, "reference": None, "kind": "port", "metadata": {"pair": "DIFF_OUT"}},
        ]
    else:
        shapes.append(rect("trace", "SIG", 0.0, -w / 2, length, w))
        y_out = w / 2 + g
        shapes.append(rect("gnd_p", "GND", 0.0, y_out, length, band_mm))
        shapes.append(rect("gnd_n", "GND", 0.0, -y_out - band_mm, length, band_mm))
        ports = [
            {"name": "P1", "number": 1, "x": 0.0, "y": 0.0, "width": w, "layer": "cond",
             "orientation_deg": 180.0, "reference": None, "kind": "port", "metadata": {}},
            {"name": "P2", "number": 2, "x": length, "y": 0.0, "width": w, "layer": "cond",
             "orientation_deg": 0.0, "reference": None, "kind": "port", "metadata": {}},
        ]

    return {
        "metadata": {
            "layout_id": f"cpwg_baseline_{mode}_{int(length)}mm",
            "stackup_id": "TU933P_2L_TOP",
            "generator": "tools/layout/generate_cpwg_baseline_layout.py",
            "mode": mode,
            "geometry_mil": {"w": w_mil, "s": s_mil if mode == "diff" else None, "g": g_mil,
                             "length": length, "band": band_mm / MIL},
            "geometry_mm": {"w": round(w, 4), "s": round(s, 4) if mode == "diff" else None,
                            "g": round(g, 4), "length": length},
            "suppress_default_reference_ground_plane": True,
            "note": "straight line, coplanar ground as two bands; L2 is the reference plane",
        },
        "shapes": shapes,
        "ports": ports,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mode", choices=["diff", "se"], default="diff")
    ap.add_argument("--w-mil", type=float, default=8.5)
    ap.add_argument("--s-mil", type=float, default=10.5)
    ap.add_argument("--g-mil", type=float, default=10.0)
    ap.add_argument("--length", type=float, default=100.0)
    ap.add_argument("--band-mm", type=float, default=2.0)
    ap.add_argument("--port-w-mil", type=float, default=0.0)
    ap.add_argument("--out", default=str(REPO / "projects/dsp_cpwg_baseline/baseline/layout.json"))
    args = ap.parse_args()
    layout = build(args.mode, args.w_mil, args.s_mil, args.g_mil, args.length,
                   args.band_mm, args.port_w_mil)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(layout, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {out}: {len(layout['shapes'])} shapes, {len(layout['ports'])} ports, "
          f"{args.length:g} mm, w={args.w_mil} mil, s={args.s_mil} mil, g={args.g_mil} mil")


if __name__ == "__main__":
    main()
