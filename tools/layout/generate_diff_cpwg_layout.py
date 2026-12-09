#!/usr/bin/env python3
"""Generate paired diff-CPWG layout JSON and SVG for the TLF50-001 sub-project.

Topology (see docs/diff_cpwg/00_DESIGN_PROPOSAL.md):
    100 ohm differential CPWG -> 45 deg arc fan-out -> two 50 ohm single-ended
    CPWG branches -> TLF50-001 top launches.

The JSON follows the repo layout schema understood by
``simads.hfss.layout.create_geometry``: ``shapes`` (rect / polygon / via /
reference_ground_plane) plus ``ports``. The copper outlines are hole-free polygons, so the layout can be reloaded
and audited without CAD booleans.

Usage:
    python tools/layout/generate_diff_cpwg_layout.py --out projects/diff_cpwg_tlf50/layout/v003/diff_cpwg_tlf50_v003_layout.json
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC_ROOT = ROOT / "src"
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

from simads.exporters.svg import write_svg
from simads.geometry import Boundary, Layout, Polygon, Port, Rect, Via
from simads.geometry.validation import _distance_point_to_segment, _polygon_contains_point

CONNECTOR_CONFIG = "config/connectors/TLF50-001.json"
CONNECTOR = json.loads((ROOT / CONNECTOR_CONFIG).read_text(encoding="utf-8"))
DEFAULTS = dict(
    w_diff=0.357, s_diff=0.200, g_diff=0.150,
    w50=0.437, g50=0.150,
    l_diff=20.0, r_fan=4.0, pitch=16.0,
    board_l=42.0, board_w=28.0,
    pad_d=0.55, land_id=1.50,
    via_d=0.30, via_pad_d=0.55, via_pitch=0.75, via_edge_margin=0.05,
    via_signal_min_gap=0.05, via_via_min_gap=0.15, via_row_spacing=0.0, band_w=3.0,
    h=0.203, cu_t=0.035,
)


def y_center(sign: float, x: float, p: dict) -> float:
    y0 = p["s_diff"] / 2 + p["w_diff"] / 2
    x_arc_end = p["l_diff"] + p["r_fan"] * math.sin(math.radians(45))
    y_arc_end = y0 + p["r_fan"] * (1 - math.cos(math.radians(45)))
    if x <= p["l_diff"]:
        return sign * y0
    if x <= x_arc_end:
        dx = x - p["l_diff"]
        return sign * (y0 + p["r_fan"] - math.sqrt(p["r_fan"] ** 2 - dx ** 2))
    y = y_arc_end + (x - x_arc_end)
    return sign * min(y, p["pitch"] / 2)


def width_at(x: float, p: dict, taper: bool) -> float:
    x_arc_end = p["l_diff"] + p["r_fan"] * math.sin(math.radians(45))
    if not taper or x <= p["l_diff"]:
        return p["w_diff"]
    if x >= x_arc_end:
        return p["w50"]
    t = (x - p["l_diff"]) / (x_arc_end - p["l_diff"])
    width = p["w_diff"] + (p["w50"] - p["w_diff"]) * t
    # The split initially opens quadratically. Bound the taper until the
    # centerlines have separated enough to keep the differential gap.
    return min(width, 2 * y_center(1, x, p) - p["s_diff"])


def gap_at(x: float, p: dict) -> float:
    return p["g_diff"] if x <= p["l_diff"] else p["g50"]


def sample(sign: float, x0: float, x1: float, p: dict, step: float = 0.15):
    n = max(2, math.ceil((x1 - x0) / step))
    xs = {x0 + (x1 - x0) * i / n for i in range(n + 1)}
    arc_end = p["l_diff"] + p["r_fan"] * math.sin(math.pi / 4)
    xs.update(x for x in (p["l_diff"], arc_end) if x0 < x < x1)
    return [(x, y_center(sign, x, p)) for x in sorted(xs)]


def normals(pts, p):
    """Return analytic normals for the constant-slope and circular fanout."""
    result = []
    sign = 1.0 if pts[0][1] >= 0 else -1.0
    arc_end = p["l_diff"] + p["r_fan"] * math.sin(math.radians(45))
    for x, _ in pts:
        if x <= p["l_diff"]:
            slope = 0.0
        elif x < arc_end:
            dx = x - p["l_diff"]
            slope = dx / math.sqrt(p["r_fan"] ** 2 - dx ** 2)
        else:
            slope = 1.0
        length = math.hypot(slope, 1.0)
        result.append((-sign * slope / length, 1.0 / length))
    return result


def offset_points(pts, distance_fn, p):
    return [(x + nx * distance_fn(x), y + ny * distance_fn(x))
            for (x, y), (nx, ny) in zip(pts, normals(pts, p))]


def trace_polygon(pts, w_fn, p):
    nr = normals(pts, p)
    up = [(x + nx * w_fn(x) / 2, y + ny * w_fn(x) / 2) for (x, y), (nx, ny) in zip(pts, nr)]
    dn = [(x - nx * w_fn(x) / 2, y - ny * w_fn(x) / 2) for (x, y), (nx, ny) in zip(pts, nr)]
    return [[round(px, 4), round(py, 4)] for px, py in up + dn[::-1]]


def disc(cx, cy, r, n=32):
    pts = [[round(cx + r * math.cos(2 * math.pi * i / n), 4),
            round(cy + r * math.sin(2 * math.pi * i / n), 4)] for i in range(n)]
    return pts


def trim_at_circle(points, center, radius):
    """End an incoming clearance edge exactly where it enters the pad keepout."""
    cx, cy = center
    trimmed = [points[0]]
    for start, end in zip(points, points[1:]):
        if math.hypot(end[0] - cx, end[1] - cy) >= radius:
            trimmed.append(end)
            continue
        dx, dy = end[0] - start[0], end[1] - start[1]
        ox, oy = start[0] - cx, start[1] - cy
        a = dx * dx + dy * dy
        b = 2 * (ox * dx + oy * dy)
        c = ox * ox + oy * oy - radius * radius
        t = (-b - math.sqrt(max(0.0, b * b - 4 * a * c))) / (2 * a)
        trimmed.append((start[0] + t * dx, start[1] + t * dy))
        return trimmed
    raise ValueError("The feed clearance must enter the launch pad keepout")


def arc_points(center, radius, start_angle, end_angle):
    span = end_angle - start_angle
    steps = max(1, math.ceil(abs(span) / (math.pi / 96)))
    return [(center[0] + radius * math.cos(start_angle + span * i / steps),
             center[1] + radius * math.sin(start_angle + span * i / steps))
            for i in range(steps + 1)]


def trim_polyline_at_y(points, target_y):
    if points[0][1] >= target_y:
        return points
    for i, (start, end) in enumerate(zip(points, points[1:])):
        if start[1] < target_y <= end[1]:
            t = (target_y - start[1]) / (end[1] - start[1])
            crossing = (start[0] + t * (end[0] - start[0]), target_y)
            return [crossing] + points[i + (2 if t == 1 else 1):]
    raise ValueError("The fanout inner edges never open a center-ground corridor")


def coplanar_ground(pts, p, taper, rules, x_pad):
    """Return simple, hole-free ground polygons for the top copper layer."""
    # Guard the sampled normal offsets and the 4-decimal output grid.
    margin = 0.003
    y_pad = p["pitch"] / 2
    center = (x_pad, y_pad)
    keepout = max(p["land_id"] / 2, p["pad_d"] / 2 + rules["launch_gap_mm"])
    radius = (keepout + margin) / math.cos(math.pi / 96)
    clearance = lambda x: width_at(x, p, taper) / 2 + gap_at(x, p) + margin
    outer = trim_at_circle(offset_points(pts, clearance, p), center, radius)
    inner = trim_at_circle(offset_points(pts, lambda x: -clearance(x), p), center, radius)
    center_top = trim_polyline_at_y(inner, 0.0)
    # From the right seam, take the upper route even if the tilted feed's
    # outer clearance edge meets the keepout below the pad centerline.
    outer_angle = math.atan2(outer[-1][1] - y_pad, outer[-1][0] - x_pad) % math.tau
    inner_angle = math.atan2(center_top[-1][1] - y_pad, center_top[-1][0] - x_pad)
    join_x, board_top = x_pad + radius, p["board_w"] / 2

    upper = ([(0.0, board_top), (p["board_l"], board_top),
              (p["board_l"], y_pad), (join_x, y_pad)]
             + arc_points(center, radius, 0.0, outer_angle)[1:]
             + list(reversed(outer[:-1])))
    lower = [(x, -y) for x, y in reversed(upper)]
    middle = (center_top + arc_points(center, radius, inner_angle, 0.0)[1:]
              + [(p["board_l"], y_pad), (p["board_l"], -y_pad), (join_x, -y_pad)]
              + arc_points((x_pad, -y_pad), radius, 0.0, -inner_angle)[1:]
              + [(x, -y) for x, y in reversed(center_top[1:-1])])
    # Polygon order is independent of the signal tag. Give the same names to
    # the mirrored pours after the symmetric geometry has passed validation.
    return {name: [[round(x, 4), round(y, 4)] for x, y in polygon]
            for name, polygon in (("gnd_top_outer_p", upper),
                                  ("gnd_top_outer_n", lower), ("gnd_top_center", middle))}


def ground_boundary(grounds):
    """Keep the edges of the copper union, excluding the shared launch seams."""
    edges = set()
    for points in grounds:
        for start, end in zip(points, points[1:] + points[:1]):
            edge = tuple(sorted((tuple(start), tuple(end))))
            if edge in edges:
                edges.remove(edge)
            else:
                edges.add(edge)
    return edges


def via_fits_ground(x, y, radius, grounds, boundary):
    return (any(_polygon_contains_point(poly, x, y) for poly in grounds)
            and all(_distance_point_to_segment(x, y, *start, *end) >= radius + 0.0002
                    for start, end in boundary))


def via_stations(points, pitch):
    """Space stations by length along the offset path, including both ends."""
    lengths = [0.0]
    for start, end in zip(points, points[1:]):
        lengths.append(lengths[-1] + math.dist(start, end))
    # Allow for chord shortening and coordinate rounding between stations.
    intervals = int(lengths[-1] / (pitch + 0.001))
    if not intervals:
        raise ValueError("Not enough room for both endpoints of the via fence")
    output = [points[0]]
    segment = 1
    for i in range(1, intervals):
        distance = lengths[-1] * i / intervals
        while lengths[segment] < distance:
            segment += 1
        t = (distance - lengths[segment - 1]) / (lengths[segment] - lengths[segment - 1])
        start, end = points[segment - 1], points[segment]
        output.append(tuple(a + t * (b - a) for a, b in zip(start, end)))
    return output + [points[-1]]


def ground_via_fence(points, p, rules, x_pad):
    """Fence both CPWG edges and U-wrap the connector signal land.

    Hole locations are deliberately calculated from the wider of the compared
    single-ended traces, so straight-width and taper variants share identical
    GND stitching. The launch wrap follows the signal-pad ground opening,
    independent of the connector body diameter.
    """
    center = (x_pad, p["pitch"] / 2)
    pitch = p["via_pitch"]
    via_radius = p["via_pad_d"] / 2
    launch_radius = rules["via_launch_radius_mm"]

    def offset(x):
        shared_width = max(width_at(x, p, False), width_at(x, p, True))
        return shared_width / 2 + gap_at(x, p) + via_radius + p["via_edge_margin"]

    def fence_row(row_offset, first_outer=None):
        radius = launch_radius + row_offset
        outer = offset_points(points, lambda x: offset(x) + row_offset, p)
        inner = offset_points(points, lambda x: -offset(x) - row_offset, p)
        start_x = max(via_radius + 0.001, pitch / 2)
        staggered = []
        if first_outer is not None:
            # Keep half-station phase on the common straight, then resample
            # the remaining offset curve by its own length.
            staggered = [((a[0] + b[0]) / 2, outer[0][1])
                         for a, b in zip(first_outer, first_outer[1:])
                         if b[0] <= p["l_diff"]]
            if not staggered:
                raise ValueError("Not enough parallel feed length to stagger the via rows")
            start_x = staggered[-1][0]
        outer = [(start_x, outer[0][1])] + [point for point in outer if point[0] > start_x]
        outer_row = staggered[:-1] + via_stations(trim_at_circle(outer, center, radius), pitch)
        first_inner_y = (rules["via_min_center_spacing_mm"] + 0.002) / 2
        if row_offset:
            # Open the mirrored center fences further before starting row 2.
            first_inner_y += pitch / 2
        inner_path = trim_polyline_at_y(inner, first_inner_y)
        inner_row = via_stations(trim_at_circle(inner_path, center, radius), pitch)

        angle = lambda point: math.atan2(point[1] - center[1], point[0] - center[0])
        inner_angle, outer_angle = angle(inner_row[-1]), angle(outer_row[-1])
        # Route the wrap around the land, leaving the feed opening clear.
        span = (outer_angle - inner_angle) % math.tau
        if span <= math.pi:
            span += math.tau
        ring = via_stations(arc_points(center, radius, inner_angle, inner_angle + span), pitch)
        ring[0], ring[-1] = inner_row[-1], outer_row[-1]
        return outer_row, inner_row, ring

    outer_row, inner_row, ring = fence_row(0.0)

    transition_spacing = rules["via_min_center_spacing_mm"] + 0.002
    first_x, first_y = inner_row[0]
    transition = None
    if first_y < transition_spacing:
        transition_x = first_x - math.sqrt(transition_spacing**2 - first_y**2)
        if transition_x >= p["via_pad_d"] / 2 + 0.001:
            transition = (transition_x, 0.0)
            inner_row.insert(0, transition)

    row2 = fence_row(p["via_row_spacing"], outer_row) if p["via_row_spacing"] else None
    fork_fill_x = None
    if row2:
        upper = row2[1][0]
        lower = (upper[0], -upper[1])
        fork_fill_x = round(upper[0] - 1.15 * pitch, 4)
        candidates = [i for i, point in enumerate(inner_row) if point[1] > 0]
        station = min(candidates, key=lambda i: abs(inner_row[i][0] - fork_fill_x))
        # Move the nearest inner-row station toward the fork, leaving room for
        # three transverse vias in the gap between the two staggered rows.
        inner_row[station] = (fork_fill_x, pitch)

    paths = {}
    groups = {}
    def add_row(rows, suffix=""):
        for tag, sign in (("p", 1), ("n", -1)):
            for role, row in zip(("outer", "inner", "launch"), rows):
                name = f"{role}_{tag}{suffix}"
                path = [(round(x, 4), round(sign * y, 4)) for x, y in row]
                paths[name] = path
                for point in path:
                    groups.setdefault(point, set()).add(name)

    add_row((outer_row, inner_row, ring))
    if p["via_row_spacing"]:
        first_row_points = set(groups)
        add_row(row2, "_row2")
        if any(name.endswith("_row2") for point in first_row_points for name in groups[point]):
            raise ValueError("The two via rows share a station")
        upper, lower = paths["inner_p_row2"][0], paths["inner_n_row2"][0]
        bridge = (round((upper[0] + lower[0]) / 2, 4), 0.0)
        fork_points = [(fork_fill_x, pitch), (fork_fill_x, 0.0), (fork_fill_x, -pitch)]
        if any(math.dist(a, b) < rules["via_min_center_spacing_mm"] - 0.0001
               for a, b in zip(fork_points, fork_points[1:])):
            raise ValueError("The fork-throat via fill violates via spacing")
        row2_bridge = [upper, bridge, lower]
        for point in row2_bridge:
            groups.setdefault(point, set()).add("inner_bridge_row2")
        paths["inner_bridge_row2"] = row2_bridge
        groups.setdefault(fork_points[1], set()).add("inner_fork_fill")
        paths["inner_fork_fill"] = fork_points
        groups.setdefault(fork_points[1], set()).add("inner_fork_link")
        groups.setdefault(bridge, set()).add("inner_fork_link")
        paths["inner_fork_link"] = [fork_points[1], bridge]
    return groups, paths


def _cross(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _segments_intersect(a, b, c, d):
    for axis in (0, 1):
        if max(min(a[axis], b[axis]), min(c[axis], d[axis])) > min(max(a[axis], b[axis]), max(c[axis], d[axis])) + 1e-12:
            return False
    ab_c, ab_d = _cross(a, b, c), _cross(a, b, d)
    cd_a, cd_b = _cross(c, d, a), _cross(c, d, b)
    if ab_c * ab_d < 0 and cd_a * cd_b < 0:
        return True
    return any(abs(value) <= 1e-12 and
               min(start[0], end[0]) - 1e-12 <= point[0] <= max(start[0], end[0]) + 1e-12 and
               min(start[1], end[1]) - 1e-12 <= point[1] <= max(start[1], end[1]) + 1e-12
               for value, start, end, point in (
                   (ab_c, a, b, c), (ab_d, a, b, d),
                   (cd_a, c, d, a), (cd_b, c, d, b)))


def polygon_is_simple(points):
    if len(points) < 3 or len(set(map(tuple, points))) < 3:
        return False
    edges = list(zip(points, points[1:] + points[:1]))
    count = len(edges)
    for i, (a, b) in enumerate(edges):
        if a == b:
            return False
        for j in range(i + 1, count):
            if j == i + 1 or (i == 0 and j == count - 1):
                continue
            if _segments_intersect(a, b, *edges[j]):
                return False
    return True


def polygon_gap(poly_a, poly_b):
    edges_a = list(zip(poly_a, poly_a[1:] + poly_a[:1]))
    edges_b = list(zip(poly_b, poly_b[1:] + poly_b[:1]))
    def bounds(edges):
        return [(a, b, min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1]))
                for a, b in edges]

    minimum = math.inf
    edges_b = bounds(edges_b)
    for a, b, ax0, ax1, ay0, ay1 in bounds(edges_a):
        for c, d, bx0, bx1, by0, by1 in edges_b:
            if max(bx0 - ax1, ax0 - bx1, by0 - ay1, ay0 - by1) > minimum:
                continue
            if _segments_intersect(a, b, c, d):
                return 0.0
            minimum = min(minimum,
                          _distance_point_to_segment(*a, *c, *d),
                          _distance_point_to_segment(*b, *c, *d),
                          _distance_point_to_segment(*c, *a, *b),
                          _distance_point_to_segment(*d, *a, *b))
    if _polygon_contains_point(poly_a, *poly_b[0]) or _polygon_contains_point(poly_b, *poly_a[0]):
        return 0.0
    return minimum


def validate_geometry(shapes, p, rules, via_paths):
    polygons = {shape["name"]: shape["points"] for shape in shapes if shape["kind"] == "polygon"}
    invalid = [name for name, points in polygons.items() if not polygon_is_simple(points)]
    if invalid:
        raise ValueError(f"Self-intersecting or degenerate polygons: {', '.join(invalid)}")
    ground_polygons = [shape["points"] for shape in shapes
                       if shape["kind"] == "polygon" and
                       shape.get("metadata", {}).get("net") == "GND"]
    signal_names = ("trace_p", "trace_n", "pad_p", "pad_n")
    signal_polygons = [polygons[name] for name in signal_names]
    trace_gap = min(polygon_gap(polygons[a], polygons[b])
                    for a in ("trace_p", "pad_p") for b in ("trace_n", "pad_n"))
    if trace_gap < p["s_diff"] - 0.0001:
        raise ValueError(f"Signal geometry overlap or insufficient separation: {trace_gap:.4f} mm")
    measured_gap = min(polygon_gap(signal, ground)
                       for signal in signal_polygons for ground in ground_polygons)
    if measured_gap < min(rules["diff_gap_mm"], rules["se_gap_mm"], rules["launch_gap_mm"]) - 0.0001:
        raise ValueError(f"Signal-to-ground clearance is below rule: {measured_gap:.4f} mm")
    vias = [shape for shape in shapes if shape["kind"] == "via"]
    boundary = ground_boundary(ground_polygons)
    centers = {(via["x"], via["y"]) for via in vias}
    if any(point not in centers for path in via_paths.values() for point in path):
        raise ValueError("A via fence station is missing from the layout")
    for via in vias:
        if not via_fits_ground(via["x"], via["y"], via["pad_diameter"] / 2, ground_polygons, boundary):
            raise ValueError(f"Via pad does not fit inside ground copper: {via['name']} at {via['x']}, {via['y']}")
        via_radius = via["pad_diameter"] / 2
        for signal in signal_polygons:
            clearance = min(_distance_point_to_segment(via["x"], via["y"], *start, *end)
                            for start, end in zip(signal, signal[1:] + signal[:1])) - via_radius
            if _polygon_contains_point(signal, via["x"], via["y"]):
                clearance = -via_radius
            if clearance < p["via_signal_min_gap"] - 0.0001:
                raise ValueError(f"Via pad {via['name']} is too close to signal copper: {clearance:.4f} mm")
    for suffix in (("", "_row2") if p["via_row_spacing"] else ("",)):
        for tag in ("p", "n"):
            ring = via_paths[f"launch_{tag}{suffix}"]
            if (len(ring) < 3 or ring[0] != via_paths[f"inner_{tag}{suffix}"][-1]
                    or ring[-1] != via_paths[f"outer_{tag}{suffix}"][-1]):
                raise ValueError(f"Launch {tag}{suffix} via arc must meet both feed fences")
    maximum_via_gap = max(math.dist(start, end) for path in via_paths.values()
                          for start, end in zip(path, path[1:]))
    if maximum_via_gap > rules["via_fence_max_step_mm"]:
        raise ValueError(f"Ground via fence has a gap: {maximum_via_gap:.4f} mm")
    board_x0, board_x1 = -2.0, p["board_l"]
    board_y = p["board_w"] / 2
    outside_board = [via["name"] for via in vias
                     if via["x"] - via["pad_diameter"] / 2 < board_x0
                     or via["x"] + via["pad_diameter"] / 2 > board_x1
                     or abs(via["y"]) + via["pad_diameter"] / 2 > board_y]
    if outside_board:
        raise ValueError(f"Ground via pads exceed the board boundary: {outside_board[0]}")
    minimum_via_spacing = min((math.dist((a["x"], a["y"]), (b["x"], b["y"]))
                               for i, a in enumerate(vias) for b in vias[i + 1:]), default=math.inf)
    if minimum_via_spacing < rules["via_min_center_spacing_mm"] - 0.0001:
        raise ValueError(f"Ground vias violate minimum center spacing: {minimum_via_spacing:.4f} mm")
    minimum_pad_gap = minimum_via_spacing - p["via_pad_d"]
    if minimum_pad_gap < p["via_via_min_gap"] - 0.0001:
        raise ValueError(f"Ground via pads overlap or violate copper gap: {minimum_pad_gap:.4f} mm")
    return {
        "status": "passed",
        "simple_polygon_count": len(polygons),
        "signal_ground_min_gap_mm": round(measured_gap, 4),
        "signal_pair_min_gap_mm": round(trace_gap, 4),
        "ground_via_count": len(vias),
        "ground_via_min_center_spacing_mm": round(minimum_via_spacing, 4),
        "ground_via_pad_min_gap_mm": round(minimum_pad_gap, 4),
        "ground_via_signal_pad_min_gap_mm": round(min(
            _distance_point_to_segment(v["x"], v["y"], *a, *b) - v["pad_diameter"] / 2
            for v in vias for name in signal_names for a, b in zip(polygons[name], polygons[name][1:] + polygons[name][:1])
        ), 4),
        "ground_via_max_fence_step_mm": round(maximum_via_gap, 4),
        "ground_via_count_by_path": {name: len(path) for name, path in via_paths.items()},
    }


def build(p: dict, taper: bool) -> dict:
    p = {**DEFAULTS, **p}
    p.pop("via_ring_r", None)
    p.pop("land_od", None)
    shapes = []
    x_pad = p["l_diff"] + p["r_fan"] * math.sin(math.radians(45)) + (p["pitch"] / 2 - (
        p["s_diff"] / 2 + p["w_diff"] / 2 + p["r_fan"] * (1 - math.cos(math.radians(45)))))
    x_arc_end = p["l_diff"] + p["r_fan"] * math.sin(math.radians(45))

    shapes.append({"kind": "boundary", "layer": "EM_BOUNDARY", "name": "board_outline",
                   "x": -2.0, "y": -p["board_w"] / 2, "w": p["board_l"] + 2.0, "h": p["board_w"]})
    shapes.append({"kind": "reference_ground_plane", "layer": "GND_L2", "name": "gnd_l2",
                   "x": -2.0, "y": -p["board_w"] / 2, "w": p["board_l"] + 2.0, "h": p["board_w"],
                   "metadata": {"net": "GND"}})

    rules = {
        "differential_ground": "shared_outer_ground",
        "fanout_ground": "center_ground_only_outside_both_signal_keepouts",
        "ground_extent": "board_from_input_to_right_edge",
        "diff_gap_mm": p["g_diff"],
        "se_gap_mm": p["g50"],
        "launch_gap_mm": p["g50"],
        "via_launch_radius_mm": (max(p["land_id"] / 2, p["pad_d"] / 2 + p["g50"])
                                 + p["via_pad_d"] / 2 + p["via_edge_margin"]),
        "via_min_center_spacing_mm": max(p["via_pitch"], p["via_pad_d"] + p["via_via_min_gap"]),
        "via_fence_max_step_mm": 1.20 * p["via_pitch"],
    }
    if any(not math.isfinite(value) or value <= 0 for key, value in p.items() if key != "via_row_spacing"):
        raise ValueError("All layout dimensions must be positive")
    if not math.isfinite(p["via_row_spacing"]) or p["via_row_spacing"] < 0:
        raise ValueError("Via row spacing must be nonnegative")
    if p["via_pad_d"] < p["via_d"]:
        raise ValueError("Via pad diameter must be greater than or equal to drill diameter")
    pin_diameter = CONNECTOR["dimensions_mm"]["center_contact_diameter"]["mm"]
    if p["pad_d"] < pin_diameter:
        raise ValueError(f"Signal pad must cover the connector pin diameter ({pin_diameter:.2f} mm)")
    launch_extent = rules["via_launch_radius_mm"] + p["via_pad_d"] / 2 + p["via_row_spacing"]
    if p["pitch"] <= 2 * launch_extent or p["board_w"] <= p["pitch"] + 2 * launch_extent:
        raise ValueError("Launch ground fences must fit on the board without overlap")
    if x_pad + launch_extent >= p["board_l"]:
        raise ValueError("Launch ground fences must fit before the right board edge")
    if p["via_pitch"] < p["via_pad_d"] + p["via_via_min_gap"]:
        raise ValueError("Via pitch must accommodate pads and the required copper gap")
    if p["pitch"] / 2 <= y_center(1, x_arc_end, p):
        raise ValueError("Launch pitch must allow the complete 45 degree fanout")

    positive_pts = sample(1, 0.0, x_pad, p, step=0.05)
    grounds = coplanar_ground(positive_pts, p, taper, rules, x_pad)
    for name, points in grounds.items():
        shapes.append({"kind": "polygon", "layer": "cond", "name": name,
                       "points": points, "metadata": {"net": "GND", "role": "coplanar_ground"}})
    for sign in (+1, -1):
        tag = "p" if sign > 0 else "n"
        pts = [(x, sign * y) for x, y in positive_pts]
        shapes.append({"kind": "polygon", "layer": "cond", "name": f"trace_{tag}",
                       "points": trace_polygon(pts, lambda x: width_at(x, p, taper), p),
                       "metadata": {"net": f"SIG_{tag}"}})
        shapes.append({"kind": "polygon", "layer": "cond", "name": f"pad_{tag}",
                       "points": disc(x_pad, sign * p["pitch"] / 2, p["pad_d"] / 2, n=96),
                       "metadata": {"net": f"SIG_{tag}"}})

    via_groups, via_paths = ground_via_fence(positive_pts, p, rules, x_pad)
    via_names = {point: f"gvia_{vid}" for vid, point in enumerate(via_groups, 1)}
    for (vx, vy), groups in via_groups.items():
        shapes.append({"kind": "via", "layer": "cond", "name": via_names[vx, vy],
                       "x": vx, "y": vy, "diameter": p["via_d"], "pad_diameter": p["via_pad_d"],
                       "metadata": {"net": "GND", "fence_paths": sorted(groups)}})

    validation = validate_geometry(shapes, p, rules, via_paths)
    ports = []
    y0 = p["s_diff"] / 2 + p["w_diff"] / 2
    ports.append({"name": "P1_T1", "number": 1, "x": 0.0, "y": y0, "width": p["w_diff"],
                  "layer": "cond", "orientation_deg": 180.0, "reference": None,
                  "kind": "port", "metadata": {"group": "DIFF_P1"}})
    ports.append({"name": "P1_T2", "number": 2, "x": 0.0, "y": -y0, "width": p["w_diff"],
                  "layer": "cond", "orientation_deg": 180.0, "reference": None,
                  "kind": "port", "metadata": {"group": "DIFF_P1"}})
    ports.append({"name": "P2", "number": 3, "x": x_pad, "y": p["pitch"] / 2, "width": 0.0,
                  "layer": "cond", "orientation_deg": 45.0, "reference": None,
                  "kind": "port", "metadata": {"group": "LAUNCH_J1"}})
    ports.append({"name": "P3", "number": 4, "x": x_pad, "y": -p["pitch"] / 2, "width": 0.0,
                  "layer": "cond", "orientation_deg": -45.0, "reference": None,
                  "kind": "port", "metadata": {"group": "LAUNCH_J2"}})

    for port, primitive in zip(ports, ("trace_p", "trace_n", "pad_p", "pad_n")):
        points = next(shape["points"] for shape in shapes if shape["name"] == primitive)
        if port["number"] <= 2:
            edge = next(i for i, (x, _) in enumerate(points) if x == 0 and points[(i + 1) % len(points)][0] == 0)
        else:
            # Use the outer edge of the signal pad as the PCB-only launch reference plane.
            edge = 0  # disc() starts at the pad's +X extremity.
            first, second = points[edge], points[edge + 1]
            port["x"] = (first[0] + second[0]) / 2
            port["y"] = (first[1] + second[1]) / 2
            port["orientation_deg"] = math.degrees(math.atan2(first[0] - second[0], second[1] - first[1]))
            port["width"] = math.dist(first, second)
        port["metadata"]["hfss"] = {"type": "edge-gap", "primitive": primitive, "edge": edge}

    dimensions = CONNECTOR["dimensions_mm"]
    return {
        "units": "mm",
        "metadata": {
            "hfss": {"differential_pairs": [{
                "name": "DIFF_P1", "common_name": "COMMON_P1",
                "positive": "P1_T1", "negative": "P1_T2",
                "differential_reference_ohm": 100, "common_reference_ohm": 25,
            }]},
            "layout_id": "diff_cpwg_tlf50_v1",
            "stackup_id": "RO4003C_8MIL_2L",
            "generator": "tools/layout/generate_diff_cpwg_layout.py",
            "intended_use": "electromagnetic_simulation",
            "geometry_validation_scope": "planar geometry checks only; no RF solve implied",
            "variant": "taper" if taper else "straight_width",
            "topology": "differential_cpwg_to_dual_single_ended_launch",
            "geometry_rules": rules,
            "features": [
                {"type": "differential_pair", "signal_nets": ["SIG_p", "SIG_n"],
                 "x_start_mm": 0.0, "x_end_mm": p["l_diff"]},
                {"type": "symmetric_fanout", "signal_nets": ["SIG_p", "SIG_n"],
                 "x_start_mm": p["l_diff"], "x_end_mm": round(x_pad, 4)},
                {"type": "cpwg_to_coax_transition", "connector_id": CONNECTOR["connector_id"],
                 "interface_mode": "50_ohm_coaxial", "signal_layer": "cond",
                 "reference_ground_layer": "GND_L2", "launch_signal_pad_shape": "pad_p",
                 "launch_ground_copper": ["gnd_top_outer_p", "gnd_top_center"],
                 "ground_via_path": "launch_p", "x_mm": round(x_pad, 4),
                 "y_mm": p["pitch"] / 2},
                {"type": "cpwg_to_coax_transition", "connector_id": CONNECTOR["connector_id"],
                 "interface_mode": "50_ohm_coaxial", "signal_layer": "cond",
                 "reference_ground_layer": "GND_L2", "launch_signal_pad_shape": "pad_n",
                 "launch_ground_copper": ["gnd_top_outer_n", "gnd_top_center"],
                 "ground_via_path": "launch_n", "x_mm": round(x_pad, 4),
                 "y_mm": -p["pitch"] / 2},
                {"type": "coax_launch", "signal_net": "SIG_p", "pad_shape": "pad_p",
                 "x_mm": round(x_pad, 4), "y_mm": p["pitch"] / 2, "via_fence_path": "launch_p"},
                {"type": "coax_launch", "signal_net": "SIG_n", "pad_shape": "pad_n",
                 "x_mm": round(x_pad, 4), "y_mm": -p["pitch"] / 2, "via_fence_path": "launch_n"},
                {"type": "ground_via_fence",
                 "paths": {name: [via_names[point] for point in row] for name, row in via_paths.items()}},
            ],
            "params": p,
            "x_pad_mm": round(x_pad, 4),
            "x_arc_end_mm": round(x_arc_end, 4),
            "suppress_default_reference_ground_plane": True,
            "geometry_validation": validation,
            "feature_parameters": {
                "differential_pair": {"width_mm": p["w_diff"], "gap_mm": p["s_diff"], "ground_clearance_mm": p["g_diff"]},
                "fanout": {"radius_mm": p["r_fan"], "pitch_mm": p["pitch"], "symmetric": True},
                "single_ended_branches": {
                    "width_mm": p["w50"] if taper else p["w_diff"],
                    "target_width_mm": p["w50"],
                    "gap_mm": p["g50"],
                    "width_strategy": "linear_taper_to_w50" if taper else "hold_w_diff",
                    "taper": taper,
                },
                "launch": {
                    "connector_id": CONNECTOR["connector_id"],
                    "connector_config": CONNECTOR_CONFIG,
                    "outline_pdf": CONNECTOR["source"]["outline_pdf"],
                    "pin_diameter_mm": dimensions["center_contact_diameter"]["mm"],
                    "connector_ground_ring_inner_diameter_mm": dimensions["grounding_ring_id"]["mm"],
                    "connector_ground_ring_outer_diameter_mm": dimensions["grounding_ring_od"]["mm"],
                    "pad_diameter_mm": p["pad_d"],
                    "connector_ground_contact_ring_diameter_mm": dimensions["grounding_ring_od"]["mm"],
                    "pcb_land_opening_diameter_mm": p["land_id"],
                    "ground_clearance_mm": rules["launch_gap_mm"],
                },
                "ground_via_fence": {
                    "row_count": 2 if p["via_row_spacing"] else 1,
                    "row_spacing_mm": p["via_row_spacing"],
                    "parallel_feed_stagger_fraction": 0.5 if p["via_row_spacing"] else 0.0,
                    "drill_diameter_mm": p["via_d"],
                    "pad_diameter_mm": p["via_pad_d"],
                    "pitch_mm": p["via_pitch"],
                    "minimum_center_spacing_mm": rules["via_min_center_spacing_mm"],
                    "minimum_pad_edge_gap_mm": p["via_via_min_gap"],
                    "minimum_signal_edge_gap_mm": p["via_signal_min_gap"],
                    "maximum_path_step_mm": rules["via_fence_max_step_mm"],
                    "launch_wrap_centerline_radius_mm": round(rules["via_launch_radius_mm"], 4),
                    **({"launch_wrap_row2_centerline_radius_mm": round(
                        rules["via_launch_radius_mm"] + p["via_row_spacing"], 4)} if p["via_row_spacing"] else {}),
                    "connector_ground_ring_od_mm": dimensions["grounding_ring_od"]["mm"],
                    "layout_note": "Track the CPWG signal clearance and wrap the launch land, leaving the feed opening clear.",
                },
            },
            "note": "Geometry is generated from topology features and parameter rules. Ground copper is split into simple polygons because this layout schema has no polygon-hole primitive.",
        },
        "shapes": shapes,
        "ports": ports,
    }


def write_layout_svg(layout: dict, path: Path) -> None:
    """Render L1 and L2 separately, using the repository SVG exporter."""
    shape_types = {
        "boundary": Boundary, "reference_ground_plane": Rect,
        "rect": Rect, "polygon": Polygon, "via": Via,
    }
    namespace = "http://www.w3.org/2000/svg"
    ET.register_namespace("", namespace)
    document = ET.Element(f"{{{namespace}}}svg", width="1200")
    fence = layout["metadata"].get("feature_parameters", {}).get("ground_via_fence", {})
    staggered = fence.get("row_count") == 2
    panel_y = 0.0
    with tempfile.TemporaryDirectory(prefix="diff_cpwg_svg_") as temporary:
        for layer, label in (("cond", "L1 TOP"), ("GND_L2", "L2 GND_L2")):
            shapes = []
            for shape in layout["shapes"]:
                kind = shape["kind"]
                if shape["layer"] != layer and kind not in ("boundary", "via"):
                    continue
                review_shape = dict(shape)
                metadata = shape.get("metadata", {})
                if kind == "via":
                    paths = metadata["fence_paths"]
                    if staggered:
                        if any(name in ("inner_fork_fill", "inner_fork_link") for name in paths):
                            review_shape["layer"] = "fork_fill"
                        else:
                            review_shape["layer"] = "fence_row2" if any(name.endswith("_row2") for name in paths) else "fence_via"
                    else:
                        review_shape["layer"] = "launch_via" if any(name.startswith("launch_") for name in paths) else "fence_via"
                elif metadata.get("net", "").startswith("SIG_"):
                    review_shape["layer"] = "signal"
                shapes.append(shape_types[kind](**review_shape))
            geometry = Layout(
                layout_id=layout["metadata"]["layout_id"], shapes=shapes,
                ports=[Port(**port) for port in layout.get("ports", [])] if layer == "cond" else [],
                metadata=layout["metadata"],
            )
            panel_path = Path(temporary) / f"{layer}.svg"
            legend = " | Via row 1: dark; via row 2: teal" if staggered else ""
            write_svg(panel_path, geometry,
                      title=f"{path.stem} / {label}{legend}", padding=1.5,
                      layer_colors={"cond": "#dcb468", "GND_L2": "#d9e9df", "signal": "#a75810",
                                    "fence_via": "#1f2937", "launch_via": "#174d8a", "fence_row2": "#087f79",
                                    "fork_fill": "#dc4d35"})
            panel = ET.parse(panel_path).getroot()
            panel.set("x", "0")
            panel.set("y", str(panel_y))
            document.append(panel)
            panel_y += float(panel.get("height")) + 20
    document.set("height", str(panel_y - 20))
    document.set("viewBox", f"0 0 1200 {panel_y - 20}")
    path.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(document).write(path, encoding="utf-8", xml_declaration=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(ROOT / "projects/diff_cpwg_tlf50/layout/v003/diff_cpwg_tlf50_v003_layout.json"))
    ap.add_argument("--from-layout", type=Path, help="Load parameters and variant from a previous layout JSON")
    ap.add_argument("--variant", choices=["taper", "straight"], default=None,
                    help="taper = widen to w50 after the split (variant 2); straight = keep w_diff (variant 1)")
    ap.add_argument("--pitch", type=float, default=None)
    ap.add_argument("--w-diff", type=float, default=None)
    ap.add_argument("--w50", type=float, default=None)
    ap.add_argument("--r-fan", type=float, default=None)
    ap.add_argument("--pad-d", type=float, default=None)
    ap.add_argument("--via-d", type=float, default=None)
    ap.add_argument("--via-pad-d", type=float, default=None)
    ap.add_argument("--via-pitch", type=float, default=None)
    ap.add_argument("--via-edge-margin", type=float, default=None)
    ap.add_argument("--via-row-spacing", type=float, default=None,
                    help="Normal offset (mm) for a staggered second row; 0 keeps a single row")
    args = ap.parse_args()

    p = dict(DEFAULTS)
    variant = "taper"
    if args.from_layout:
        source = json.loads(args.from_layout.read_text(encoding="utf-8-sig"))
        metadata = source["metadata"]
        topology = metadata.get("topology", "differential_cpwg_to_dual_single_ended_launch")
        if topology != "differential_cpwg_to_dual_single_ended_launch":
            ap.error(f"Unsupported layout topology: {topology}")
        p.update(metadata["params"])
        variant = "taper" if metadata.get("variant", "taper") == "taper" else "straight"
    p.pop("via_ring_r", None)
    for key in ("pitch", "w_diff", "w50", "r_fan", "pad_d", "via_d", "via_pad_d", "via_pitch",
                "via_edge_margin", "via_row_spacing"):
        value = getattr(args, key)
        if value is not None:
            p[key] = value
    variant = args.variant or variant
    try:
        layout = build(p, taper=(variant == "taper"))
    except ValueError as error:
        ap.error(str(error))

    out = Path(args.out)
    layout["layout_id"] = layout["metadata"]["layout_id"] = out.stem.removesuffix("_layout")
    if args.from_layout:
        layout["metadata"]["source_layout"] = args.from_layout.as_posix()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(layout, indent=2, ensure_ascii=False), encoding="utf-8")
    svg = out.with_suffix(".svg")
    write_layout_svg(layout, svg)
    kinds = {}
    for s in layout["shapes"]:
        kinds[s["kind"]] = kinds.get(s["kind"], 0) + 1
    print(f"wrote {out}")
    print(f"wrote {svg}")
    print(f"shapes: {kinds}  ports: {len(layout['ports'])}  x_pad={layout['metadata']['x_pad_mm']} mm")

if __name__ == "__main__":
    main()
