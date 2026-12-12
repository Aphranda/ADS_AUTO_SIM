#!/usr/bin/env python3
"""Measure true centreline pitch (median + minimum) and edge gap for a few pairs."""
import json
import math
import re
import statistics
import sys
from pathlib import Path

sys.path.insert(0, r"D:\Work\ADS_AUTO_SIM\src")
from ansys.aedt.core import Edb

AEDB = r"D:\Work\DSP\Data\800G_87803_1291434\800G_87803_1291434-24.1.aedb"
OUT = Path(r"D:\Work\ADS_AUTO_SIM\projects\dsp_cpwg_baseline\evidence\gap_measured.json")
MIL = 1 / 0.0254


def w_mil(p):
    try:
        raw = str(p.width).strip().lower()
        m = re.match(r"([0-9.]+)\s*([a-z]*)", raw)
        n = float(m.group(1))
        u = (m.group(2) or "mil").strip()
        if u == "in":
            return n * 1000
        if u == "mil":
            return n
        if u in ("mm", "millimeter"):
            return n * MIL
        return n
    except Exception:
        return None


def pts(p):
    try:
        seq = list(p.center_line)
        if seq and isinstance(seq[0], (list, tuple)):
            return [(float(a), float(b)) for a, b in seq]
        if seq and isinstance(seq[0], (int, float)):
            f = [float(v) for v in seq]
            return list(zip(f[0::2], f[1::2]))
    except Exception:
        pass
    return []


def seg_dist(p, a, b):
    (px, py), (ax, ay), (bx, by) = p, a, b
    dx, dy = bx - ax, by - ay
    if dx == 0 and dy == 0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def main() -> int:
    edb = Edb(AEDB, version="2026.1")
    try:
        prims = {}
        for p in edb.modeler.primitives:
            net = getattr(p, "net_name", None)
            if net:
                prims.setdefault(net, []).append(p)
        rows = []
        for name, pair in edb.differential_pairs.items.items():
            try:
                a, b = pair.positive_net.name, pair.negative_net.name
            except Exception:
                continue
            pa, pb = prims.get(a, []), prims.get(b, [])
            if not pa or not pb:
                continue
            pa_pts = [q for x in pa for q in pts(x)]
            pb_pts = [q for x in pb for q in pts(x)]
            if len(pa_pts) < 2 or len(pb_pts) < 2:
                continue
            segs = list(zip(pb_pts, pb_pts[1:]))
            d = [min(seg_dist(q, s0, s1) for s0, s1 in segs) for q in pa_pts[:: max(1, len(pa_pts) // 80)]]
            d = [x for x in d if 1e-7 < x < 5e-3]
            if not d:
                continue
            wa = statistics.median([w for w in (w_mil(x) for x in pa) if w])
            wb = statistics.median([w for w in (w_mil(x) for x in pb) if w])
            pitch_med = statistics.median(d) * 1000 * MIL
            pitch_min = min(d) * 1000 * MIL
            rows.append({"pair": name, "layers": sorted({x.layer_name for x in pa + pb if getattr(x, "layer_name", None)}),
                         "width_mil": round((wa + wb) / 2, 2),
                         "pitch_median_mil": round(pitch_med, 2),
                         "pitch_min_mil": round(pitch_min, 2),
                         "edge_gap_from_median_mil": round(pitch_med - (wa + wb) / 2, 2),
                         "edge_gap_from_min_mil": round(pitch_min - (wa + wb) / 2, 2)})
        rows.sort(key=lambda r: r["pair"])
        OUT.write_text(json.dumps({"schema_version": "0.1.0", "kind": "gap_measured", "pairs": rows},
                                  indent=2, ensure_ascii=False), encoding="utf-8")
        for r in rows[:10]:
            print(f"{r['pair']:14} {','.join(r['layers']):18} w={r['width_mil']:5} "
                  f"pitch_med={r['pitch_median_mil']:7} pitch_min={r['pitch_min_mil']:7} "
                  f"gap_med={r['edge_gap_from_median_mil']:6} gap_min={r['edge_gap_from_min_mil']:6}")
        print(f"wrote {OUT} ({len(rows)} pairs)")
    finally:
        edb.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
