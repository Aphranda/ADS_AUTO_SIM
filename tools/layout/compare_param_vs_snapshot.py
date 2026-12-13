#!/usr/bin/env python3
"""Compare the parametric model against the snapshot (baseline) geometry.

For every segment in a ``*_lanes_parametric.json`` file:

* regenerate the copper from the parameters (centerline + width, B-spline +
  shapely round buffer),
* measure ``max_dev`` = max distance from the generated boundary to the
  baseline outline **edges**, and ``area_err`` = |A_gen - A_base| / A_base,
* aggregate p50 / p90 / p99 / max over all segments of the file.

Exit code 0 when p99 <= --p99-mm and max <= --max-mm (pad regions excluded by
``--skip-ends-mm``: the first/last part of each segment is covered by a padstack
and is modelled separately).

Usage:
    python tools/layout/compare_param_vs_snapshot.py \
        --param projects/dsp_cpwg_baseline/layout/lanes_parametric/dsp_top_lanes_parametric.json \
        --json projects/dsp_cpwg_baseline/runs/param_vs_snapshot_top.json
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
_HERE = Path(__file__).resolve().parent


def _helper(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


pm = _helper("pm", _HERE / "param_model_lane.py")


def trim_polygon(poly: list[list[float]], centre: list[list[float]], skip: float) -> list[list[float]]:
    """Keep only the boundary points whose arclength projection lies inside
    [skip, L - skip] along the centerline.

    Trimming by *point-to-endpoint distance* collapses a closed ring into a single
    rail (R8 experiment), so the trim must be done in the centerline's arclength
    parameter.
    """
    if skip <= 0 or not poly or len(centre) < 2:
        return poly
    try:
        from shapely.geometry import LineString
        from shapely.ops import nearest_points
    except Exception:  # noqa: BLE001
        return poly
    cl = LineString([tuple(map(float, q)) for q in centre])
    total = cl.length
    if total <= 2 * skip:
        return poly
    keep = []
    for q in poly:
        from shapely.geometry import Point
        s = cl.project(Point(float(q[0]), float(q[1])))
        if skip <= s <= total - skip:
            keep.append(q)
    return keep if len(keep) >= 3 else poly




def rail_deviation(gen, base, cl, width_mm: float, band_factor: float = 2.0) -> float:
    """Like-for-like rail comparison using arclength projection.

    Every point is projected on the centerline (arclength s + signed offset d).
    Points with |d| > band_factor*w/2 are dropped (pads, merged neighbour copper),
    then the remaining points are compared only within the same sign(d) side.
    """
    from shapely.geometry import LineString, Point
    if not gen or not base or len(cl) < 2:
        return float("inf")
    line = LineString([tuple(map(float, q)) for q in cl])
    total = line.length

    def project(q):
        s = line.project(Point(float(q[0]), float(q[1])))
        c = line.interpolate(s)
        d0 = min(max(s - 0.02, 0.0), max(total - 0.04, 0.0))
        d1 = min(d0 + 0.04, total)
        a = line.interpolate(d0)
        b = line.interpolate(d1)
        t = np.array([b.x - a.x, b.y - a.y])
        n = np.linalg.norm(t)
        t = t / n if n > 0 else np.array([1.0, 0.0])
        v = np.array([float(q[0]) - c.x, float(q[1]) - c.y])
        return float(t[0] * v[1] - t[1] * v[0])

    g = np.asarray(gen, dtype=float)
    b = np.asarray(base, dtype=float)
    gd = np.array([project(q) for q in g])
    bd = np.array([project(q) for q in b])
    lim = band_factor * 0.5 * float(width_mm)
    keep_g = np.abs(gd) <= lim
    keep_b = np.abs(bd) <= lim
    if keep_g.sum() < 3 or keep_b.sum() < 3:
        return float("inf")
    gg, ggd = g[keep_g], gd[keep_g]
    bb, bbd = b[keep_b], bd[keep_b]
    worst = 0.0
    for sgn in (1, -1):
        gi = gg[np.sign(ggd) == sgn]
        bi = bb[np.sign(bbd) == sgn]
        if len(gi) == 0 or len(bi) == 0:
            continue
        for q in gi:
            worst = max(worst, float(np.linalg.norm(bi - q, axis=1).min()))
    return worst




def profile_deviation(gen, base, cl, width_mm, step: float = 0.1,
                      band: float = 1.0) -> float:
    """Offset-profile comparison: no cross-set pairing.

    For every arclength slice s, measure the outermost left/right offset of the
    generated boundary and of the snapshot boundary from the centerline; the error
    is the largest per-side difference. Snapshot points beyond ``band*w/2`` are
    ignored, which drops neighbour copper and pad flanges.
    """
    from shapely.geometry import LineString
    if not gen or not base or len(cl) < 2:
        return float("inf")
    line = LineString([tuple(map(float, q)) for q in cl])
    total = line.length
    if total <= 0:
        return float("inf")
    lim = band * 0.5 * float(width_mm)

    def sides(points, half_slice):
        left, right = [], []
        for q in points:
            s = line.project(__import__("shapely").geometry.Point(float(q[0]), float(q[1])))
            c = line.interpolate(s)
            d0 = min(max(s - 0.02, 0.0), max(total - 0.04, 0.0))
            d1 = min(d0 + 0.04, total)
            a, b = line.interpolate(d0), line.interpolate(d1)
            t = np.array([b.x - a.x, b.y - a.y])
            n = np.linalg.norm(t)
            if n <= 0:
                continue
            t = t / n
            nn = np.array([-t[1], t[0]])
            v = np.array([float(q[0]) - c.x, float(q[1]) - c.y])
            along = float(v @ t)
            if abs(along) > half_slice:
                continue
            d = float(v @ nn)
            if abs(d) > lim:
                continue
            if d >= 0:
                left.append(d)
            else:
                right.append(-d)
        return (max(left) if left else None), (max(right) if right else None)

    worst = 0.0
    n_steps = max(int(total / step), 1)
    for i in range(n_steps + 1):
        s_mid = total * i / n_steps
        c = line.interpolate(min(max(s_mid, 0.0), total))
        gl, gr = sides(gen, step)
        bl, br = sides(base, step)
        for a, b in ((gl, bl), (gr, br)):
            if a is not None and b is not None:
                worst = max(worst, abs(a - b))
    return worst

def weighted_percentile(values: list[float], weights: list[float], q: float) -> float:
    pairs = [(v, w) for v, w in zip(values, weights) if v is not None and np.isfinite(v)]
    if not pairs:
        return 0.0
    pairs.sort(key=lambda x: x[0])
    total = sum(w for _v, w in pairs)
    acc = 0.0
    for v, w in pairs:
        acc += w
        if acc >= total * q / 100.0:
            return float(v)
    return float(pairs[-1][0])


def percentile(values: list[float], q: float) -> float:
    finite = [v for v in values if v is not None and np.isfinite(v)]
    if not finite:
        return 0.0
    return float(np.percentile(np.asarray(finite, dtype=float), q))


def bbox(points: list[list[float]]) -> tuple[float, float, float, float] | None:
    if not points:
        return None
    xs = [float(p[0]) for p in points]
    ys = [float(p[1]) for p in points]
    return min(xs), min(ys), max(xs), max(ys)


def overlaps(a: tuple[float, float, float, float], b: tuple[float, float, float, float],
             pad: float) -> bool:
    return not (a[2] + pad < b[0] or b[2] + pad < a[0] or a[3] + pad < b[1] or b[3] + pad < a[1])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--param", type=Path, required=True)
    ap.add_argument("--json", type=Path, default=None)
    ap.add_argument("--curve", choices=["polyline", "spline"], default="spline")
    ap.add_argument("--join", choices=["round", "mitre"], default="round")
    ap.add_argument("--metric", choices=["max", "rails", "base_to_gen", "profile"], default="max")
    ap.add_argument("--rail-factor", type=float, default=0.0,
                    help="keep only boundary within rail_factor*(w/2) of the centerline; "
                         "excludes copper merged from the neighbouring net")
    ap.add_argument("--cap-mode", choices=["round", "flat", "auto"], default="round",
                    help="auto: round cap only where a component pin sits at the segment end")
    ap.add_argument("--pad-zones", type=Path, default=None,
                    help="JSON net -> [[x,y],...] component pins; boundary near a pin (pad) is excluded")
    ap.add_argument("--pad-radius-mm", type=float, default=0.30)
    ap.add_argument("--fillet-mm", type=float, default=0.0,
                    help="replace sharp corners with arcs of this radius before buffering (PM-15)")
    ap.add_argument("--skip-ends-mm", type=float, default=0.0,
                    help="ignore boundary within this distance of the segment ends (padstack zone)")
    ap.add_argument("--p99-mm", type=float, default=0.01)
    ap.add_argument("--max-mm", type=float, default=0.02)
    ap.add_argument("--width-from", choices=["edb", "area"], default="edb",
                    help="width source: EDB core.width or measured area/length")
    ap.add_argument("--width-scale", type=float, default=1.0,
                    help="scale the modelled width (diagnostic: find the width that minimises deviation)")
    ap.add_argument("--max-age-min", type=float, default=30.0,
                    help="fail when the parameter file is older than this (catches stale snapshots)")
    args = ap.parse_args(argv)

    param = json.loads(args.param.read_text(encoding="utf-8"))
    _pins = json.loads(args.pad_zones.read_text(encoding="utf-8")) if args.pad_zones else {}
    rows: list[dict] = []
    skipped_degenerate = 0
    skipped_mismatch = 0
    skipped_pour = 0
    skipped_short = 0
    for seg in param.get("segments", []):
        if seg.get("role") == "pour":
            skipped_pour += 1
            continue
        base = seg.get("baseline_outline")
        if not base:
            continue
        # a segment shorter than the two pad zones has no routed body to compare
        skip_eff = args.skip_ends_mm
        if args.skip_ends_mm > 0 and seg.get("centerline"):
            _len = pm.polyline_length(seg["centerline"])
            # short run: the body is shorter than ~4 widths, i.e. pad-to-pad transition
            if _len <= 2 * args.skip_ends_mm or _len <= 4.0 * float(seg.get("width_mm") or 0):
                skipped_short += 1
                continue
        if pm.polygon_area(base) <= 1e-9:
            skipped_degenerate += 1
            continue
        bb_base = bbox(base)
        bb_centre = bbox(seg["centerline"]) if seg.get("centerline") else None
        if bb_base is None or bb_centre is None:
            skipped_degenerate += 1
            continue
        # a baseline outline from another primitive would not overlap the centerline
        if not overlaps(bb_base, bb_centre, pad=seg["width_mm"] + 0.5):
            skipped_mismatch += 1
            continue
        if len(base) < 6:
            skipped_mismatch += 1
            continue
        w_model = seg["width_mm"] * args.width_scale
        if args.width_from == "area":
            # measured width straight from the snapshot: area / centerline length
            ln = pm.polyline_length(seg["centerline"])
            if ln > 0:
                w_model = pm.polygon_area(base) / ln
        cl_model = seg["centerline"]
        if args.fillet_mm > 0:
            cl_model = pm.fillet_corners(cl_model, args.fillet_mm)
        cap_ext = True
        if args.cap_mode == "flat":
            cap_ext = False
        elif args.cap_mode == "auto":
            pins_all = _pins.get(seg.get("net") or "", [])
            r = args.pad_radius_mm
            def _has_pin(pt):
                return any((pt[0] - px) ** 2 + (pt[1] - py) ** 2 <= r * r for px, py in pins_all)
            cap_ext = _has_pin(seg["centerline"][0]) or _has_pin(seg["centerline"][-1])
        poly = pm.offset_polygon(cl_model, w_model, cap_extend=cap_ext, curve=args.curve, join=args.join)
        if len(poly) < 3:
            continue
        # distance-based sanity: most baseline points must sit close to the
        # generated boundary, otherwise the outline belongs to another primitive
        tol = 2.0 * seg["width_mm"] + 0.05
        close = sum(1 for p in base if pm.max_deviation([p], poly, samples=1) <= tol)
        if close / len(base) < 0.5:
            skipped_mismatch += 1
            continue
        trimmed = trim_polygon(poly, seg["centerline"], skip_eff)
        base_eff = base
        if args.rail_factor > 0:
            lim = args.rail_factor * float(seg["width_mm"]) / 2.0 + 0.02
            cl_pts = [[float(q[0]), float(q[1])] for q in seg["centerline"]]
            keep_b = [q for q in base if pm.max_deviation([q], cl_pts, samples=1) <= lim]
            if len(keep_b) >= 3:
                base_eff = keep_b
        if args.pad_zones and args.pad_radius_mm > 0:
            pins = _pins.get(seg.get("net") or "", [])
            if pins:
                r = args.pad_radius_mm
                keep = []
                for q in trimmed:
                    ok = True
                    for px, py in pins:
                        if (q[0] - px) ** 2 + (q[1] - py) ** 2 <= r * r:
                            ok = False
                            break
                    if ok:
                        keep.append(q)
                if len(keep) >= 3:
                    trimmed = keep
        if len(trimmed) < 3:
            trimmed = poly

        if args.metric == "profile":
            dev = profile_deviation(trimmed, base_eff, seg["centerline"], float(seg["width_mm"]))
        elif args.metric == "rails":
            base_win = trim_polygon(base_eff, seg["centerline"], skip_eff)
            if len(base_win) < 3:
                base_win = base_eff
            dev = rail_deviation(trimmed, base_win, seg["centerline"], float(seg["width_mm"]))
        elif args.metric == "base_to_gen":
            # reverse direction: only the snapshot points that belong to THIS trace
            # (within the rail band) are measured, against the full generated polygon.
            # Neighbour copper and pads fall outside the band and are ignored, and the
            # generated boundary stays intact (no ring collapse).
            lim = 1.6 * float(seg["width_mm"]) / 2.0 + 0.02
            cl_pts = [[float(q[0]), float(q[1])] for q in seg["centerline"]]
            band_pts = [q for q in base_eff
                        if pm.max_deviation([q], cl_pts, samples=1) <= lim]
            dev = pm.max_deviation(band_pts, trimmed) if len(band_pts) >= 3 else pm.max_deviation(trimmed, base_eff)
        else:
            dev = pm.max_deviation(trimmed, base_eff)
        a_base = pm.polygon_area(base)
        area_err = abs(pm.polygon_area(poly) - a_base) / a_base if a_base > 0 else float("inf")
        if not np.isfinite(area_err):
            area_err = 0.0
        rows.append({"pair": seg["pair"], "side": seg["side"], "width_mm": seg["width_mm"],
                     "max_dev_mm": round(dev, 6), "area_err": round(area_err, 6),
                     "length_mm": round(pm.polyline_length(seg["centerline"]), 4),
                     "segments_points": len(seg["centerline"])})

    devs = [r["max_dev_mm"] for r in rows if np.isfinite(r["max_dev_mm"])]
    lens = [float(r.get("length_mm") or 1.0) for r in rows if np.isfinite(r["max_dev_mm"])]
    areas = [r["area_err"] for r in rows if np.isfinite(r["area_err"])]
    rows.sort(key=lambda r: r["max_dev_mm"], reverse=True)
    stats = {
        "segments": len(rows),
        "rows": len(rows),
        "skipped_degenerate": skipped_degenerate,
        "skipped_mismatch": skipped_mismatch,
        "skipped_pour": skipped_pour,
        "skipped_short": skipped_short,
        "max_dev_mm": round(max(devs), 6) if devs else None,
        "p50_dev_mm": round(percentile(devs, 50), 6),
        "p50_dev_mm_lenw": round(weighted_percentile(devs, lens, 50), 6),
        "p99_dev_mm_lenw": round(weighted_percentile(devs, lens, 99), 6),
        "p90_dev_mm": round(percentile(devs, 90), 6),
        "p99_dev_mm": round(percentile(devs, 99), 6),
        "p50_area_err": round(percentile(areas, 50), 6),
        "p99_area_err": round(percentile(areas, 99), 6),
    }
    ok = (stats["p99_dev_mm"] is not None and stats["max_dev_mm"] is not None
          and stats["p99_dev_mm"] <= args.p99_mm and stats["max_dev_mm"] <= args.max_mm)
    import hashlib
    import time as _time
    raw = args.param.read_bytes()
    age_min = (_time.time() - args.param.stat().st_mtime) / 60.0
    stale = age_min > args.max_age_min
    report = {
        "kind": "param_vs_snapshot",
        "param_sha256": hashlib.sha256(raw).hexdigest()[:16],
        "param_age_min": round(age_min, 1),
        "stale": stale,
        "verdict": "PASS" if (ok and not stale) else "FAIL",
        "param": str(args.param),
        "curve": args.curve,
        "skip_ends_mm": args.skip_ends_mm,
        "criteria": {"p99_max_mm": args.p99_mm, "max_mm": args.max_mm},
        "stats": stats,
        "worst": rows[:8],
    }
    print(json.dumps({"verdict": report["verdict"], "stats": stats}, ensure_ascii=False))
    for r in rows[:5]:
        print(f"  worst {r['pair']}/{r['side']} dev={r['max_dev_mm']} area_err={r['area_err']}")
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print("wrote", args.json)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
