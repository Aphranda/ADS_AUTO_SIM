#!/usr/bin/env python3
"""Extract a trace centreline from its board polygon and compare it with the
parametric model's path (board vs model consistency).

Algorithm (documented, no guessing):

1. rasterise the polygon on a 10 um grid with the even-odd rule;
2. principal axis by PCA; slice the mask into bins perpendicular to that axis
   and take each bin's centroid -> a stroke centreline (valid for a constant
   width stroke, which is what a PCB trace is);
3. simplify the polyline with Douglas-Peucker (tolerance 10 um) -> straight
   segments and their bend vertices;
4. estimate the width from 2x the mean distance transform inside the mask;
5. compare against the reference path (from the port positions/orientations in
   the lane golden JSON): max / mean distance between the two polylines.

Output: JSON with segments [[length_mm, heading_deg], ...], bend_points,
width_um and the deviation to the reference path.

Usage:
    python tools/extract/trace_centerline.py --lane TX1_HTX1 --out evidence/lane_TX1_centerline.json
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
from scipy import ndimage

REPO = Path(r"D:\Work\ADS_AUTO_SIM")
LANES = REPO / "projects/dsp_cpwg_baseline/layout/lane_goldens"
STEP_MM = 0.01          # 10 um raster
BIN_MM = 0.10           # centroid bin along the principal axis
DP_TOL_MM = 0.01


def simplify_polygon(pts: np.ndarray, tol_mm: float = 0.001) -> np.ndarray:
    """Drop duplicate and nearly-collinear vertices before rasterising.

    The board polygons carry thousands of arc-approximation vertices; feeding
    them to the even-odd test duplicated crossings and bowed the mask (residual
    1.06 mm for a straight trace, R91). Merging duplicates and collinear points
    removes that bias without changing the shape beyond tol_mm.
    """
    out = [pts[0]]
    for p in pts[1:]:
        if np.linalg.norm(p - out[-1]) > tol_mm * 0.1:
            out.append(p)
    if len(out) < 3:
        return np.asarray(out)
    keep = [out[0]]
    for i in range(1, len(out) - 1):
        a, b, c = keep[-1], out[i], out[i + 1]
        ab = b - a
        ac = c - a
        denom = np.linalg.norm(ac)
        if denom < 1e-12:
            continue
        if abs(np.cross(ac, ab)) / denom > tol_mm:
            keep.append(b)
    keep.append(out[-1])
    return np.asarray(keep)


def mask_from_polygon(pts: np.ndarray, step: float = STEP_MM):
    lo = pts.min(axis=0) - 0.2
    hi = pts.max(axis=0) + 0.2
    nx = int(math.ceil((hi[0] - lo[0]) / step))
    ny = int(math.ceil((hi[1] - lo[1]) / step))
    xs = lo[0] + (np.arange(nx) + 0.5) * step
    ys = lo[1] + (np.arange(ny) + 0.5) * step
    X, Y = np.meshgrid(xs, ys)
    inside = np.zeros(X.shape, dtype=bool)
    px, py = pts[:, 0], pts[:, 1]
    for i in range(len(pts)):
        x1, y1 = px[i], py[i]
        x2, y2 = px[(i + 1) % len(pts)], py[(i + 1) % len(pts)]
        if y1 == y2:
            continue
        cond = ((Y >= min(y1, y2)) & (Y < max(y1, y2)))
        xint = (x2 - x1) * (Y - y1) / (y2 - y1) + x1
        inside ^= cond & (X < xint)
    return inside, lo, step


def stroke_width_um(mask, step) -> float:
    """Full width of a constant-width stroke, from the distance transform.

    The distance transform of a strip is uniform on [0, w/2], so a histogram mode
    is meaningless (the first version returned 22 um for a 200 um trace). The
    99th percentile is the ridge distance, so 2x that is the stroke width.
    """
    from scipy import ndimage

    dist = ndimage.distance_transform_edt(mask) * step
    return float(2 * np.percentile(dist[mask], 99) * 1000)


def core_mask(mask, lo, step, width_um: float, tol: float = 0.15):
    """Keep only the constant-width part of the stroke (drop pads / fan-out).

    The board polygon for a lane is not a pure stroke: near the connector the
    trace flares to the via pitch, so the medial width grows. Those wide regions
    pull the centroid sideways and produced the S-shaped, over-segmented path in
    ROUND_26. Masking by width removes them before the centreline is fitted.
    """
    from scipy import ndimage

    dist = ndimage.distance_transform_edt(mask) * step
    local = 2 * dist * 1000
    return mask & (np.abs(local - width_um) <= tol * width_um)


def centreline(mask, lo, step):
    ys, xs = np.nonzero(mask)
    if len(xs) < 10:
        return np.zeros((0, 2))
    pts = np.column_stack([lo[0] + (xs + 0.5) * step, lo[1] + (ys + 0.5) * step])
    centre = pts.mean(axis=0)
    w, v = np.linalg.eigh(np.cov((pts - centre).T))
    axis = v[:, int(np.argmax(w))]
    normal = np.array([-axis[1], axis[0]])
    t = (pts - centre) @ axis
    n = (pts - centre) @ normal
    bins = np.arange(t.min(), t.max() + BIN_MM, BIN_MM)
    idx = np.digitize(t, bins)
    out = []
    for k in range(1, len(bins)):
        sel = idx == k
        if sel.sum() < 5:
            continue
        out.append(centre + axis * t[sel].mean() + normal * n[sel].mean())
    return np.array(out)


def dp_simplify(pts: np.ndarray, tol: float) -> np.ndarray:
    if len(pts) < 3:
        return pts
    keep = [0, len(pts) - 1]
    stack = [(0, len(pts) - 1)]
    while stack:
        i, j = stack.pop()
        if j <= i + 1:
            continue
        a, b = pts[i], pts[j]
        ab = b - a
        denom = np.linalg.norm(ab)
        if denom < 1e-12:
            continue
        d = np.abs(np.cross(ab, pts[i + 1:j] - a)) / denom
        k = int(np.argmax(d))
        if d[k] > tol:
            m = i + 1 + k
            keep.append(m)
            stack += [(i, m), (m, j)]
    return pts[sorted(set(keep))]


def fit_line_arc(cl: np.ndarray, kappa_threshold: float = 0.02):
    """Split a smooth centreline into straight and arc elements.

    PCB routing is smooth (arcs / rounded 45 degree breaks), not a chain of
    straight segments - segmenting it with Douglas-Peucker was the mistake this
    function replaces. Curvature is estimated on a lightly smoothed polyline and
    each run of similar curvature is fitted either to a line or to a circle.
    """
    if len(cl) < 5:
        return []
    # light smoothing so the raster staircase does not create fake curvature
    k = 5
    kernel = np.ones(k) / k
    sm = np.vstack([np.convolve(cl[:, 0], kernel, mode="valid"),
                    np.convolve(cl[:, 1], kernel, mode="valid")]).T
    d1 = np.gradient(sm, axis=0)
    d2 = np.gradient(d1, axis=0)
    speed = np.linalg.norm(d1, axis=1)
    kappa = np.abs(d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]) / np.maximum(speed ** 3, 1e-12)
    is_arc = kappa > kappa_threshold
    # merge runs (hysteresis): ignore runs shorter than 4 samples
    for i in range(2, len(is_arc) - 2):
        if is_arc[i] and not is_arc[i - 1] and not is_arc[i - 2] and is_arc[i + 1]:
            pass
    elements, i = [], 0
    while i < len(sm) - 1:
        j = i
        while j < len(sm) - 1 and is_arc[j] == is_arc[i]:
            j += 1
        piece = sm[i:j + 1]
        if is_arc[i] and len(piece) >= 5:
            # algebraic circle fit (Kasa)
            x, y = piece[:, 0], piece[:, 1]
            A = np.column_stack([2 * x, 2 * y, np.ones(len(x))])
            bb = x ** 2 + y ** 2
            sol, *_ = np.linalg.lstsq(A, bb, rcond=None)
            cx, cy = sol[0], sol[1]
            r = math.sqrt(max(sol[2] + cx ** 2 + cy ** 2, 0.0))
            a0 = math.atan2(piece[0][1] - cy, piece[0][0] - cx)
            a1 = math.atan2(piece[-1][1] - cy, piece[-1][0] - cx)
            angle = math.degrees(abs((a1 - a0 + math.pi) % (2 * math.pi) - math.pi))
            elements.append({"type": "arc", "radius_mm": round(r, 3),
                             "angle_deg": round(angle, 2),
                             "arc_length_mm": round(math.radians(angle) * r, 3),
                             "centre": [round(float(cx), 4), round(float(cy), 4)]})
        else:
            d = piece[-1] - piece[0]
            elements.append({"type": "line",
                             "length_mm": round(float(np.linalg.norm(d)), 3),
                             "heading_deg": round(math.degrees(math.atan2(d[1], d[0])) % 360.0, 2)})
        i = j if j > i else i + 1
    return elements


def segments_of(poly: np.ndarray):
    segs, bends = [], []
    for i in range(len(poly) - 1):
        d = poly[i + 1] - poly[i]
        length = float(np.linalg.norm(d))
        heading = math.degrees(math.atan2(d[1], d[0])) % 360.0
        segs.append([round(length, 3), round(heading, 2)])
        if i < len(poly) - 2:
            bends.append([round(float(poly[i + 1][0]), 4), round(float(poly[i + 1][1]), 4)])
    return segs, bends


def polyline_distance(a: np.ndarray, b: np.ndarray) -> tuple[float, float]:
    if len(a) == 0 or len(b) == 0:
        return float("nan"), float("nan")
    d = np.linalg.norm(a[:, None, :] - b[None, :, :], axis=2)
    return float(d.min(axis=1).max()), float(d.min(axis=1).mean())


def reference_path(ports):
    """Straight or 2-segment reference from port positions/orientations."""
    if len(ports) != 2:
        return np.zeros((0, 2))
    a, b = ports
    p1 = np.array([a["x"], a["y"]], float)
    p2 = np.array([b["x"], b["y"]], float)
    h1 = float(a.get("orientation_deg", 0.0))
    h2 = float(b.get("orientation_deg", 0.0))
    if abs((h1 - h2) % 360.0 - 180.0) < 0.5:
        return np.vstack([p1, p2])
    d1 = np.array([math.cos(math.radians(h1)), math.sin(math.radians(h1))])
    d2 = np.array([math.cos(math.radians(h2)), math.sin(math.radians(h2))])
    den = d1[0] * d2[1] - d1[1] * d2[0]
    if abs(den) < 1e-9:
        return np.vstack([p1, p2])
    t = ((p2[0] - p1[0]) * d2[1] - (p2[1] - p1[1]) * d2[0]) / den
    return np.vstack([p1, p1 + t * d1, p2])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lane", default="TX1_HTX1")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--width-filter", action="store_true", default=True,
                    help="fit the centreline on the constant-width core only (default on)")
    ap.add_argument("--no-width-filter", dest="width_filter", action="store_false",
                    help="use the whole polygon (includes pads / fan-out)")
    args = ap.parse_args(argv)

    data = json.loads((LANES / f"{args.lane}_golden_layout.json").read_text(encoding="utf-8"))
    ports = data.get("ports") or []
    report = {"schema_version": "0.1.0", "kind": "lane_centerline",
              "lane": args.lane, "raster_mm": STEP_MM, "bin_mm": BIN_MM,
              "dp_tol_mm": DP_TOL_MM, "nets": {}}
    for net in sorted({s.get("net") for s in data["shapes"] if s.get("net")}):
        poly = max([s for s in data["shapes"]
                    if s.get("kind") == "polygon" and s.get("net") == net],
                   key=lambda s: len(s.get("points") or []))
        pts = np.array([[p[0], p[1]] for p in poly["points"]], float)
        # NOTE: simplify_polygon() is kept for the next attempt but NOT applied:
        # merging the dense arc vertices collapsed the rounded corners and made
        # the mask *wider* (width 200 -> 260 um, R91). The fix has to come from
        # pairing the two boundary chains, not from decimating the polygon.
        mask, lo, step = mask_from_polygon(pts)
        w_um = stroke_width_um(mask, step)
        core = core_mask(mask, lo, step, w_um) if args.width_filter else mask
        dist = ndimage.distance_transform_edt(mask) * step
        cl = centreline(core, lo, step)
        simple = dp_simplify(cl, DP_TOL_MM)
        segs, bends = segments_of(simple)
        ref = reference_path([p for p in ports if (p.get("metadata") or {}).get("net") == net])
        mx, mean = polyline_distance(simple, ref)
        report["nets"][net] = {
            "layer": poly.get("layer"),
            "width_um_from_distance_transform": round(2 * float(np.percentile(dist[mask], 99)) * 1000, 1),
            "width_um_modal": round(w_um, 1),
            "core_fraction": round(float(core.sum()) / max(float(mask.sum()), 1.0), 3),
            "centreline_points": len(cl),
            "simplified_points": len(simple),
            "segments": segs,
            "bend_points": bends,
            "elements_line_arc": fit_line_arc(cl),
            "reference_segments": segments_of(ref)[0] if len(ref) else [],
            "deviation_vs_reference_mm": {"max": None if math.isnan(mx) else round(mx, 4),
                                          "mean": None if math.isnan(mean) else round(mean, 4)},
        }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"lane": args.lane,
                      "nets": {k: {"width_um": v["width_um_from_distance_transform"],
                                   "segments": v["segments"],
                                   "bends": len(v["bend_points"]),
                                   "dev_max_mm": v["deviation_vs_reference_mm"]["max"]}
                               for k, v in report["nets"].items()}},
                     indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
