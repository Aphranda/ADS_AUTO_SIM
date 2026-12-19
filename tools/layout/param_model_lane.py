#!/usr/bin/env python3
"""Parametric lane model: centreline + width -> copper, with regression check.

Three subcommands, all numpy only (no AEDT, no shapely):

* ``snapshot``  read the EDB outline once, derive the **centreline** of every
  segment by pairing opposite outline points (midpoint of ``p[i]`` and
  ``p[n-1-i]``, width = their distance) and store ONLY parameters:
  ``{pair, layer, segments:[{net, side, centerline, width_mm}], dof:[width_mm]}``.
* ``generate``  build copper polygons from the parameters by offsetting the
  centreline to both sides with ``width_mm`` (miter joins, extended caps) —
  optional ``--width-scale`` / ``--gap-mm`` change the geometry.
* ``regress``   compare the generated polygon against the baseline outline that
  the parameters came from; report max deviation, PASS/FAIL at a tolerance.

Usage:
    python tools/layout/param_model_lane.py snapshot --aedb ... --params ... \
        --exclude-pairs ... --out projects/.../layout/lanes_parametric.json
    python tools/layout/param_model_lane.py generate --param ... --out-layout ... \
        --out-svg ... [--width-scale 1.5]
    python tools/layout/param_model_lane.py regress --param ... --tolerance-mm 0.002
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

try:  # shapely gives exact round joins / caps in one call
    from shapely.geometry import LineString as _LineString, Polygon as _Polygon
except Exception:  # noqa: BLE001
    _LineString = None

try:  # scipy gives a smooth B-spline fit of the centerline
    from scipy.interpolate import splprep as _splprep, splev as _splev
except Exception:  # noqa: BLE001
    _splprep = None

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
_HERE = Path(__file__).resolve().parent
USE_SKELETON = True      # outline-derived centerline: rail alignment not trusted yet
USE_POUR_CHECK = False    # pour/trace classifier: needs the skeleton path to be sound

REFERENCE_MAP = {"TOP": ["L2_GND"], "BOTTOM": ["L7_GND"],
                 "L4_ART": ["L3_GND", "L5_GND"], "L6_SIG": ["L5_GND", "L7_GND"]}


def _helper(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


rp = _helper("rp", _HERE / "render_edb_core_pairs_svg.py")


# ---------------------------------------------------------------- geometry ---
def fit_spline(centre: list[list[float]], points: int = 16, degree: int = 3):
    """Fit a B-spline to the centerline and return (dense samples, control summary)."""
    if _splprep is None or len(centre) < degree + 2:
        return None, None
    c = np.asarray(centre, dtype=float)
    # drop duplicate consecutive points (splprep needs strictly increasing knots)
    keep = [0]
    for i in range(1, len(c)):
        if np.linalg.norm(c[i] - c[keep[-1]]) > 1e-9:
            keep.append(i)
    c = c[keep]
    if len(c) < degree + 2:
        return None, None
    k = min(degree, len(c) - 1)
    try:
        # smoothing (not interpolating) spline: scanned centre lines carry
        # 20-30 um zig-zags at fragment joins which an interpolating spline would
        # reproduce faithfully as visible kinks
        _sens = float(np.sum(np.diff(c, axis=0) ** 2)) + 1e-12
        tck, _ = _splprep([c[:, 0], c[:, 1]], s=1e-4 * _sens, k=k)
    except Exception:  # noqa: BLE001
        return None, None
    # dense sampling: the buffer must see a fine polyline, otherwise every spline
    # knot becomes a visible facet (0.02 mm spacing = sub-micron chord error)
    seg = np.linalg.norm(np.diff(c, axis=0), axis=1).sum()
    n_dense = max(points, len(c), int(seg / 0.02) + 2)
    u = np.linspace(0.0, 1.0, n_dense)
    x, y = _splev(u, tck)
    # light smoothing: joining two fragments whose ends differ by up to the merge
    # tolerance leaves a small jog; a ~0.2 mm moving average removes it
    w = min(11, max(3, len(x) // 20 * 2 + 1))
    if len(x) > w and w % 2 == 1:
        pad = w // 2
        xp = np.pad(np.asarray(x, dtype=float), pad, mode="edge")
        yp = np.pad(np.asarray(y, dtype=float), pad, mode="edge")
        k = np.ones(w) / w
        x = np.convolve(xp, k, mode="valid")
        y = np.convolve(yp, k, mode="valid")
    samples = [[float(a), float(b)] for a, b in zip(x, y)]
    return samples, {"degree": k, "knots": len(tck[0]), "control_points": len(tck[1][0])}

def centreline_from_outline(points: list[list[float]]) -> tuple[list[list[float]], float]:
    """Midpoint pairing: outline point i pairs with point n-1-i (opposite rail)."""
    pts = np.asarray(points, dtype=float)
    n = len(pts)
    if n < 6:
        return [], 0.0
    half = n // 2
    left = pts[:half]
    right = pts[n - 1:n - 1 - half:-1] if n % 2 == 0 else pts[n - 2:n - 2 - half:-1]
    m = min(len(left), len(right))
    mids = (left[:m] + right[:m]) / 2.0
    widths = np.linalg.norm(left[:m] - right[:m], axis=1)
    return mids.tolist(), float(np.median(widths))






def scan_centerline(points_mm: list[list[float]], grid_mm: float = 0.02,
                    bin_mm: float = 0.1):
    """Scan the copper and fit the centerline.

    Rasterise the polygon, rotate into the trace's principal frame, then for every
    slice along the trace average the covered cells (centroid) -> a point stream
    that is fitted with a B-spline. Simple, monotone and independent of both the
    EDB centerline and the skeleton chaining.
    """
    if _LineString is None or len(points_mm) < 6:
        return None, None
    from shapely import contains_xy
    poly = _Polygon([(float(q[0]), float(q[1])) for q in points_mm])
    if not poly.is_valid:
        poly = poly.buffer(0)
    if poly.is_empty:
        return None, None
    x0, y0, x1, y1 = poly.bounds
    xs = np.arange(x0 - grid_mm, x1 + grid_mm, grid_mm)
    ys = np.arange(y0 - grid_mm, y1 + grid_mm, grid_mm)
    gx, gy = np.meshgrid(xs, ys)
    inside = contains_xy(poly, gx, gy)
    if inside.sum() < 5:
        return None, None
    px = gx[inside]
    py = gy[inside]
    centre = np.array([px.mean(), py.mean()])
    _u, _s, vt = np.linalg.svd(np.column_stack([px, py]) - centre, full_matrices=False)
    axis_u, axis_v = vt[0], vt[1]
    u = (np.column_stack([px, py]) - centre) @ axis_u
    v = (np.column_stack([px, py]) - centre) @ axis_v
    nbins = max(int((u.max() - u.min()) / bin_mm), 3)
    edges = np.linspace(u.min(), u.max(), nbins + 1)
    idx = np.clip(np.digitize(u, edges) - 1, 0, nbins - 1)
    us, vs, ws = [], [], []
    for b in range(nbins):
        m = idx == b
        if m.sum() < 3:
            continue
        us.append(float(u[m].mean()))
        # two-rail midline: midpoint of the copper span across the trace, not the
        # area centroid (an asymmetric copper shape biases the centroid sideways)
        vs.append(0.5 * (float(v[m].min()) + float(v[m].max())))
        ws.append(float(v[m].max() - v[m].min()) + grid_mm)
    if len(us) < 2:
        return None, None
    pts = np.column_stack([us, vs]) @ np.vstack([axis_u, axis_v]) + centre
    # PM-02/PM-03: keep it piecewise (lines joined at the scanned corners) instead of
    # smoothing the whole run with one spline; corners are preserved by a small
    # simplification tolerance (w/10), which is what a routed trace looks like.
    # drop the first/last 10% of slices: they are covered by the padstack and bias
    # the width high (PM-10: width must come from the routed body, not the pad zone)
    body = ws[int(len(ws) * 0.1): int(len(ws) * 0.9) + 1] if len(ws) >= 10 else ws
    width = float(np.median(body)) if body else 0.0
    line = _LineString([tuple(map(float, q)) for q in pts]).simplify(max(width * 0.04, grid_mm))
    coords = list(line.coords) if hasattr(line, "coords") else []
    if len(coords) < 3:
        # a 2-point centerline cannot carry curvature: keep the scanned points so a
        # slightly bowed run is not forced into a straight line
        return [[round(float(a), 6), round(float(b), 6)] for a, b in pts], width
    return [[round(float(x), 6), round(float(y), 6)] for x, y in coords], width


def skeleton_centerline(points: list[list[float]], width: float, grid_mm: float = 0.01,
                        keep_frac: float = 0.30):
    """Distance-transform skeleton: points whose distance to the boundary is close
    to half the trace width, chained into a polyline.

    Robust for curved traces and independent of any EDB centerline.
    """
    if _LineString is None or len(points) < 6 or width <= 0:
        return None
    from shapely import contains_xy
    from scipy.ndimage import distance_transform_edt

    poly = _Polygon([(float(p[0]), float(p[1])) for p in points])
    if not poly.is_valid:
        poly = poly.buffer(0)
    if poly.is_empty:
        return None
    x0, y0, x1, y1 = poly.bounds
    xs = np.arange(x0 - grid_mm, x1 + grid_mm, grid_mm)
    ys = np.arange(y0 - grid_mm, y1 + grid_mm, grid_mm)
    gx, gy = np.meshgrid(xs, ys)
    inside = contains_xy(poly, gx, gy)
    if not inside.any():
        return None
    dist = distance_transform_edt(inside) * grid_mm
    band = dist >= keep_frac * width
    if band.sum() < 3:
        return None
    pts = np.column_stack([gx[band], gy[band]])
    # chain by nearest neighbour starting from the point furthest along the principal axis
    centre = pts.mean(axis=0)
    _u, _s, vt = np.linalg.svd(pts - centre, full_matrices=False)
    proj = (pts - centre) @ vt[0]
    start = int(np.argmin(proj))
    remaining = list(range(len(pts)))
    order = [start]
    remaining.remove(start)
    cur = start
    while remaining:
        d = np.linalg.norm(pts[remaining] - pts[cur], axis=1)
        nxt = remaining[int(np.argmin(d))]
        order.append(nxt)
        remaining.remove(nxt)
        cur = nxt
    chain = pts[order]
    line = _LineString([tuple(map(float, q)) for q in chain])
    simplified = line.simplify(max(grid_mm, width / 8.0))
    coords = list(simplified.coords) if hasattr(simplified, "coords") else []
    if len(coords) < 2:
        return None
    return [[round(float(x), 6), round(float(y), 6)] for x, y in coords]


def centreline_from_outline_shapely(points: list[list[float]], samples: int = 24):
    """Independent centerline: split the copper boundary into two rails by the
    principal axis, resample both by arclength and take the midpoints.

    Works for a constant-width stroked trace and does not trust the EDB
    centerline (which can be displaced inside its own copper).
    """
    if _LineString is None or len(points) < 6:
        return None, None
    ring = _LineString([(float(p[0]), float(p[1])) for p in points] + [(float(points[0][0]),
                                                                       float(points[0][1]))])
    n = 400
    ts = np.linspace(0.0, ring.length, n)
    xy = np.asarray([[p.x, p.y] for p in (ring.interpolate(t) for t in ts)])
    centre = xy.mean(axis=0)
    u, s, vt = np.linalg.svd(xy - centre, full_matrices=False)
    axis = vt[0]
    proj = (xy - centre) @ axis
    i_end1, i_end2 = int(np.argmin(proj)), int(np.argmax(proj))
    if i_end1 > i_end2:
        i_end1, i_end2 = i_end2, i_end1
    from shapely.ops import substring as _substring
    chain_a = _substring(ring, ts[i_end1], ts[i_end2])
    tail = _substring(ring, ts[i_end2], ring.length)
    head = _substring(ring, 0.0, ts[i_end1])
    chain_b = _LineString(list(tail.coords) + list(head.coords))
    if chain_a.is_empty or chain_b.is_empty:
        return None, None
    ua = np.linspace(0.0, chain_a.length, samples)
    ub = np.linspace(0.0, chain_b.length, samples)
    pa = np.asarray([[p.x, p.y] for p in (chain_a.interpolate(t) for t in ua)])
    pb = np.asarray([[p.x, p.y] for p in (chain_b.interpolate(t) for t in ub)])[::-1]
    mids = (pa + pb) / 2.0
    widths = np.linalg.norm(pa - pb, axis=1)
    return [[round(float(x), 6), round(float(y), 6)] for x, y in mids], float(np.median(widths))


def offset_polygon(centre: list[list[float]], width: float, cap_extend: bool = True,
                   join: str = "round", arc_steps: int = 10,
                   curve: str = "polyline") -> list[list[float]]:
    """Both rails of a stroked polyline.

    ``join="round"`` samples the corner arc (radius = width/2) at every interior
    vertex, which is what a routed trace corner looks like; ``join="miter"`` keeps
    the sharp intersection. Round caps are added when ``cap_extend`` is set.
    """
    c = np.asarray(centre, dtype=float)
    if len(c) < 2:
        return []
    if curve == "spline":
        samples, _info = fit_spline(centre)
        if samples and len(samples) >= 2:
            c = np.asarray(samples, dtype=float)
    if _LineString is not None:
        cap = "round" if cap_extend else "flat"
        jstyle = "round" if join == "round" else "mitre"
        # keep strictly distinct points: duplicated vertices make buffer() empty
        pts: list[tuple[float, float]] = []
        for p in c:
            q = (float(p[0]), float(p[1]))
            if not pts or math.dist(pts[-1], q) > 1e-9:
                pts.append(q)
        if len(pts) >= 2:
            poly = _LineString(pts).buffer(
                width / 2.0, cap_style=cap, join_style=jstyle, resolution=arc_steps)
            if not poly.is_empty:
                coords = [[round(float(x), 6), round(float(y), 6)]
                          for x, y in poly.exterior.coords]
                if len(coords) >= 3:
                    return coords
    half = width / 2.0
    seg = np.diff(c, axis=0)
    seg_len = np.linalg.norm(seg, axis=1)
    seg_len[seg_len == 0] = 1e-12
    dirs = seg / seg_len[:, None]
    nrm = np.column_stack((-dirs[:, 1], dirs[:, 0]))
    left: list[np.ndarray] = []
    right: list[np.ndarray] = []
    for i in range(len(c)):
        if i == 0:
            n0 = nrm[0]
            left.append(c[0] + half * n0)
            right.append(c[0] - half * n0)
        elif i == len(c) - 1:
            n1 = nrm[-1]
            left.append(c[-1] + half * n1)
            right.append(c[-1] - half * n1)
        else:
            n_a, n_b = nrm[i - 1], nrm[i]
            if join == "round":
                cross = float(n_a[0] * n_b[1] - n_a[1] * n_b[0])
                dot = float(np.clip(np.dot(n_a, n_b), -1.0, 1.0))
                theta = math.atan2(cross, dot)
                if abs(theta) > 1e-6:
                    for t in np.linspace(0.0, theta, arc_steps + 1):
                        rot = np.array([[math.cos(t), -math.sin(t)],
                                        [math.sin(t), math.cos(t)]])
                        left.append(c[i] + half * (rot @ n_a))
                        right.append(c[i] - half * (rot @ n_a))
                    continue
            bis = n_a + n_b
            norm = np.linalg.norm(bis)
            if norm < 1e-9:
                bis, scale = n_b, 1.0
            else:
                bis = bis / norm
                cos_half = max(float(np.dot(bis, n_a)), 1e-6)
                scale = 1.0 / cos_half
            left.append(c[i] + half * scale * bis)
            right.append(c[i] - half * scale * bis)
    left_arr = np.asarray(left)
    right_arr = np.asarray(right)
    pieces = []
    if cap_extend:
        # start cap: right[0] -> around c[0] -> left[0]
        n0 = nrm[0]
        cap0 = [c[0] + half * (math.cos(math.pi * k / arc_steps) * (-n0)
                               + math.sin(math.pi * k / arc_steps) * n0)
                for k in range(arc_steps + 1)]
        start = [c[0] - half * n0]
        for k in range(1, arc_steps + 1):
            t = math.pi * k / arc_steps
            # rotate -n0 by pi in the plane: sweep through -d0
            d0 = dirs[0]
            v = -n0 * math.cos(t) - d0 * math.sin(t)
            start.append(c[0] + half * v)
        pieces.append(np.asarray(start))
    pieces.append(left_arr)
    if cap_extend:
        end = [c[-1] + half * nrm[-1]]
        for k in range(1, arc_steps + 1):
            t = math.pi * k / arc_steps
            d1 = dirs[-1]
            v = nrm[-1] * math.cos(t) + d1 * math.sin(t)
            end.append(c[-1] + half * v)
        pieces.append(np.asarray(end))
    pieces.append(right_arr[::-1])
    poly = np.vstack(pieces)
    return [[round(float(x), 6), round(float(y), 6)] for x, y in poly]


def polyline_length(points: list[list[float]]) -> float:
    return float(sum(math.dist(points[i], points[i + 1]) for i in range(len(points) - 1)))


def polygon_area(poly: list[list[float]]) -> float:
    a = np.asarray(poly, dtype=float)
    if len(a) < 3:
        return 0.0
    x, y = a[:, 0], a[:, 1]
    return float(abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))) / 2.0)


def max_deviation(gen: list[list[float]], base: list[list[float]], samples: int = 400) -> float:
    """Max distance from generated boundary points to the baseline polygon *edges*."""
    if not gen or not base:
        return float("inf")
    g = np.asarray(gen, dtype=float)
    b = np.asarray(base, dtype=float)
    a = b
    c = np.roll(b, -1, axis=0)
    idx = np.linspace(0, len(g) - 1, min(samples, len(g))).astype(int)
    worst = 0.0
    for p in g[idx]:
        ab = c - a
        denom = np.einsum("ij,ij->i", ab, ab)
        denom[denom == 0] = 1e-18
        t = np.clip(np.einsum("ij,ij->i", p - a, ab) / denom, 0.0, 1.0)
        proj = a + t[:, None] * ab
        d = np.linalg.norm(proj - p, axis=1).min()
        worst = max(worst, float(d))
    return worst


# ---------------------------------------------------------------- snapshot ---








def _resample(pts, step=0.02):
    out = [pts[0]]
    for a, b in zip(pts[:-1], pts[1:]):
        d = ((b[0]-a[0])**2 + (b[1]-a[1])**2) ** 0.5
        n = max(int(d / step), 1)
        for k in range(1, n + 1):
            out.append([a[0] + (b[0]-a[0]) * k / n, a[1] + (b[1]-a[1]) * k / n])
    return out


def chaikin_smooth(pts, iters: int = 3, keep_ends: bool = True):
    """Chaikin corner-cutting: converges to a quadratic B-spline, G1, no overshoot.

    Cheap and shape-preserving - a good "make the bends read as arcs" pass for
    routed polylines without inventing curvature the design does not have.
    """
    c = [[float(a), float(b)] for a, b in pts]
    for _ in range(max(1, iters)):
        if len(c) < 3:
            break
        nxt = [c[0]] if keep_ends else []
        for i in range(len(c) - 1):
            a, b = c[i], c[i + 1]
            nxt.append([0.75 * a[0] + 0.25 * b[0], 0.75 * a[1] + 0.25 * b[1]])
            nxt.append([0.25 * a[0] + 0.75 * b[0], 0.25 * a[1] + 0.75 * b[1]])
        if keep_ends:
            nxt.append(c[-1])
        c = nxt
    return c


def clothoid_fillet(a, b, d, radius: float, n: int = 24):
    """Approximate transition (Euler spiral) between two straight runs.

    Curvature ramps linearly 0 -> 1/R along the transition, which avoids the
    curvature jump a circular fillet leaves at its tangent points (G2-ish).
    """
    import math as _m
    def unit(v):
        n_ = _m.hypot(*v) or 1e-9
        return (v[0] / n_, v[1] / n_)
    u1 = unit((b[0]-a[0], b[1]-a[1]))
    u2 = unit((d[0]-b[0], d[1]-b[1]))
    turn = _m.atan2(u1[0]*u2[1]-u1[1]*u2[0], u1[0]*u2[0]+u1[1]*u2[1])
    if abs(turn) < 1e-6:
        return []
    L = 2 * abs(turn) * radius          # spiral length for the same deflection
    L = min(L, 0.9 * _m.dist(a, b), 0.9 * _m.dist(b, d))
    if L <= 1e-6:
        return []
    start = (b[0] - u1[0]*L, b[1] - u1[1]*L)
    pts, px, py, ang = [], start[0], start[1], _m.atan2(u1[1], u1[0])
    ds = L / n
    for i in range(n + 1):
        s = i * ds
        k = (s / L) ** 2 * (1.0 / radius) * (1 if turn > 0 else -1)
        pts.append([px, py])
        ang += k * ds
        px += _m.cos(ang) * ds
        py += _m.sin(ang) * ds
    return pts

def fillet_corners(centre: list[list[float]], radius: float, samples: int = 8):
    """Replace each sharp corner with a tangent arc of the given radius (G1)."""
    import math as _m
    c = [list(map(float, q)) for q in centre]
    if len(c) < 3 or radius <= 0:
        return centre
    out = [c[0]]
    for i in range(1, len(c) - 1):
        a, b, d = c[i - 1], c[i], c[i + 1]
        v1 = (b[0] - a[0], b[1] - a[1])
        v2 = (d[0] - b[0], d[1] - b[1])
        n1 = _m.hypot(*v1)
        n2 = _m.hypot(*v2)
        if n1 < 1e-9 or n2 < 1e-9:
            out.append(b)
            continue
        u1 = (v1[0] / n1, v1[1] / n1)
        u2 = (v2[0] / n2, v2[1] / n2)
        cross = u1[0] * u2[1] - u1[1] * u2[0]
        dot = max(-1.0, min(1.0, u1[0] * u2[0] + u1[1] * u2[1]))
        turn = _m.atan2(cross, dot)
        if abs(turn) < 1e-6:
            out.append(b)
            continue
        t = radius * _m.tan(abs(turn) / 2.0)
        t = min(t, 0.45 * n1, 0.45 * n2)
        p0 = (b[0] - u1[0] * t, b[1] - u1[1] * t)
        p2 = (b[0] + u2[0] * t, b[1] + u2[1] * t)
        bis = (u1[0] - u2[0], u1[1] - u2[1])
        nb = _m.hypot(*bis)
        if nb < 1e-9:
            out.append(b)
            continue
        bis = (bis[0] / nb, bis[1] / nb)
        r_eff = t / max(_m.tan(abs(turn) / 2.0), 1e-9)
        cen = (b[0] - bis[0] * (r_eff / _m.cos(turn / 2.0)),
               b[1] - bis[1] * (r_eff / _m.cos(turn / 2.0)))
        a0 = _m.atan2(p0[1] - cen[1], p0[0] - cen[0])
        a1 = _m.atan2(p2[1] - cen[1], p2[0] - cen[0])
        da = a1 - a0
        while da > _m.pi:
            da -= 2 * _m.pi
        while da < -_m.pi:
            da += 2 * _m.pi
        out.append(list(p0))
        for k in range(1, samples):
            ang = a0 + da * k / samples
            out.append([cen[0] + r_eff * _m.cos(ang), cen[1] + r_eff * _m.sin(ang)])
    out.append(c[-1])
    return [[round(float(x), 6), round(float(y), 6)] for x, y in out]

def allegro_corners(centre: list[list[float]], width: float,
                    jog_turn_deg: float = 15.0, jog_len_mm: float = 0.10,
                    real_turn_deg: float = 20.0,
                    bend_radius_mm: float = 0.0,
                    algo: str = "fillet") -> list[list[float]]:
    """Allegro-style corner treatment (PM-16).

    Allegro stores line+arc segments; a post-process pass (smooth / convert
    corner to arc) leaves two kinds of feature on a routed net:

    * short shallow zig-zags (Smooth nudges, < jog_len_mm long, < jog_turn_deg)
      -> these are optimiser traces, not design intent: drop the vertex;
    * real corners (>= real_turn_deg) -> keep the corner but round it with an arc
      of radius w/2, which is what "convert corner to arc" produces.
    """
    import math as _m
    c = [list(map(float, q)) for q in centre]
    if len(c) < 3 or width <= 0:
        return centre
    kept = [c[0]]
    for i in range(1, len(c) - 1):
        a, b, d = c[i - 1], c[i], c[i + 1]
        l1 = _m.dist(a, b)
        l2 = _m.dist(b, d)
        if l1 < 1e-9 or l2 < 1e-9:
            continue
        v1 = (b[0] - a[0], b[1] - a[1])
        v2 = (d[0] - b[0], d[1] - b[1])
        turn = _m.degrees(_m.atan2(v1[0] * v2[1] - v1[1] * v2[0],
                                    v1[0] * v2[0] + v1[1] * v2[1]))
        # perpendicular amplitude of the vertex w.r.t. the chord a-d: a kink that
        # does not actually move the path (offset < 0.3*w) is a smooth trace
        cx, cy = d[0] - a[0], d[1] - a[1]
        ln = _m.hypot(cx, cy) or 1e-9
        amp = abs(((b[0] - a[0]) * cy - (b[1] - a[1]) * cx) / ln)
        if abs(turn) < jog_turn_deg and l1 < jog_len_mm and l2 < jog_len_mm:
            continue
        if amp < 0.3 * width and (l1 + l2) < 0.5:
            continue
        kept.append(b)
    kept.append(c[-1])
    # round the surviving real corners: default R = w/2 (Allegro "corner to arc"),
    # a larger --bend-radius-mm gives visibly swept bends
    radius = bend_radius_mm if bend_radius_mm and bend_radius_mm > 0 else width / 2.0
    if algo == "chaikin":
        return chaikin_smooth(_resample(kept, 0.05), iters=3)
    if algo == "clothoid":
        out = [kept[0]]
        for i in range(1, len(kept) - 1):
            a, b, d = kept[i - 1], kept[i], kept[i + 1]
            seg = clothoid_fillet(a, b, d, radius)
            if seg:
                out.extend(seg)
            else:
                out.append(b)
        out.append(kept[-1])
        return out
    return fillet_corners(kept, radius, samples=16)

def _other_net_cutouts(prims, net: str, bbox, own_poly):
    """Subtract copper that belongs to OTHER nets and overlaps this primitive.

    Extraction can return one polygon that already contains a neighbouring net's
    copper (R38 conclusion). Taking own-minus-others keeps a baseline outline that
    belongs to this net only.
    """
    from shapely.geometry import Polygon
    from shapely.ops import unary_union

    bx0, by0, bx1, by1 = bbox
    pieces = []
    for other in prims:
        if other["net"] == net:
            continue
        ob = other["bbox"]
        if ob[2] < bx0 - 0.02 or ob[0] > bx1 + 0.02 or ob[3] < by0 - 0.02 or ob[1] > by1 + 0.02:
            continue
        try:
            poly = Polygon(other["points"])
            if not poly.is_valid:
                poly = poly.buffer(0)
        except Exception:  # noqa: BLE001
            continue
        if poly.is_empty:
            continue
        pieces.append(poly)
    if not pieces:
        return None
    cut = unary_union(pieces)
    diff = own_poly.difference(cut)
    if diff.is_empty:
        return None
    if diff.geom_type == "Polygon":
        return diff
    parts = [g for g in getattr(diff, "geoms", []) if g.geom_type == "Polygon"]
    if not parts:
        return None
    best = max(parts, key=lambda g: g.area)
    return best

def _snapshot_from_edb(aedb: Path, pair_nets: dict[str, dict[str, str]],
                       deadline_s: float = 180.0) -> dict[str, list[dict[str, Any]]]:
    """Read centreline + width straight from the EDB path objects.

    ``core.center_line`` is the authoritative centerline (arcs already flattened),
    so no geometric guessing is needed. A wall-clock budget protects the run: if
    a primitive is slow the snapshot stops and reports the coverage it reached.
    """
    import time

    from ansys.aedt.core import Edb

    net_to_pair = {}
    for pid, side in pair_nets.items():
        if side.get("positive"):
            net_to_pair[side["positive"]] = (pid, "P")
        if side.get("negative"):
            net_to_pair[side["negative"]] = (pid, "N")

    by_layer: dict[str, list[dict[str, Any]]] = {}
    pads: dict[str, list[dict[str, Any]]] = {}
    t0 = time.monotonic()
    skipped = 0
    edb = Edb(str(aedb), version="2026.1", isreadonly=True)
    try:
        # one pass to index every copper polygon (mm) so that other-net copper can
        # be subtracted from this net's outline (R38/R39)
        prim_index: list[dict[str, Any]] = []
        for _p in edb.modeler.primitives:
            try:
                _pts = rp.path_outline(_p)
                _bb = _p.bbox
            except Exception:  # noqa: BLE001
                continue
            if len(_pts) < 3 or not _bb:
                continue
            prim_index.append({
                "net": _p.net.name if getattr(_p, "net", None) else "",
                "bbox": [_bb[0] * 1e3, _bb[1] * 1e3, _bb[2] * 1e3, _bb[3] * 1e3],
                "points": [[q[0] * 1e3, q[1] * 1e3] for q in _pts],
            })
        print(f"  indexed {len(prim_index)} copper polygons")
        for prim in edb.modeler.primitives:
            net = prim.net.name if getattr(prim, "net", None) else ""
            if net not in net_to_pair:
                continue
            if time.monotonic() - t0 > deadline_s:
                print(f"  deadline {deadline_s}s reached, stopping snapshot")
                break
            layer = prim.layer.name if getattr(prim, "layer", None) else ""
            if layer not in REFERENCE_MAP:
                continue
            pid, side = net_to_pair[net]
            core = prim.core
            try:
                cl = core.center_line
                pts = list(getattr(cl, "points", []) or [])
                def _xy(q):
                    if hasattr(q, "x") and hasattr(q, "y"):
                        vx = getattr(q.x, "value", q.x)
                        vy = getattr(q.y, "value", q.y)
                        return float(vx), float(vy)
                    return float(q[0]), float(q[1])
                centre = [[round(x * 1e3, 6), round(y * 1e3, 6)]
                          for x, y in (_xy(q) for q in pts)]
                # drop non-finite vertices (pyedb occasionally yields inf/NaN at
                # arc endpoints); leaving one in makes the buffered polygon explode
                centre = [p for p in centre if math.isfinite(p[0]) and math.isfinite(p[1])]
            except Exception as exc:  # noqa: BLE001
                if skipped < 3:
                    print(f"  centerline error for {net}: {type(exc).__name__}: {exc}")
                centre = []
            if len(centre) < 2:
                skipped += 1
                # a net primitive without a centerline is a pad/padstack, not a trace:
                # pads are modelled as their own objects (independent modelling)
                try:
                    bb = prim.bbox
                except Exception:  # noqa: BLE001
                    bb = None
                if bb:
                    pads.setdefault(layer, []).append({
                        "pair": pid, "side": side, "net": net,
                        "bbox_mm": [round(v * 1e3, 6) for v in bb],
                        "shape": type(prim.core).__name__,
                    })
                continue
            width = 0.0
            try:
                raw = getattr(core, "width", None)
                if raw:
                    text = str(raw).strip().lower()
                    num = float("".join(ch for ch in text if ch.isdigit() or ch in ".-"))
                    width = num * 0.0254 if text.endswith("mil") else (
                        num * 1e-3 if text.endswith("um") else num)
            except Exception:  # noqa: BLE001
                width = 0.0
            outline = rp.path_outline(prim)
            # only a real polygon (>=6 vertices) is a trustworthy baseline; the
            # bbox fallback would silently poison the regression numbers
            good_outline = outline if len(outline) >= 6 else []
            if good_outline and prim_index:
                try:
                    from shapely.geometry import Polygon as _Poly
                    _own = _Poly([[q[0] * 1e3, q[1] * 1e3] for q in good_outline])
                    if not _own.is_valid:
                        _own = _own.buffer(0)
                    _bb = prim.bbox
                    _cut = _other_net_cutouts(
                        prim_index, net,
                        [_bb[0] * 1e3, _bb[1] * 1e3, _bb[2] * 1e3, _bb[3] * 1e3], _own)
                except Exception:  # noqa: BLE001
                    _cut = None
                if _cut is not None and not _cut.is_empty:
                    good_outline = [[float(x) * 1e-3, float(y) * 1e-3]
                                    for x, y in _cut.exterior.coords]
            skel = None
            if USE_SKELETON and good_outline:
                skel, scan_w = scan_centerline([[q[0] * 1e3, q[1] * 1e3] for q in good_outline])
                if skel:
                    src = "skeleton"
                    # keep the authoritative width from the EDB path; the skeleton
                    # only supplies the path (its rail-pair width can under-estimate)
                    centre = skel
            if good_outline and centre:
                # per-vertex validation: every centerline point must sit within
                # half a trace width (+ tolerance) of the copper boundary
                outline_mm = [[p[0] * 1e3, p[1] * 1e3] for p in good_outline]
                tol = width / 2.0 + 0.1
                good = sum(1 for p in centre
                           if max_deviation([p], outline_mm, samples=1) <= tol)
                if good / len(centre) < 0.9:
                    centre = []
            role = "trace"
            src = "edb_centerline"
            skel = None
            if USE_SKELETON and good_outline:
                skel, scan_w = scan_centerline([[q[0] * 1e3, q[1] * 1e3] for q in good_outline])
                if skel:
                    src = "skeleton"
                    # keep the authoritative width from the EDB path; the skeleton
                    # only supplies the path (its rail-pair width can under-estimate)
                    centre = skel
            if USE_POUR_CHECK and good_outline and centre:
                length_mm = polyline_length(centre)
                area_mm2 = polygon_area([[p[0] * 1e3, p[1] * 1e3] for p in good_outline])
                if length_mm <= 0 or (area_mm2 > 5.0 * max(width, 1e-6) * length_mm and area_mm2 > 0.5):
                    # copper much wider than a stroked trace: a pour / plane tie,
                    # not a routed trace -> parameterised as a polygon, not as a line
                    role = "pour"
            if len(centre) < 2:
                continue
            by_layer.setdefault(layer, []).append({
                "pair": pid, "side": side, "net": net,
                "width_mm": round(width, 6),
                "centerline": centre,
                "baseline_outline": [[round(p[0] * 1e3, 6), round(p[1] * 1e3, 6)]
                                     for p in good_outline],
                "baseline_source": "polygon" if good_outline else "unavailable",
                "role": role,
                "centreline_source": src,
            })
    finally:
        edb.close()
    print(f"  snapshot took {time.monotonic() - t0:.1f}s, "
          f"segments={sum(len(v) for v in by_layer.values())}, pads={sum(len(v) for v in pads.values())}")
    return by_layer, pads


def cmd_snapshot(args) -> int:
    pair_nets = rp.load_phy_nets(args.from_phy) if args.from_phy else rp.load_core_nets(args.params, None)
    for name in (n.strip() for n in args.exclude_pairs.split(",") if n.strip()):
        pair_nets.pop(name, None)
    by_layer, pads = _snapshot_from_edb(args.aedb, pair_nets, deadline_s=args.deadline_s)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    for layer, segs in sorted(by_layer.items()):
        pairs = sorted({s["pair"] for s in segs})
        payload = {
            "units": "mm",
            "kind": "parametric",
            "degrees_of_freedom": ["width_mm", "gap_mm", "centerline"],
            "layout_id": f"dsp_{layer.lower()}_lanes_parametric",
            "signal_layer": layer,
            "reference_layers": REFERENCE_MAP[layer],
            "source": str(args.aedb),
            "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "geometry_rule": "copper = offset(centerline, width_mm/2) with miter joins",
            "segments": segs,
            "pads": pads.get(layer, []),
            "summary": {"pairs": len(pairs), "segments": len(segs),
                        "pads": len(pads.get(layer, [])),
                        "widths_mm": sorted({s["width_mm"] for s in segs})},
        }
        path = args.out_dir / f"{payload['layout_id']}.json"
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"wrote {path}  pairs={len(pairs)} segments={len(segs)} "
              f"widths={payload['summary']['widths_mm']}")
    return 0


# ---------------------------------------------------------------- generate ---
def layer_vias(data, layer, nets):
    """Select same-net vias crossing this copper layer, including blind vias."""
    if data["units"] != "mm":
        raise ValueError("Via coordinates must be in mm")
    layers = data["signal_layers"]
    index = layers.index(layer)
    selected = []
    for via in data["vias"]:
        if via["net"] not in nets:
            continue
        lo, hi = sorted(layers.index(via[k]) for k in ("top_layer", "bottom_layer"))
        if lo <= index <= hi:
            pads = data["definitions"][via["padstack"]]["circle_pads_mm"]
            selected.append({**via, "pad_mm": pads.get(layer)})
    return selected


def check_via_contacts(vias, shapes):
    """Measure planar clearance to generated traces only, excluding pads and pours."""
    from shapely.geometry import Point, Polygon

    traces = {}
    for shape in shapes:
        if shape["kind"] == "polygon":
            traces.setdefault(shape["metadata"]["net"], []).append(Polygon(shape["points"]))
    for via in vias:
        if not via["pad_mm"]:
            via["trace_gap_mm"] = None
            continue
        point = Point(via["x_mm"], via["y_mm"])
        distance = min(poly.distance(point) for poly in traces[via["net"]])
        via["trace_gap_mm"] = round(max(0, distance - via["pad_mm"] / 2), 6)


def cmd_generate(args) -> int:
    param = json.loads(args.param.read_text(encoding="utf-8"))
    scale = float(args.width_scale)
    shapes: list[dict[str, Any]] = []
    skipped_stub = 0
    native = param.get("kind") == "allegro_routes"
    if native:
        if args.corner_style != "raw" or args.curve == "spline":
            raise ValueError("Allegro routes already define the exact arcs; use raw polyline mode")
        if __package__:
            from .allegro_routes import centerline, width_changes
        else:
            from allegro_routes import centerline, width_changes
        transitions = width_changes(param["segments"], scale)
    for seg in param["segments"]:
        if not native and args.min_length_mm > 0 and polyline_length(seg["centerline"]) < args.min_length_mm:
            skipped_stub += 1
            continue
        w = seg["width_mm"] * scale
        cl_gen = centerline(seg["start_mm"], seg["route"]) if native else seg["centerline"]
        if args.corner_style == "allegro":
            cl_gen = allegro_corners(cl_gen, w, bend_radius_mm=args.bend_radius_mm, algo=args.smooth_algo)
        poly = offset_polygon(cl_gen, w, curve=args.curve or (
            "spline" if args.corner_style == "smooth" else "polyline"))
        if len(poly) < 3:
            continue
        shapes.append({
            "kind": "polygon", "layer": "cond", "name": f"trace_{seg['pair']}_{seg['side']}",
            "points": poly,
            "metadata": {"net": seg["net"], "role": "trace", "width_mm": round(w, 6),
                         "copper_layer": param["signal_layer"]},
        })
    if args.with_references:
        xs = [p[0] for sh in shapes for p in sh["points"]]
        ys = [p[1] for sh in shapes for p in sh["points"]]
        m = args.margin_mm
        x0, y0 = min(xs) - m, min(ys) - m
        w0, h0 = (max(xs) - min(xs)) + 2 * m, (max(ys) - min(ys)) + 2 * m
        shapes.insert(0, {"kind": "boundary", "layer": "EM_BOUNDARY", "name": "board_outline",
                          "x": round(x0 - 1.0, 6), "y": round(y0 - 1.0, 6),
                          "w": round(w0 + 2.0, 6), "h": round(h0 + 2.0, 6)})
        for ref in param.get("reference_layers", []):
            shapes.append({"kind": "reference_ground_plane", "layer": ref,
                           "name": f"reference_ground_plane_{ref.lower()}",
                           "x": round(x0, 6), "y": round(y0, 6),
                           "w": round(w0, 6), "h": round(h0, 6),
                           "metadata": {"net": "GND", "role": "reference_plane",
                                        "copper_layer": ref, "built_from": "params"}})
    layout = {
        "units": "mm", "kind": "generated",
        "generator": "tools/layout/param_model_lane.py generate",
        "from_params": str(args.param),
        "width_scale": scale,
        "layout_id": f"{param['layout_id']}_gen_w{scale:g}",
        "shapes": shapes,
        "pads": param.get("pads", []),
        "metadata": {"signal_layer": param["signal_layer"],
                     "reference_layers": param["reference_layers"],
                     "note": "copper generated from centerline + width (no baseline outline used)"},
    }
    if native:
        layout["width_changes"] = transitions
        print(f"Allegro width transitions: {len(transitions)}")
    if args.with_vias:
        data = json.loads(args.with_vias.read_text(encoding="utf-8"))
        nets = {s["metadata"]["net"] for s in shapes if s["kind"] == "polygon"}
        layout["vias"] = layer_vias(data, param["signal_layer"], nets)
        layout["metadata"]["via_source"] = str(args.with_vias)
        check_via_contacts(layout["vias"], shapes)
        gaps = [via["trace_gap_mm"] for via in layout["vias"]]
        print(f"matching vias: {len(gaps)}, separated from traces: {sum(bool(g) for g in gaps)}, "
              f"no circular pad: {gaps.count(None)}")
    args.out_layout.parent.mkdir(parents=True, exist_ok=True)
    args.out_layout.write_text(json.dumps(layout, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {args.out_layout}  ({len(shapes)} polygons, width x{scale})")
    if args.out_svg:
        render(layout, args.out_svg, args.out_png)
    return 0


def render(layout: dict[str, Any], out_svg: Path, out_png: Path | None) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon

    fig, ax = plt.subplots(figsize=(9, 8), dpi=160)
    for sh in layout["shapes"]:
        if sh.get("kind") == "reference_ground_plane":
            ax.add_patch(plt.Rectangle((sh["x"], sh["y"]), sh["w"], sh["h"],
                                       facecolor="#dfe3e8", edgecolor="#8f959c",
                                       lw=0.9, alpha=0.75, zorder=0))
            ax.text(sh["x"] + sh["w"] / 2, sh["y"] + sh["h"] / 2, sh["layer"],
                    ha="center", va="center", fontsize=9, color="#4a4f55", zorder=1)
    xs: list[float] = []
    ys: list[float] = []
    for s in layout["shapes"]:
        if s.get("kind") == "reference_ground_plane" or "points" not in s:
            continue
        side = str(s["name"]).rsplit("_", 1)[-1]
        color = "#d62728" if side == "N" else "#1f77b4"
        for p in s["points"]:
            xs.append(float(p[0]))
            ys.append(float(p[1]))
        ax.add_patch(Polygon([(p[0], p[1]) for p in s["points"]], closed=True,
                             facecolor=color, edgecolor=color, lw=0.2,
                             ls="-", alpha=0.95))
    for pad in layout.get("pads", []):
        x0, y0, x1, y1 = pad["bbox_mm"]
        color = "#d62728" if pad["side"] == "N" else "#1f77b4"
        ax.add_patch(plt.Rectangle((x0, y0), x1 - x0, y1 - y0, facecolor=color,
                                   edgecolor="#333333", lw=0.5, alpha=0.55, zorder=5))
        xs += [x0, x1]
        ys += [y0, y1]
    for via in layout.get("vias", []):
        x, y = via["x_mm"], via["y_mm"]
        xs.append(x)
        ys.append(y)
        if via["trace_gap_mm"]:
            ax.plot(x, y, marker="o", ms=6, mfc="none", mec="#b00065", mew=0.8, zorder=9)
        for diameter, color, z in [(via["pad_mm"], "#d99a32", 6),
                                   (via["drill_mm"], "white", 7)]:
            if diameter:
                ax.add_patch(plt.Circle((x, y), diameter / 2, facecolor=color,
                                        edgecolor="#333333", lw=0.3, zorder=z))
        if via["backdrill_diameter_mm"]:
            ax.add_patch(plt.Circle((x, y), via["backdrill_diameter_mm"] / 2,
                                    fill=False, edgecolor="#92278f", ls="--", zorder=8))
    if xs:
        pad = 0.05 * max(max(xs) - min(xs), max(ys) - min(ys), 1e-3)
        ax.set_xlim(min(xs) - pad, max(xs) + pad)
        ax.set_ylim(min(ys) - pad, max(ys) + pad)
    ax.set_aspect("equal")
    ax.set_axisbelow(True)
    ax.grid(True, color="#efefef", lw=0.5)
    ax.set_title(f"parametric model | {layout['layout_id']}\n"
                 f"width scale x{layout.get('width_scale', 1)} | "
                 f"refs {layout['metadata']['reference_layers']}", fontsize=10)
    ax.set_xlabel("x (mm)", fontsize=8)
    ax.set_ylabel("y (mm)", fontsize=8)
    fig.tight_layout()
    out_svg.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_svg, format="svg", bbox_inches="tight")
    print("wrote", out_svg)
    if out_png:
        fig.savefig(out_png, bbox_inches="tight")
        print("wrote", out_png)
    plt.close(fig)


# ----------------------------------------------------------------- regress ---
def cmd_regress(args) -> int:
    param = json.loads(args.param.read_text(encoding="utf-8"))
    worst = 0.0
    worst_seg = None
    n = 0
    for seg in param["segments"]:
        base = seg.get("baseline_outline")
        if not base:
            continue
        cl_ref = seg["centerline"]
        if args.corner_style == "allegro":
            cl_ref = allegro_corners(cl_ref, seg["width_mm"], bend_radius_mm=args.bend_radius_mm, algo=args.smooth_algo)
        gen = offset_polygon(cl_ref, seg["width_mm"], curve=args.curve)
        if len(gen) < 3:
            continue
        dev = max_deviation(gen, base)
        area_err = abs(polygon_area(gen) - polygon_area(base)) / max(polygon_area(base), 1e-12)
        n += 1
        if dev > worst:
            worst, worst_seg = dev, (seg["pair"], seg["side"], round(area_err, 4))
    verdict = "PASS" if worst <= args.tolerance_mm else "FAIL"
    report = {
        "kind": "param_regression", "verdict": verdict,
        "segments_checked": n, "max_deviation_mm": round(worst, 6),
        "tolerance_mm": args.tolerance_mm, "worst_segment": worst_seg,
        "param": str(args.param),
    }
    print(json.dumps(report, ensure_ascii=False))
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print("wrote", args.json)
    return 0 if verdict == "PASS" else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("snapshot", help="EDB outline -> centerline parameters")
    s.add_argument("--aedb", type=Path, required=True)
    s.add_argument("--params", type=Path, default=None)
    s.add_argument("--from-phy", type=Path, default=None)
    s.add_argument("--exclude-pairs", default="")
    s.add_argument("--out-dir", type=Path, required=True)
    s.add_argument("--deadline-s", type=float, default=180.0,
                   help="wall-clock budget for reading the EDB centrelines")
    s.set_defaults(func=cmd_snapshot)

    g = sub.add_parser("generate", help="parameters -> copper polygons")
    g.add_argument("--param", type=Path, required=True)
    g.add_argument("--out-layout", type=Path, required=True)
    g.add_argument("--with-vias", type=Path, help="overlay same-net vias from extract_vias_parametric.py JSON")
    g.add_argument("--out-svg", type=Path, default=None)
    g.add_argument("--out-png", type=Path, default=None)
    g.add_argument("--width-scale", type=float, default=1.0)
    g.add_argument("--smooth-algo", choices=["fillet", "clothoid", "chaikin"], default="clothoid",
                   help="corner smoother: circular fillet (G1), Euler-spiral transition "
                        "(curvature ramp), or Chaikin corner cutting")
    g.add_argument("--bend-radius-mm", type=float, default=0.0,
                   help="radius used to round real corners; 0 = w/2 (Allegro default)")
    g.add_argument("--min-length-mm", type=float, default=0.3,
                   help="skip lane fragments shorter than this (pad-transition stubs, PM-06)")
    g.add_argument("--corner-style", choices=["allegro", "smooth", "raw"], default="raw",
                   help="allegro: drop 20-30um smooth zig-zags and round real corners "
                        "with R=w/2 (Allegro 'convert corner to arc'); smooth: spline")
    g.add_argument("--with-references", action="store_true",
                   help="add the reference planes (from param.reference_layers) to the layout")
    g.add_argument("--margin-mm", type=float, default=1.5,
                   help="plane extent = copper bbox + this margin")
    g.add_argument("--curve", choices=["polyline", "spline"],
                   help="default polyline except for smooth style; spline can overshoot long runs")
    g.set_defaults(func=cmd_generate)

    r = sub.add_parser("regress", help="generated vs baseline deviation")
    r.add_argument("--param", type=Path, required=True)
    r.add_argument("--tolerance-mm", type=float, default=0.002)
    r.add_argument("--curve", choices=["polyline", "spline"], default="polyline")
    r.add_argument("--json", type=Path, default=None)
    r.set_defaults(func=cmd_regress)

    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
