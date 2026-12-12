#!/usr/bin/env python3
"""Copy board geometry 1:1 into the repo layout schema.

Instead of rebuilding traces from centre lines (an approximation), this dumps the
EXACT polygon outline of every copper primitive of the selected nets, plus every
via, and verifies fidelity by recomputing each polygon's area and comparing it
with the area reported by EDB.

Usage:
    python tools/layout/copy_board_geometry.py \
        --aedb "D:/Work/DSP/Data/800G_87803_1291434/800G_87803_1291434-24.1.aedb" \
        --nets "D1_TX1_IN-,D1_TX1_IN+" --out <layout.json> [--svg <path>]
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def shoelace_mm2(pts: list[tuple[float, float]]) -> float:
    a = 0.0
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        a += x1 * y2 - x2 * y1
    return abs(a) / 2.0


def main(argv=None) -> int:
    from ansys.aedt.core import Edb

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--aedb", type=Path, required=True)
    ap.add_argument("--nets", required=True, help="comma separated net names")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--label", default=None)
    ap.add_argument("--svg", type=Path, default=None)
    ap.add_argument("--version", default="2026.1")
    ap.add_argument("--area-tol", type=float, default=0.005,
                    help="relative area tolerance for the 1:1 check")
    args = ap.parse_args(argv)

    wanted = [n.strip() for n in args.nets.split(",") if n.strip()]
    edb = Edb(str(args.aedb), version=args.version)
    shapes, vias, checks = [], [], []
    try:
        for prim in edb.modeler.primitives:
            net = getattr(prim, "net_name", None)
            if net not in wanted:
                continue
            kind = type(prim).__name__
            if kind.lower() == "via":
                try:
                    vias.append({"kind": "via", "layer": "pcvia1",
                                 "name": f"via_{net}_{len(vias)}",
                                 "x": round(float(prim.x) * 1000, 4),
                                 "y": round(float(prim.y) * 1000, 4),
                                 "diameter": round(float(prim.diameter) * 1000, 4),
                                 "pad_diameter": None, "net": net})
                except Exception:
                    pass
                continue
            pd = getattr(prim, "polygon_data", None)
            if pd is None:
                continue
            pts_m = [(float(q[0]), float(q[1])) for q in pd.points]
            pts_m = [(x, y) for x, y in pts_m if math.isfinite(x) and math.isfinite(y)]
            pts_mm = [(round(x * 1000, 4), round(y * 1000, 4)) for x, y in pts_m]
            pts_mm = [(x, y) for x, y in pts_mm if abs(x) < 1e4 and abs(y) < 1e4]
            if len(pts_mm) < 3:
                continue
            try:
                area_edb = float(prim.area()) if callable(prim.area) else float(prim.area)
                area_edb *= 1e6          # m^2 -> mm^2
            except Exception:
                area_edb = None
            area_calc = shoelace_mm2(pts_mm)
            if area_edb is not None and area_edb > 0:
                rel = abs(area_calc - area_edb) / area_edb
                checks.append({"net": net, "layer": str(prim.layer_name),
                               "area_edb_mm2": round(area_edb, 6),
                               "area_polygon_mm2": round(area_calc, 6),
                               "rel_error": round(rel, 6), "ok": rel <= args.area_tol})
            shapes.append({"kind": "polygon", "layer": str(prim.layer_name),
                           "name": f"{net}_{len(shapes)}", "net": net,
                           "points": [[x, y] for x, y in pts_mm]})
    finally:
        edb.close()

    if not shapes:
        raise SystemExit("no polygons found for the requested nets")

    xs = [p[0] for s in shapes for p in s["points"]]
    ys = [p[1] for s in shapes for p in s["points"]]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    shapes.insert(0, {"kind": "boundary", "layer": "EM_BOUNDARY", "name": "board_outline",
                      "x": round(x0 - 2, 3), "y": round(y0 - 2, 3),
                      "w": round(x1 - x0 + 4, 3), "h": round(y1 - y0 + 4, 3)})

    ok_all = all(c["ok"] for c in checks) if checks else False
    layout = {
        "units": "mm",
        "layout_id": args.label or Path(args.out).stem,
        "shapes": shapes + vias,
        "ports": [],
        "metadata": {
            "layout_id": args.label or Path(args.out).stem,
            "generator": "tools/layout/copy_board_geometry.py",
            "source": "EDB exact polygon outlines (1:1 copy)",
            "nets": wanted,
            "variant": "board_copy",
            "topology": "differential_pair_board_copy",
            "geometry_validation": {
                "status": "passed" if ok_all else "failed",
                "polygon_count": len(shapes) - 1,
                "via_count": len(vias),
                "area_tolerance": args.area_tol,
                "area_checks": checks,
            },
        },
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(layout, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {args.out}: {len(shapes) - 1} polygons, {len(vias)} vias, "
          f"1:1 area check {'PASS' if ok_all else 'FAIL'} ({len(checks)} polys)")

    if args.svg:
        import subprocess
        import sys

        subprocess.run([sys.executable, str(REPO / "tools/layout/render_layout_svg.py"),
                        "--layout", str(args.out), "--out", str(args.svg)], check=False)
    return 0 if ok_all else 4


if __name__ == "__main__":
    raise SystemExit(main())
