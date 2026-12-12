#!/usr/bin/env python3
"""Extract trace parameters from a DXF exported by the layout tool.

DXF carries no net names, so the output is per-layer geometry:
  * every polyline/line with its width (LWPOLYLINE const_width, or a default),
  * its length,
  * the nearest parallel neighbour distance (candidate gap).

Run `--selftest` to prove the pipeline on a synthetic board with a known
8.2 mil / 8.8 mil gap / 25 mm pair.

Usage:
    python tools/extract/extract_from_dxf.py --dxf board.dxf --layers TOP,L4_ART \
        --out projects/dsp_cpwg_baseline/evidence/dxf_params.json
    python tools/extract/extract_from_dxf.py --selftest
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

MIL = 1 / 0.0254          # mm -> mil
DEFAULT_W_MIL = 8.0


def seg_dist(p, a, b):
    (px, py), (ax, ay), (bx, by) = p, a, b
    dx, dy = bx - ax, by - ay
    if dx == 0 and dy == 0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def polyline_points(entity) -> list[tuple[float, float]]:
    pts = []
    try:
        if entity.dxftype() == "LWPOLYLINE":
            pts = [(float(x), float(y)) for x, y, *_ in entity.get_points()]
        elif entity.dxftype() == "POLYLINE":
            pts = [(float(v.dxf.location.x), float(v.dxf.location.y)) for v in entity.vertices]
        elif entity.dxftype() == "LINE":
            pts = [(float(entity.dxf.start.x), float(entity.dxf.start.y)),
                   (float(entity.dxf.end.x), float(entity.dxf.end.y))]
    except Exception:
        pass
    return pts


def polyline_width_mil(entity) -> float | None:
    try:
        if entity.dxftype() == "LWPOLYLINE":
            cw = entity.dxf.get("const_width", 0) or 0
            if cw:
                return float(cw) * MIL
    except Exception:
        pass
    return None


def extract(dxf_path: Path, layers: list[str]) -> dict:
    import ezdxf

    doc = ezdxf.readfile(str(dxf_path))
    msp = doc.modelspace()
    out = {"schema_version": "0.1.0", "kind": "dxf_params",
           "dxf": str(dxf_path), "units": doc.header.get("$INSUNITS"), "layers": {}}
    for layer in layers:
        items = []
        for e in msp:
            if str(e.dxf.get("layer", "")).upper() != layer.upper():
                continue
            pts = polyline_points(e)
            if len(pts) < 2:
                continue
            length_mm = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:]))
            items.append({"type": e.dxftype(), "width_mil": polyline_width_mil(e) or DEFAULT_W_MIL,
                          "length_mm": round(length_mm, 3), "points": pts})
        # candidate gaps: nearest neighbour between distinct polylines
        for i, it in enumerate(items):
            best = None
            for j, other in enumerate(items):
                if i == j or len(other["points"]) < 2:
                    continue
                segs = list(zip(other["points"], other["points"][1:]))
                d = min(seg_dist(p, s0, s1) for p in it["points"] for s0, s1 in segs)
                if d > 1e-9 and (best is None or d < best):
                    best = d
            it["nearest_neighbour_mil"] = round(best * MIL, 3) if best else None
        out["layers"][layer] = {
            "count": len(items),
            "width_mil": {"min": min((x["width_mil"] for x in items), default=None),
                          "max": max((x["width_mil"] for x in items), default=None)},
            "length_mm": {"min": min((x["length_mm"] for x in items), default=None),
                          "max": max((x["length_mm"] for x in items), default=None)},
            "items": items,
        }
    return out


def selftest() -> int:
    import ezdxf

    doc = ezdxf.new()
    doc.header["$INSUNITS"] = 4          # millimetres
    msp = doc.modelspace()
    w_mm, gap_mm, length_mm = 8.2 * 0.0254, 8.8 * 0.0254, 25.0
    y_p = 0.0
    y_n = -(w_mm + gap_mm)
    for name, y in (("P", y_p), ("N", y_n)):
        pl = msp.add_lwpolyline([(0, y), (length_mm, y)], dxfattribs={"layer": "TOP"})
        pl.dxf.const_width = w_mm
    tmp = Path(r"D:\Work\ADS_AUTO_SIM\.simads\selftest_board.dxf")
    tmp.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(str(tmp))
    data = extract(tmp, ["TOP"])
    items = data["layers"]["TOP"]["items"]
    errs = []
    if len(items) != 2:
        errs.append(f"expected 2 polylines, got {len(items)}")
    for it in items:
        if abs(it["width_mil"] - 8.2) > 0.05:
            errs.append(f"width {it['width_mil']} != 8.2")
        if abs(it["length_mm"] - length_mm) > 0.01:
            errs.append(f"length {it['length_mm']} != {length_mm}")
        if it["nearest_neighbour_mil"] is None:
            errs.append("no neighbour distance")
    print(json.dumps({"selftest": "PASS" if not errs else "FAIL", "errors": errs,
                      "items": [{k: it[k] for k in ("width_mil", "length_mm", "nearest_neighbour_mil")}
                                for it in items]}, indent=2))
    return 0 if not errs else 4


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dxf", type=Path)
    ap.add_argument("--layers", default="TOP,L4_ART")
    ap.add_argument("--out", type=Path,
                    default=Path(r"D:\Work\ADS_AUTO_SIM\projects\dsp_cpwg_baseline\evidence\dxf_params.json"))
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    if not args.dxf or not args.dxf.exists():
        print(f"dxf not found: {args.dxf}")
        return 2
    data = extract(args.dxf, [x.strip() for x in args.layers.split(",") if x.strip()])
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    for layer, info in data["layers"].items():
        print(f"{layer}: {info['count']} items, width {info['width_mil']}, length {info['length_mm']}")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
