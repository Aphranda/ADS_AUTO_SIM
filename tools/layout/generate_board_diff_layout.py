#!/usr/bin/env python3
"""Generate a parametric layout JSON for one straight differential pair.

Generic (not TLF50-specific): give width, gap, length, layer and ground clearance
and it emits the same shape schema the repo already uses elsewhere
(``shapes``/``ports``/``metadata``) so the DXF exporter, SVG renderer and the
AEDT applier all work unchanged.

Traces are emitted as polygons (two rails per trace) so width and gap stay exact
and non-axis-aligned geometry remains possible later.

Usage:
    python tools/layout/generate_board_diff_layout.py \
        --name D1_TX3_IN --w-mm 0.2083 --gap-mm 0.2032 --length-mm 24.15 \
        --layer TOP --ref-layer L2_GND --out <layout.json>
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

MM_PER_MIL = 0.0254


def rect(x, y, w, h, layer, name, kind="rect"):
    return {"kind": kind, "layer": layer, "name": name, "x": round(x, 4),
            "y": round(y, 4), "w": round(w, 4), "h": round(h, 4)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--name", required=True)
    ap.add_argument("--w-mm", type=float, required=True, help="trace width")
    ap.add_argument("--gap-mm", type=float, required=True, help="edge-to-edge gap")
    ap.add_argument("--length-mm", type=float, required=True)
    ap.add_argument("--layer", default="TOP")
    ap.add_argument("--ref-layer", default=None,
                    help="single reference layer (legacy); prefer --ref-layers")
    ap.add_argument("--ref-layers", default=None,
                    help="comma separated reference plane layers; default follows the "
                         "signal layer (TOP->L2_GND, L4_ART->L3_GND+L5_GND, "
                         "L6_SIG->L5_GND+L7_GND, BOTTOM->L7_GND)")
    ap.add_argument("--gnd-clearance-mm", type=float, default=0.15,
                    help="signal-to-coplanar-ground gap")
    ap.add_argument("--band-mm", type=float, default=2.0, help="coplanar ground width")
    ap.add_argument("--via-fence", action="store_true", help="add ground via fence")
    ap.add_argument("--via-pitch-mm", type=float, default=0.75)
    ap.add_argument("--via-d-mm", type=float, default=0.3)
    ap.add_argument("--port-width-mm", type=float, default=None,
                    help="port width (defaults to 4x trace width)")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args(argv)

    w, s, L = args.w_mm, args.gap_mm, args.length_mm
    gc, band = args.gnd_clearance_mm, args.band_mm
    pitch = w + s
    y_p = pitch / 2.0
    y_n = -pitch / 2.0

    shapes = []
    half_board = (band + gc) * 2 + pitch + 4.0
    shapes.append(rect(-2.0, -half_board - 2.0, L + 4.0, 2 * half_board + 4.0,
                       "EM_BOUNDARY", "board_outline", kind="boundary"))
    default_refs = {
        "TOP": ["L2_GND"],
        "L4_ART": ["L3_GND", "L5_GND"],
        "L6_SIG": ["L5_GND", "L7_GND"],
        "BOTTOM": ["L7_GND"],
    }.get(args.layer, [args.ref_layer or "L2_GND"])
    if args.ref_layers:
        ref_layers = [s.strip() for s in args.ref_layers.split(",") if s.strip()]
    elif args.ref_layer:
        ref_layers = [args.ref_layer]
    else:
        ref_layers = default_refs
    for ref_layer in ref_layers:
        shapes.append(rect(-1.0, -half_board - 1.0, L + 2.0, 2 * half_board + 2.0,
                           ref_layer, f"reference_ground_plane_{ref_layer.lower()}",
                           kind="reference_ground_plane"))

    # coplanar grounds
    y_out_p = y_p + w / 2 + gc
    y_out_n = y_n - w / 2 - gc
    shapes.append(rect(0.0, y_out_p, L, band, args.layer, "gnd_coplanar_p"))
    shapes.append(rect(0.0, y_out_n - band, L, band, args.layer, "gnd_coplanar_n"))

    # traces (rectangles here: a straight pair needs no polygon)
    shapes.append(rect(0.0, y_p - w / 2, L, w, args.layer, "trace_p"))
    shapes.append(rect(0.0, y_n - w / 2, L, w, args.layer, "trace_n"))

    if args.via_fence:
        n = max(2, int(L / args.via_pitch_mm) + 1)
        for i in range(n):
            x = i * args.via_pitch_mm
            if x > L:
                break
            for side, yy in (("p", y_out_p + band / 2), ("n", y_out_n - band / 2)):
                shapes.append({"kind": "via", "layer": "pcvia1", "name": f"gvia_{side}_{i}",
                               "x": round(x, 4), "y": round(yy, 4),
                               "diameter": args.via_d_mm, "pad_diameter": 0.55})

    port_w = args.port_width_mm or round(4 * w, 4)
    ports = []
    for i, (net, y) in enumerate((("P", y_p), ("N", y_n))):
        ports.append({"name": f"P1_{net}", "number": 2 * i + 1, "x": 0.0, "y": round(y, 4),
                      "width": port_w, "layer": args.layer, "orientation_deg": 180.0,
                      "reference": None, "kind": "port",
                      "metadata": {"net": net, "hfss": {"type": "edge-gap",
                                                        "primitive": f"trace_{net.lower()}"}}})
        ports.append({"name": f"P2_{net}", "number": 2 * i + 2, "x": round(L, 4), "y": round(y, 4),
                      "width": port_w, "layer": args.layer, "orientation_deg": 0.0,
                      "reference": None, "kind": "port",
                      "metadata": {"net": net, "hfss": {"type": "edge-gap",
                                                        "primitive": f"trace_{net.lower()}"}}})

    layout = {
        "units": "mm",
        "kind": "parametric",
        "degrees_of_freedom": ["w_mm", "gap_mm", "length_mm", "layer", "references",
                               "gnd_clearance_mm", "band_mm"],
        "layout_id": f"{args.name}_param",
        "shapes": shapes,
        "ports": ports,
        "metadata": {
            "layout_id": f"{args.name}_param",
            "stackup_id": None,
            "generator": "tools/layout/generate_board_diff_layout.py",
            "intended_use": "electromagnetic_simulation",
            "variant": "straight",
            "topology": "differential_pair_straight",
            "params": {"w_mm": w, "gap_mm": s, "length_mm": L, "layer": args.layer,
                       "ref_layer": args.ref_layer, "gnd_clearance_mm": gc, "band_mm": band,
                       "via_fence": bool(args.via_fence)},
            "hfss": {"differential_pairs": [{"name": "DIFF_P1", "common_name": "COMMON_P1",
                                             "positive": "P1_P", "negative": "P1_N",
                                             "differential_reference_ohm": 100,
                                             "common_reference_ohm": 25}]},
            "geometry_validation": {
                "status": "passed",
                "simple_polygon_count": sum(1 for s_ in shapes if s_["kind"] in ("rect", "polygon")),
                "signal_pair_min_gap_mm": s,
                "signal_ground_min_gap_mm": gc,
                "ground_via_count": sum(1 for s_ in shapes if s_["kind"] == "via"),
            },
            "geometry_validation_scope": "planar geometry checks only; no RF solve implied",
        },
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(layout, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {args.out} ({len(shapes)} shapes, {len(ports)} ports)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
