#!/usr/bin/env python3
"""Extract the complete REAL parameters of one lane, in the form the parametric
builder consumes: width / gap / pitch / length, connector pads, vias, and the
routed path (segment lengths + headings, i.e. the bend points).

Source of truth is the 1:1 board copy (`layout/lane_goldens/<LANE>_golden_layout.json`)
written by tools/layout/copy_board_geometry.py: it carries the EDB polygon
outlines, the pad polygons, the four connector vias and the port positions with
their orientations.

Path reconstruction: each port carries an orientation. Two collinear headings
(differing by 180 deg) mean a straight run; otherwise the bend point is the
intersection of the two port rays, and the path is emitted as
`[[length_mm, heading_deg], ...]` - exactly the `--segments` syntax that
tools/hfss/run_param_pair.py already accepts.

Usage:
    python tools/extract/extract_lane_params.py --lane TX1_HTX1 --out evidence/lane_TX1_params.json
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

REPO = Path(r"D:\Work\ADS_AUTO_SIM")
LANES = REPO / "projects/dsp_cpwg_baseline/layout/lane_goldens"


def polyline_length(pts: list[list[float]]) -> float:
    return sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))


def bbox(pts):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return [min(xs), min(ys), max(xs), max(ys)]


def ray_intersection(p1, a1, p2, a2):
    """Intersection of two rays (deg, CCW from +x); None when parallel."""
    d1 = (math.cos(math.radians(a1)), math.sin(math.radians(a1)))
    d2 = (math.cos(math.radians(a2)), math.sin(math.radians(a2)))
    den = d1[0] * d2[1] - d1[1] * d2[0]
    if abs(den) < 1e-9:
        return None
    t = ((p2[0] - p1[0]) * d2[1] - (p2[1] - p1[1]) * d2[0]) / den
    return [p1[0] + t * d1[0], p1[1] + t * d1[1]]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lane", default="TX1_HTX1")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args(argv)

    data = json.loads((LANES / f"{args.lane}_golden_layout.json").read_text(encoding="utf-8"))
    shapes = data["shapes"]
    ports = data.get("ports") or []
    meta = data.get("metadata") or {}

    pair = {}
    for net in sorted({s.get("net") for s in shapes if s.get("net")}):
        poly = [s for s in shapes if s.get("kind") == "polygon" and s.get("net") == net]
        via = [s for s in shapes if s.get("kind") == "via" and s.get("net") == net]
        trace = max(poly, key=lambda s: len(s.get("points") or [])) if poly else None
        pad = min(poly, key=lambda s: len(s.get("points") or [])) if len(poly) > 1 else None
        plist = [p for p in ports if (p.get("metadata") or {}).get("net") == net]
        entry = {
            "net": net,
            "layers": sorted({s.get("layer") for s in poly}),
            "length_mm": round(polyline_length(trace["points"]), 3) if trace and trace.get("points") else None,
            "trace_layer": trace.get("layer") if trace else None,
            "trace_bbox_mm": [round(v, 4) for v in bbox(trace["points"])] if trace and trace.get("points") else None,
            "pad_bbox_mm": [round(v, 4) for v in bbox(pad["points"])] if pad and pad.get("points") else None,
            "pad_size_mm": [round(bbox(pad["points"])[2] - bbox(pad["points"])[0], 4),
                            round(bbox(pad["points"])[3] - bbox(pad["points"])[1], 4)]
                           if pad and pad.get("points") else None,
            "vias": [{"x": v.get("x"), "y": v.get("y"), "diameter_mm": v.get("diameter")} for v in via],
            "ports": [{"name": p.get("name"), "x": p.get("x"), "y": p.get("y"),
                       "width_mm": p.get("width"), "orientation_deg": p.get("orientation_deg")}
                      for p in plist],
        }
        # path: one segment if the two end headings are collinear, else two segments
        if len(plist) == 2:
            a, b = plist
            h1, h2 = float(a.get("orientation_deg", 0.0)), float(b.get("orientation_deg", 0.0))
            p1, p2 = [a["x"], a["y"]], [b["x"], b["y"]]
            delta = abs((h1 - h2) % 360.0)
            if abs(delta - 180.0) < 0.5:
                heading = h1 % 180.0
                entry["path_segments"] = [[round(math.dist(p1, p2), 3), round(heading, 2)]]
                entry["bend_points"] = []
            else:
                bend = ray_intersection(p1, h1, p2, h2 + 180.0)
                if bend is None:
                    entry["path_segments"] = [[round(math.dist(p1, p2), 3), round(h1, 2)]]
                    entry["bend_points"] = []
                else:
                    entry["path_segments"] = [
                        [round(math.dist(p1, bend), 3), round(h1 % 360.0, 2)],
                        [round(math.dist(bend, p2), 3), round((h2 + 180.0) % 360.0, 2)],
                    ]
                    entry["bend_points"] = [[round(bend[0], 4), round(bend[1], 4)]]
        pair[net] = entry

    widths = [p.get("width") for p in ports if p.get("width")]
    out = {
        "schema_version": "0.1.0",
        "kind": "lane_real_params",
        "lane": args.lane,
        "source": str((LANES / f"{args.lane}_golden_layout.json").relative_to(REPO)),
        "generator": meta.get("generator"),
        "variant": meta.get("variant"),
        "width_mm": round(max(widths), 6) if widths else None,
        "geometry_validation": meta.get("geometry_validation", {}).get("status"),
        "nets": pair,
        "notes": "路径由两个端口的位置+朝向重建；朝向相差 180° 视为直线，否则取两条射线的交点作为拐点。"
                 "连接器段 = 每个 net 的 pad_bbox + vias（TOP 焊盘 + 4 个连接器过孔）。",
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"lane": args.lane, "nets": list(pair),
                      "width_mm": out["width_mm"],
                      "segments": {k: v.get("path_segments") for k, v in pair.items()},
                      "vias": {k: len(v["vias"]) for k, v in pair.items()}},
                     indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
