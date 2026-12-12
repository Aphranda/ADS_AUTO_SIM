#!/usr/bin/env python3
"""Extract parameters for the board's real differential pairs.

Uses the EDB's own differential-pair definitions (constraint manager) instead of
guessing from net names: name-based pairing produced 4 mm "gaps" because e.g.
CL0_ON / CL0_OP are separate fan-out stubs, not a routed pair.

Output per pair: nets, layers, widths (median), length per side, mismatch,
via count, and the gap measured as the median point-to-polyline distance
between the two nets' centre lines (metres in EDB -> mil).

Usage:
    python tools/extract/extract_board_pairs.py \
        --aedb D:/Work/DSP/Data/800G_87803_1291434/800G_87803_1291434-24.1.aedb \
        --limit 10
"""
from __future__ import annotations

import argparse
import json
import math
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
        return num * 1000 if unit == "in" else (num * MIL_PER_MM if unit in ("mm", "millimeter") else num)
    except Exception:
        return None


def length_mm(prim) -> float:
    try:
        return float(prim.length) * 1000.0
    except Exception:
        return 0.0


def points_of(prim) -> list[tuple[float, float]]:
    try:
        cl = prim.center_line
        if cl is None:
            return []
        seq = list(cl)
        if seq and isinstance(seq[0], (list, tuple)) and len(seq[0]) >= 2:
            return [(float(p[0]), float(p[1])) for p in seq]
        if seq and isinstance(seq[0], (int, float)):
            flat = [float(v) for v in seq]
            return list(zip(flat[0::2], flat[1::2]))
    except Exception:
        pass
    return []


def seg_dist(p, a, b) -> float:
    (px, py), (ax, ay), (bx, by) = p, a, b
    dx, dy = bx - ax, by - ay
    if dx == 0 and dy == 0:
        return math.hypot(px - ax, py - ay)
    t = ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)
    t = max(0.0, min(1.0, t))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def gap_mil(pts_a, pts_b) -> float | None:
    if len(pts_a) < 2 or len(pts_b) < 2:
        return None
    segs = list(zip(pts_b, pts_b[1:]))
    sample = pts_a[:: max(1, len(pts_a) // 60)]
    dists = [min(seg_dist(p, s0, s1) for s0, s1 in segs) for p in sample]
    valid = [d for d in dists if 1e-7 < d < 5e-3]
    if not valid:
        return None
    return round(statistics.median(valid) * 1000.0 * MIL_PER_MM, 2)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--aedb", type=Path, required=True)
    ap.add_argument("--limit", type=int, default=0, help="only the first N pairs")
    ap.add_argument("--out", type=Path,
                    default=REPO / "projects/dsp_cpwg_baseline/evidence/diff_pairs_params.json")
    ap.add_argument("--version", default="2026.1")
    args = ap.parse_args(argv)

    from ansys.aedt.core import Edb

    edb = Edb(str(args.aedb), version=args.version)
    try:
        prims_by_net: dict[str, list] = {}
        vias_by_net: dict[str, int] = {}
        for p in edb.modeler.primitives:
            net = getattr(p, "net_name", None)
            if not net:
                continue
            if str(getattr(p, "type", "")).lower() in ("via", "bondwire"):
                vias_by_net[net] = vias_by_net.get(net, 0) + 1
            else:
                prims_by_net.setdefault(net, []).append(p)

        pairs = []
        for name, pair in edb.differential_pairs.items.items():
            if args.limit and len(pairs) >= args.limit:
                break
            try:
                p_net = pair.positive_net.name
                n_net = pair.negative_net.name
            except Exception:
                continue
            pa, pb = prims_by_net.get(p_net, []), prims_by_net.get(n_net, [])
            wa = [w for w in (width_mil(x) for x in pa) if w]
            wb = [w for w in (width_mil(x) for x in pb) if w]
            la = sum(length_mm(x) for x in pa)
            lb = sum(length_mm(x) for x in pb)
            pts_a, pts_b = [], []
            for x in pa:
                pts_a.extend(points_of(x))
            for x in pb:
                pts_b.extend(points_of(x))
            pairs.append({
                "pair_id": name, "p_net": p_net, "n_net": n_net, "status": "ok",
                "layers": sorted({x.layer_name for x in pa + pb if getattr(x, "layer_name", None)}),
                "width_mil": {"p": round(statistics.median(wa), 3) if wa else None,
                              "n": round(statistics.median(wb), 3) if wb else None},
                "length_p_mm": round(la, 2), "length_n_mm": round(lb, 2),
                "length_mismatch_mm": round(abs(la - lb), 2),
                "pitch_mil": gap_mil(pts_a, pts_b),
                "edge_gap_mil": (round(gap_mil(pts_a, pts_b) - statistics.median(wa), 2)
                                  if gap_mil(pts_a, pts_b) and wa else None),
                "segments": {"p": len(pa), "n": len(pb)},
                "vias": {"p": vias_by_net.get(p_net, 0), "n": vias_by_net.get(n_net, 0)},
            })

        payload = {"schema_version": "0.2.0", "kind": "diff_pairs_params",
                   "source_aedb": str(args.aedb), "total_pairs": len(pairs), "pairs": pairs}
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        for r in pairs[:12]:
            print(json.dumps({k: r.get(k) for k in
                              ("pair_id", "layers", "width_mil", "gap_mil", "length_p_mm",
                               "length_mismatch_mm")}, ensure_ascii=False))
        print(f"wrote {args.out} ({len(pairs)} pairs)")
    finally:
        edb.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
