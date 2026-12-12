#!/usr/bin/env python3
"""Extract per-pair geometry parameters from a board .aedb.

Produces the JSON that drives the parametric model:

    {pair_id, p_net, n_net, layers, width_mil[], gap_mil, length_mm,
     segments, vias, source}

Method (all read-only):
  * primitives are read from the EDB; width comes from ``primitive.width``;
  * length is ``area / width`` (works without center-line access, which the
    gRPC bridge does not expose reliably);
  * gap is the median distance between the two nets' centre lines when the
    points are available, otherwise ``null`` and flagged;
  * vias are counted per net from via primitives.

Usage:
    python tools/extract/extract_diff_pairs.py --aedb <board.aedb> \
        --pairs "CL0,CL1,CL2" --out projects/dsp_cpwg_baseline/evidence/diff_pairs_params.json
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MIL_PER_MM = 1 / 0.0254


def width_mil(prim) -> float | None:
    try:
        raw = str(prim.width)
        num = float(re.sub(r"[^0-9.]", "", raw.split()[0]))
        unit = raw.split()[-1].lower()
        if unit == "in":
            return num * 1000
        if unit in ("mm", "millimeter"):
            return num * MIL_PER_MM
        return num
    except Exception:
        return None


def length_mm(prim, w_mil: float | None) -> float:
    """EDB stores geometry in metres; prefer the primitive's own length."""
    try:
        length = float(getattr(prim, "length"))
        if length > 0:
            return length * 1000.0
    except Exception:
        pass
    try:
        area_m2 = float(prim.area()) if callable(prim.area) else float(prim.area)
    except Exception:
        return 0.0
    if not w_mil:
        return 0.0
    w_m = w_mil * 0.0254e-3
    return area_m2 / w_m * 1000.0


def points_of(prim):
    for attr in ("center_line", "points", "polygon_data"):
        try:
            val = getattr(prim, attr)
            pts = val() if callable(val) else val
            if not pts:
                continue
            seq = list(pts)
            if seq and hasattr(seq[0], "x"):
                return [(float(p.x), float(p.y)) for p in seq]
            if seq and isinstance(seq[0], (list, tuple)) and len(seq[0]) >= 2:
                return [(float(p[0]), float(p[1])) for p in seq]
            if seq and isinstance(seq[0], (int, float)):
                flat = [float(v) for v in seq]
                return list(zip(flat[0::2], flat[1::2]))
        except Exception:
            continue
    return []


def _seg_dist(p, a, b) -> float:
    import math as _m

    (px, py), (ax, ay), (bx, by) = p, a, b
    dx, dy = bx - ax, by - ay
    if dx == 0 and dy == 0:
        return _m.hypot(px - ax, py - ay)
    t = ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)
    t = max(0.0, min(1.0, t))
    return _m.hypot(px - (ax + t * dx), py - (ay + t * dy))


def median_gap(pts_a, pts_b) -> float | None:
    """Median point-to-polyline distance between the two traces, in metres."""
    if len(pts_a) < 2 or len(pts_b) < 2:
        return None
    segs_b = list(zip(pts_b, pts_b[1:]))
    a = pts_a[:: max(1, len(pts_a) // 40)]
    dists = [min(_seg_dist(p, s0, s1) for s0, s1 in segs_b) for p in a]
    valid = [d for d in dists if 0.0 < d < 0.01]      # ignore self-hits / far points
    return statistics.median(valid) if valid else None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--aedb", type=Path, required=True)
    ap.add_argument("--pairs", default="CL0,CL1,CL2,CL3,CL4,CL5,CL6,CL7")
    ap.add_argument("--out", type=Path,
                    default=REPO / "projects/dsp_cpwg_baseline/evidence/diff_pairs_params.json")
    ap.add_argument("--version", default="2026.1")
    args = ap.parse_args(argv)

    if not args.aedb.exists():
        print(f"aedb not found: {args.aedb}", file=sys.stderr)
        return 2
    from ansys.aedt.core import Edb

    edb = Edb(str(args.aedb), version=args.version)
    prims = list(edb.modeler.primitives)
    by_net: dict[str, list] = {}
    vias: dict[str, int] = {}
    for p in prims:
        net = getattr(p, "net_name", None)
        if not net:
            continue
        is_via = False
        for attr in ("is_via", "is_via_primitive"):
            try:
                is_via = is_via or bool(getattr(p, attr))
            except Exception:
                pass
        if is_via or str(getattr(p, "type", "")).lower() in ("via", "bondwire"):
            vias[net] = vias.get(net, 0) + 1
            continue
        by_net.setdefault(net, []).append(p)

    pairs = []
    for name in [x.strip() for x in args.pairs.split(",") if x.strip()]:
        p_net, n_net = f"{name}_ON", f"{name}_OP"
        alternates = [(p_net, n_net), (f"{name}_IN", f"{name}_IP")]
        found = None
        for a, b in alternates:
            if a in by_net and b in by_net:
                found = (a, b)
                break
        if not found:
            pairs.append({"pair_id": name, "status": "missing", "candidates": list(by_net)})
            continue
        a, b = found
        pa, pb = by_net[a], by_net[b]
        wa = [w for w in (width_mil(x) for x in pa) if w]
        wb = [w for w in (width_mil(x) for x in pb) if w]
        la = sum(length_mm(x, width_mil(x)) for x in pa)
        lb = sum(length_mm(x, width_mil(x)) for x in pb)
        pts_a, pts_b = [], []
        for x in pa:
            pts_a.extend(points_of(x))
        for x in pb:
            pts_b.extend(points_of(x))
        pairs.append({
            "pair_id": name,
            "p_net": a, "n_net": b,
            "status": "ok",
            "layers": sorted({x.layer_name for x in pa + pb if getattr(x, "layer_name", None)}),
            "width_mil": {"p": round(statistics.median(wa), 3) if wa else None,
                          "n": round(statistics.median(wb), 3) if wb else None},
            "length_p_mm": round(la, 2), "length_n_mm": round(lb, 2),
            "length_mismatch_mm": round(abs(la - lb), 2),
            "gap_mil": (round(median_gap(pts_a, pts_b) * 1000.0 * MIL_PER_MM, 2)
                        if median_gap(pts_a, pts_b) else None),
            "segments": {"p": len(pa), "n": len(pb)},
            "vias": {"p": vias.get(a, 0), "n": vias.get(b, 0)},
        })

    payload = {"schema_version": "0.1.0", "kind": "diff_pairs_params",
               "source_aedb": str(args.aedb), "pairs": pairs}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    for p in pairs:
        print(json.dumps({k: p.get(k) for k in
                          ("pair_id", "status", "layers", "width_mil", "gap_mil", "length_p_mm")},
                         ensure_ascii=False))
    print(f"wrote {args.out}")
    edb.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
