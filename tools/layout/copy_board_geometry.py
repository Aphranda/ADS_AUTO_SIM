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



def tessellate_polygon(pd, chord_mm: float = 0.005) -> list[tuple[float, float]]:
    """Expand a PolygonData (vertices + ArcData) into a dense mm point list."""
    import math as _m
    pts: list[tuple[float, float]] = []
    try:
        arcs = list(pd.arcs)
    except Exception:
        arcs = []
    if not arcs:
        return [(round(float(q[0]) * 1000, 4), round(float(q[1]) * 1000, 4))
                for q in pd.points if _m.isfinite(float(q[0])) and _m.isfinite(float(q[1]))]
    for a in arcs:
        try:
            if a.is_point:
                continue
            sx, sy = float(a.start[0]) * 1000, float(a.start[1]) * 1000
            ex, ey = float(a.end[0]) * 1000, float(a.end[1]) * 1000
            if a.is_segment:
                pts.append((round(sx, 4), round(sy, 4)))
                continue
            cx, cy = float(a.center[0]) * 1000, float(a.center[1]) * 1000
            r = float(a.radius) * 1000
            a0 = _m.atan2(sy - cy, sx - cx)
            a1 = _m.atan2(ey - cy, ex - cx)
            # disambiguate direction with the arc midpoint (start/end alone lose
            # the quadrant and can send the sweep the long way round for big pours)
            try:
                mx, my = float(a.midpoint[0]) * 1000, float(a.midpoint[1]) * 1000
                am = _m.atan2(my - cy, mx - cx)
            except Exception:
                am = None
            cand = None
            for sign in (1, -1):
                d1 = a1 - a0
                d1 = d1 + 2 * _m.pi * sign if (sign > 0 and d1 < 0) else d1
                d1 = d1 - 2 * _m.pi if (sign < 0 and d1 > 0) else d1
                if am is None:
                    cand = (d1, sign); break
                frac = ((am - a0) % (2 * _m.pi)) / (2 * _m.pi) if d1 > 0 else \
                       ((a0 - am) % (2 * _m.pi)) / (2 * _m.pi)
                sweep = abs(d1)
                if frac <= (sweep / (2 * _m.pi)) + 1e-6:
                    cand = (d1, sign); break
            if cand is None:
                d1 = a1 - a0
                if d1 <= 0:
                    d1 += 2 * _m.pi
            else:
                d1 = cand[0]
            span = abs(d1)
            n = max(2, int(_m.ceil(r * span / max(chord_mm, 1e-4))))
            for k in range(n + 1):
                ang = a0 + d1 * k / n
                pts.append((round(cx + r * _m.cos(ang), 4), round(cy + r * _m.sin(ang), 4)))
        except Exception:
            continue
    return pts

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
    ap.add_argument("--nets", default="", help="comma separated net names")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--label", default=None)
    ap.add_argument("--svg", type=Path, default=None)
    ap.add_argument("--version", default="2026.1")
    ap.add_argument("--arc-chord-mm", type=float, default=0.005,
                    help="arc tessellation chord length in mm")
    ap.add_argument("--whole-board", action="store_true",
                    help="copy every copper primitive on --layers instead of --nets")
    ap.add_argument("--layers", default="TOP,L4_ART")
    ap.add_argument("--area-tol", type=float, default=0.005,
                    help="relative area tolerance for the 1:1 check")
    args = ap.parse_args(argv)

    wanted = [n.strip() for n in (args.nets or "").split(",") if n.strip()]
    board_layers = {x.strip().upper() for x in args.layers.split(",") if x.strip()}
    edb = Edb(str(args.aedb), version=args.version)
    shapes, vias, checks = [], [], []
    ends: dict[str, list] = {}
    try:
        for prim in edb.modeler.primitives:
            net = getattr(prim, "net_name", None)
            if args.whole_board:
                if str(getattr(prim, "layer_name", "")).upper() not in board_layers:
                    continue
            elif net not in wanted:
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
            try:
                cl = list(prim.center_line) if getattr(prim, "center_line", None) is not None else []
                if len(cl) >= 2:
                    a0 = (float(cl[0][0]) * 1000.0, float(cl[0][1]) * 1000.0)
                    a1 = (float(cl[-1][0]) * 1000.0, float(cl[-1][1]) * 1000.0)
                    w_mm = None
                    try:
                        raw_w = str(prim.width).strip().lower()
                        digits = "".join(ch for ch in raw_w if ch.isdigit() or ch == ".")
                        val = float(digits)
                        w_mm = val * 0.0254 if raw_w.endswith("mil") else val
                    except Exception:
                        w_mm = None
                    ends.setdefault(net, []).append({"ends": (a0, a1), "w_mm": w_mm,
                                                     "layer": str(prim.layer_name)})
            except Exception:
                pass
            pts_mm = tessellate_polygon(pd, args.arc_chord_mm)
            pts_mm = [(x, y) for x, y in pts_mm if abs(x) < 1e4 and abs(y) < 1e4]
            pts_mm = [(x, y) for x, y in pts_mm if abs(x) < 1e4 and abs(y) < 1e4]
            if len(pts_mm) < 3:
                continue
            try:
                # reference must be the POLYGON's own area: prim.area() can differ
                # (it excludes overlaps/voids the geometry itself still contains)
                pa = pd.area
                area_edb = (float(pa()) if callable(pa) else float(pa)) * 1e6
            except Exception:
                area_edb = None
            area_calc = shoelace_mm2(pts_mm)
            hole_area = 0.0
            hole_count = 0
            try:
                for hole in (pd.holes or []):
                    hp = tessellate_polygon(hole, args.arc_chord_mm)
                    hp = [(x, y) for x, y in hp if abs(x) < 1e4 and abs(y) < 1e4]
                    if len(hp) >= 3:
                        hole_area += shoelace_mm2(hp)
                        hole_count += 1
            except Exception:
                pass
            area_calc -= hole_area
            if area_edb is not None and area_edb > 0:
                rel = abs(area_calc - area_edb) / area_edb
                checks.append({"net": net, "layer": str(prim.layer_name),
                               "holes": hole_count, "hole_area_mm2": round(hole_area, 6),
                               "area_edb_mm2": round(area_edb, 6),
                               "area_polygon_mm2": round(area_calc, 6),
                               "rel_error": round(rel, 6), "ok": rel <= args.area_tol})
            shapes.append({"kind": "polygon", "layer": str(prim.layer_name),
                           "name": f"{net}_{len(shapes)}", "net": net,
                           "points": [[x, y] for x, y in pts_mm]})

        # whole-board mode: also pull vias for every net we just copied (R70)
        if not wanted:
            nets_in_shapes = sorted({str(s.get("net", "")) for s in shapes if s.get("net")})
        else:
            nets_in_shapes = wanted
        # vias live in padstack instances, not primitives (R38)
        try:
            ps = edb.padstacks
            for net in nets_in_shapes:
                try:
                    insts = ps.get_via_instance_from_net(net) or []
                except Exception:
                    insts = []
                for inst in insts:
                    try:
                        pos = getattr(inst, "position", None)
                        if pos is None:
                            continue
                        x_mm = float(pos[0]) * 1000.0
                        y_mm = float(pos[1]) * 1000.0
                        diam = None
                        try:
                            defn = str(getattr(inst, "padstack_definition", "") or "")
                            d0 = (ps.definitions or {}).get(defn)
                            if d0 is not None:
                                hd = getattr(d0, "hole_diameter", None)
                                if hd:
                                    diam = float(hd) * 1000.0
                        except Exception:
                            diam = None
                        vias.append({"kind": "via", "layer": "pcvia1",
                                     "name": f"via_{net}_{len(vias)}",
                                     "x": round(x_mm, 4), "y": round(y_mm, 4),
                                     "diameter": round(diam, 4) if diam else 0.3,
                                     "diameter_source": "hole" if diam else "default",
                                     "net": net})
                    except Exception:
                        continue
        except Exception:
            pass

    finally:
        edb.close()

    if not shapes:
        raise SystemExit("no polygons found for the requested nets")

    ports = []
    num = 1
    import math as _m
    for net in wanted:
        cands = []
        for item in ends.get(net, []):
            a0, a1 = item["ends"]
            cands.append((a0, item["w_mm"], item["layer"]))
            cands.append((a1, item["w_mm"], item["layer"]))
        if not cands:
            continue
        # the two farthest-apart endpoints across ALL layers of this net
        best = None
        for i in range(len(cands)):
            for j in range(i + 1, len(cands)):
                d2 = (cands[i][0][0] - cands[j][0][0]) ** 2 + (cands[i][0][1] - cands[j][0][1]) ** 2
                if best is None or d2 > best[0]:
                    best = (d2, cands[i], cands[j])
        if best is None:
            continue
        side = "P" if net.endswith("+") else ("N" if net.endswith("-") else f"X{num}")
        _, c0, c1 = best
        for k, c in enumerate((c0, c1)):
            pt, w_mm, layer = c
            other = c1 if k == 0 else c0
            ang = _m.degrees(_m.atan2(other[0][1] - pt[1], other[0][0] - pt[0]))
            ports.append({"name": f"P{k + 1}_{side}", "number": num,
                          "x": round(pt[0], 4), "y": round(pt[1], 4),
                          "width": round(w_mm or 0.2, 4),
                          "layer": layer, "orientation_deg": round(ang, 2),
                          "reference": None, "kind": "port",
                          "metadata": {"net": net}})
            num += 1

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
        "ports": ports,
        "metadata": {
            "layout_id": args.label or Path(args.out).stem,
            "generator": "tools/layout/copy_board_geometry.py",
            "source": "EDB exact polygon outlines (1:1 copy)",
            "nets": wanted,
            "variant": "board_copy",
            "suppress_default_reference_ground_plane": True,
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
