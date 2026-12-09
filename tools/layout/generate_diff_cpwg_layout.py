#!/usr/bin/env python3
"""Generate paired diff-CPWG layout JSON and SVG for the TLF50-001 sub-project.

Topology (see docs/diff_cpwg/00_DESIGN_PROPOSAL.md):
    100 ohm differential CPWG -> 45 deg arc fan-out -> two 50 ohm single-ended
    CPWG branches -> TLF50-001 top launches.

The JSON follows the repo layout schema understood by
``simads.hfss.layout.create_geometry``: ``shapes`` (rect / polygon / via /
reference_ground_plane) plus ``ports``. Everything is emitted as polygons so the
list can be reloaded and audited later without CAD booleans.

Usage:
    python tools/layout/generate_diff_cpwg_layout.py --out projects/diff_cpwg_tlf50/layout/v002/diff_cpwg_tlf50_v002_layout.json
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

DEFAULTS = dict(
    w_diff=0.357, s_diff=0.200, g_diff=0.150,
    w50=0.437, g50=0.150,
    l_diff=20.0, r_fan=4.0, pitch=16.0,
    board_l=42.0, board_w=28.0,
    pad_d=1.20, land_od=4.34, land_id=1.50,
    via_d=0.25, via_pitch=0.30, band_w=3.0,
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
    return p["w_diff"] + (p["w50"] - p["w_diff"]) * t


def gap_at(x: float, p: dict) -> float:
    return p["g_diff"] if x <= p["l_diff"] else p["g50"]


def sample(sign: float, x0: float, x1: float, p: dict, step: float = 0.15):
    n = max(2, math.ceil((x1 - x0) / step))
    xs = {x0 + (x1 - x0) * i / n for i in range(n + 1)}
    arc_end = p["l_diff"] + p["r_fan"] * math.sin(math.pi / 4)
    xs.update(x for x in (p["l_diff"], arc_end) if x0 < x < x1)
    return [(x, y_center(sign, x, p)) for x in sorted(xs)]


def normals(pts):
    out = []
    n = len(pts)
    for i, (x, y) in enumerate(pts):
        xp, yp = pts[max(0, i - 1)]
        xn, yn = pts[min(n - 1, i + 1)]
        dx, dy = xn - xp, yn - yp
        L = math.hypot(dx, dy) or 1.0
        out.append((-dy / L, dx / L))
    return out


def offset_points(pts, distance_fn):
    return [(x + nx * distance_fn(x), y + ny * distance_fn(x))
            for (x, y), (nx, ny) in zip(pts, normals(pts))]


def trace_polygon(pts, w_fn):
    nr = normals(pts)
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
    for i, (start, end) in enumerate(zip(points, points[1:])):
        if start[1] <= target_y <= end[1]:
            t = (target_y - start[1]) / (end[1] - start[1])
            return [(start[0] + t * (end[0] - start[0]), target_y)] + points[i + 1:]
    if points[0][1] >= target_y:
        return points
    raise ValueError("The fanout inner edges never open a center-ground corridor")


def coplanar_ground(pts, p, taper, rules, x_pad):
    """Return simple, hole-free ground polygons for the top copper layer."""
    margin = 0.0003
    y_pad = p["pitch"] / 2
    center = (x_pad, y_pad)
    keepout = max(p["land_id"] / 2, p["pad_d"] / 2 + rules["launch_gap_mm"])
    radius = (keepout + margin) / math.cos(math.pi / 96)
    clearance = lambda x: width_at(x, p, taper) / 2 + gap_at(x, p) + margin
    outer = trim_at_circle(offset_points(pts, clearance), center, radius)
    inner = trim_at_circle(offset_points(pts, lambda x: -clearance(x)), center, radius)
    center_top = trim_polyline_at_y(inner, 0.0)
    outer_angle = math.atan2(outer[-1][1] - y_pad, outer[-1][0] - x_pad)
    inner_angle = math.atan2(center_top[-1][1] - y_pad, center_top[-1][0] - x_pad)
    join_x, board_top = x_pad + radius, p["board_w"] / 2

    upper = ([(0.0, board_top), (p["board_l"], board_top),
              (p["board_l"], y_pad), (join_x, y_pad)]
             + arc_points(center, radius, 0.0, outer_angle)[1:]
             + list(reversed(outer)) + [(0.0, board_top)])
    lower = [(x, -y) for x, y in reversed(upper)]
    middle = (center_top + arc_points(center, radius, inner_angle, 0.0)[1:]
              + [(p["board_l"], y_pad), (p["board_l"], -y_pad), (join_x, -y_pad)]
              + arc_points((x_pad, -y_pad), radius, 0.0, -inner_angle)[1:]
              + [(x, -y) for x, y in reversed(center_top)])
    return [[[round(x, 4), round(y, 4)] for x, y in poly]
            for poly in (upper, lower, middle)]


def via_fits_ground(x, y, radius, grounds):
    return any(_polygon_contains_point(poly, x, y) and
               all(_distance_point_to_segment(x, y, *start, *end) >= radius + 0.0002
                   for start, end in zip(poly, poly[1:] + poly[:1]))
               for poly in grounds)


def _cross(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _segments_intersect(a, b, c, d):
    ab_c, ab_d = _cross(a, b, c), _cross(a, b, d)
    cd_a, cd_b = _cross(c, d, a), _cross(c, d, b)
    if ab_c * ab_d < -1e-12 and cd_a * cd_b < -1e-12:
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
    minimum = math.inf
    for a, b in edges_a:
        for c, d in edges_b:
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


def validate_geometry(shapes, p, rules):
    polygons = {shape["name"]: shape["points"] for shape in shapes if shape["kind"] == "polygon"}
    invalid = [name for name, points in polygons.items() if not polygon_is_simple(points)]
    if invalid:
        raise ValueError(f"Self-intersecting or degenerate polygons: {', '.join(invalid)}")
    ground_names = ("gnd_top_outer_p", "gnd_top_outer_n", "gnd_top_center")
    signal_names = ("trace_p", "trace_n", "pad_p", "pad_n")
    ground_polygons = [polygons[name] for name in ground_names]
    signal_polygons = [polygons[name] for name in signal_names]
    trace_gap = min(polygon_gap(polygons["trace_p"], polygons["trace_n"]),
                    polygon_gap(polygons["trace_p"], polygons["pad_n"]),
                    polygon_gap(polygons["trace_n"], polygons["pad_p"]))
    if trace_gap < min(p["s_diff"], p["g_diff"], p["g50"]) - 0.001:
        raise ValueError(f"Signal geometry overlap or insufficient separation: {trace_gap:.4f} mm")
    measured_gap = min(polygon_gap(signal, ground)
                       for signal in signal_polygons for ground in ground_polygons)
    if measured_gap < min(rules["diff_gap_mm"], rules["se_gap_mm"], rules["launch_gap_mm"]) - 0.001:
        raise ValueError(f"Signal-to-ground clearance is below rule: {measured_gap:.4f} mm")
    vias = [shape for shape in shapes if shape["kind"] == "via"]
    for via in vias:
        if not via_fits_ground(via["x"], via["y"], via["diameter"] / 2, ground_polygons):
            raise ValueError(f"Via pad does not fit inside ground copper: {via['name']}")
    minimum_via_spacing = min((math.dist((a["x"], a["y"]), (b["x"], b["y"]))
                               for i, a in enumerate(vias) for b in vias[i + 1:]), default=math.inf)
    if minimum_via_spacing < rules["via_min_center_spacing_mm"] - 0.001:
        raise ValueError(f"Ground vias violate minimum center spacing: {minimum_via_spacing:.4f} mm")
    return {
        "status": "passed",
        "simple_polygon_count": len(polygons),
        "signal_ground_min_gap_mm": round(measured_gap, 4),
        "signal_pair_min_gap_mm": round(trace_gap, 4),
        "ground_via_count": len(vias),
        "ground_via_min_center_spacing_mm": round(minimum_via_spacing, 4),
    }

def build(p: dict, taper: bool) -> dict:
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
        "via_min_center_spacing_mm": max(p["via_pitch"], p["via_d"]),
    }
    if min(p.values()) <= 0:
        raise ValueError("All layout dimensions must be positive")
    if p["pitch"] <= p["land_od"] or p["board_w"] <= p["pitch"] + p["land_od"]:
        raise ValueError("Connector ground lands must fit on the board without overlap")
    if x_pad + p["land_od"] / 2 >= p["board_l"]:
        raise ValueError("Connector ground lands must fit before the right board edge")
    if p["pitch"] / 2 <= y_center(1, x_arc_end, p):
        raise ValueError("Launch pitch must allow the complete 45 degree fanout")

    positive_pts = sample(1, 0.0, x_pad, p, step=0.05)
    grounds = coplanar_ground(positive_pts, p, taper, rules, x_pad)
    ground_names = ("gnd_top_outer_p", "gnd_top_outer_n", "gnd_top_center")
    for name, points in zip(ground_names, grounds):
        shapes.append({"kind": "polygon", "layer": "cond", "name": name,
                       "points": points, "metadata": {"net": "GND", "role": "coplanar_ground"}})
    for sign in (+1, -1):
        tag = "p" if sign > 0 else "n"
        pts = [(x, sign * y) for x, y in positive_pts]
        shapes.append({"kind": "polygon", "layer": "cond", "name": f"trace_{tag}",
                       "points": trace_polygon(pts, lambda x: width_at(x, p, taper)),
                       "metadata": {"net": f"SIG_{tag}"}})
        shapes.append({"kind": "polygon", "layer": "cond", "name": f"pad_{tag}",
                       "points": disc(x_pad, sign * p["pitch"] / 2, p["pad_d"] / 2, n=96),
                       "metadata": {"net": f"SIG_{tag}"}})

    # Generate mirrored pairs together. A complete via pad must fit in ground,
    # and close inner rows share a via instead of creating overlapping holes.
    via_centers = []
    pts = sample(1, 1.0, x_pad - 3.0, p, step=0.05)
    nr = normals(pts)
    distance, next_via = 0.0, 0.0
    for i in range(1, len(pts)):
        distance += math.dist(pts[i - 1], pts[i])
        if distance < next_via:
            continue
        next_via += p["via_pitch"]
        x, y = pts[i]
        nx, ny = nr[i]
        for side in (+1, -1):
            offset = side * (width_at(x, p, taper) / 2 + gap_at(x, p) + 0.45)
            vx, vy = round(x + nx * offset, 4), round(y + ny * offset, 4)
            pair = [(vx, vy), (vx, -vy)]
            if abs(vy) < rules["via_min_center_spacing_mm"] / 2:
                pair = [(vx, 0.0)]
            if not all(via_fits_ground(px, py, p["via_d"] / 2, grounds) for px, py in pair):
                continue
            if any(math.dist(candidate, prior) < rules["via_min_center_spacing_mm"] - 1e-6
                   for candidate in pair for prior in via_centers):
                continue
            via_centers.extend(pair)
    for vid, (vx, vy) in enumerate(via_centers, 1):
        shapes.append({"kind": "via", "layer": "cond", "name": f"gvia_{vid}",
                       "x": vx, "y": vy, "diameter": p["via_d"], "pad_diameter": p["via_d"],
                       "metadata": {"net": "GND"}})

    validation = validate_geometry(shapes, p, rules)
    ports = []
    y0 = p["s_diff"] / 2 + p["w_diff"] / 2
    edge_w = p["h"] + 2 * p["cu_t"]
    ports.append({"name": "P1_T1", "number": 1, "x": 0.0, "y": y0, "width": p["w_diff"],
                  "layer": "cond", "orientation_deg": 180.0, "reference": None,
                  "kind": "port", "metadata": {"group": "DIFF_P1"}})
    ports.append({"name": "P1_T2", "number": 2, "x": 0.0, "y": -y0, "width": p["w_diff"],
                  "layer": "cond", "orientation_deg": 180.0, "reference": None,
                  "kind": "port", "metadata": {"group": "DIFF_P1"}})
    ports.append({"name": "P2", "number": 3, "x": x_pad, "y": p["pitch"] / 2, "width": edge_w,
                  "layer": "cond", "orientation_deg": 45.0, "reference": None,
                  "kind": "port", "metadata": {"group": "LAUNCH_J1"}})
    ports.append({"name": "P3", "number": 4, "x": x_pad, "y": -p["pitch"] / 2, "width": edge_w,
                  "layer": "cond", "orientation_deg": -45.0, "reference": None,
                  "kind": "port", "metadata": {"group": "LAUNCH_J2"}})

    return {
        "metadata": {
            "layout_id": "diff_cpwg_tlf50_v1",
            "stackup_id": "RO4003C_8MIL_2L",
            "generator": "tools/layout/generate_diff_cpwg_layout.py",
            "variant": "taper" if taper else "straight_width",
            "topology": "differential_cpwg_to_dual_single_ended_launch",
            "geometry_rules": rules,
            "features": [
                {"type": "differential_pair", "signal_nets": ["SIG_p", "SIG_n"],
                 "x_start_mm": 0.0, "x_end_mm": p["l_diff"]},
                {"type": "symmetric_fanout", "signal_nets": ["SIG_p", "SIG_n"],
                 "x_start_mm": p["l_diff"], "x_end_mm": round(x_pad, 4)},
                {"type": "coax_launch", "signal_net": "SIG_p", "pad_shape": "pad_p",
                 "x_mm": round(x_pad, 4), "y_mm": p["pitch"] / 2},
                {"type": "coax_launch", "signal_net": "SIG_n", "pad_shape": "pad_n",
                 "x_mm": round(x_pad, 4), "y_mm": -p["pitch"] / 2},
            ],
            "params": p,
            "x_pad_mm": round(x_pad, 4),
            "x_arc_end_mm": round(x_arc_end, 4),
            "suppress_default_reference_ground_plane": True,
            "geometry_validation": validation,
            "feature_parameters": {
                "differential_pair": {"width_mm": p["w_diff"], "gap_mm": p["s_diff"], "ground_clearance_mm": p["g_diff"]},
                "fanout": {"radius_mm": p["r_fan"], "pitch_mm": p["pitch"], "symmetric": True},
                "single_ended_branches": {"width_mm": p["w50"], "gap_mm": p["g50"], "taper": taper},
                "launch": {"pad_diameter_mm": p["pad_d"], "land_outer_diameter_mm": p["land_od"], "ground_clearance_mm": rules["launch_gap_mm"]},
                "ground_via_fence": {"diameter_mm": p["via_d"], "pitch_mm": p["via_pitch"], "minimum_center_spacing_mm": rules["via_min_center_spacing_mm"]},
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
    panel_y = 0.0
    with tempfile.TemporaryDirectory(prefix="diff_cpwg_svg_") as temporary:
        for layer, label in (("cond", "L1 TOP"), ("GND_L2", "L2 GND_L2")):
            shapes = [shape_types[shape["kind"]](**shape) for shape in layout["shapes"]
                      if shape["layer"] == layer or shape["kind"] in ("boundary", "via")]
            geometry = Layout(
                layout_id=layout["metadata"]["layout_id"], shapes=shapes,
                ports=[Port(**port) for port in layout.get("ports", [])] if layer == "cond" else [],
                metadata=layout["metadata"],
            )
            panel_path = Path(temporary) / f"{layer}.svg"
            write_svg(panel_path, geometry,
                      title=f"{path.stem} / {label}", padding=1.5,
                      layer_colors={"cond": "#c08a2e", "GND_L2": "#d9e9df"})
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
    ap.add_argument("--out", default=str(ROOT / "projects/diff_cpwg_tlf50/layout/v002/diff_cpwg_tlf50_v002_layout.json"))
    ap.add_argument("--from-layout", type=Path, help="Load parameters and variant from a previous layout JSON")
    ap.add_argument("--variant", choices=["taper", "straight"], default=None,
                    help="taper = widen to w50 after the split (variant 2); straight = keep w_diff (variant 1)")
    ap.add_argument("--pitch", type=float, default=None)
    ap.add_argument("--w-diff", type=float, default=None)
    ap.add_argument("--w50", type=float, default=None)
    ap.add_argument("--r-fan", type=float, default=None)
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
    for key in ("pitch", "w_diff", "w50", "r_fan"):
        value = getattr(args, key)
        if value is not None:
            p[key] = value
    variant = args.variant or variant
    layout = build(p, taper=(variant == "taper"))

    out = Path(args.out)
    layout["metadata"]["layout_id"] = out.stem.removesuffix("_layout")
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
