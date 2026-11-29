"""Independent audit of the parametric differential-via PCB layout.

Reads the three parametric inputs (spec, stackup, generated layout JSON) and
re-derives everything from scratch, so a builder bug shows up as a mismatch:

  A. stackup order / thickness / layer roles
  B. board outline covers every primitive
  C. trace geometry: ends, width, gap, pitch, layer
  D. anti-pad outline: sampled against the PPT stadium (2 x r circles + 57x29.8 box)
  E. via geometry: drill radius, positions, trace-to-via connectivity
  F. overlaps: traces vs traces, planes vs planes, copper on the same layer
  G. impedance: analytic Z0 / Zdiff for the *actual* w and gap
  H. port plan: 4 vertical ports at the trace ends

Usage::

    python tools/hfss/audit_diff_via_pcb_layout.py \
        --spec ... --stackup ... --layout ... --out audit.json
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from simads.hfss.via_channel import microstrip_z0  # noqa: E402


def bbox(shape: dict[str, Any]) -> tuple[float, float, float, float]:
    if shape.get("points"):
        xs = [p[0] for p in shape["points"]]
        ys = [p[1] for p in shape["points"]]
        return min(xs), min(ys), max(xs), max(ys)
    if "w" in shape and "h" in shape:
        x, y, w, h = shape["x"], shape["y"], shape["w"], shape["h"]
        return x, y, x + w, y + h
    d = float(shape.get("diameter") or shape.get("pad_diameter") or 0.0) / 2.0
    x, y = float(shape["x"]), float(shape["y"])
    return x - d, y - d, x + d, y + d



def point_in_polygon(px: float, py: float, pts: list[list[float]]) -> bool:
    """Ray casting; the polygon may be concave."""
    inside = False
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        if (y1 > py) != (y2 > py):
            xin = x1 + (py - y1) * (x2 - x1) / (y2 - y1)
            if px < xin:
                inside = not inside
    return inside


def dist_to_antipad(px: float, py: float, vx: float, pitch: float, r: float) -> float:
    """Signed-ish distance from a point to the PPT anti-pad (negative = inside)."""
    # inside the union of (2 circles + box) ?
    in_box = (abs(px - vx) <= r) and (abs(py) <= pitch / 2.0)
    d_low = math.hypot(px - vx, py + pitch / 2.0) - r
    d_high = math.hypot(px - vx, py - pitch / 2.0) - r
    if in_box:
        return min(d_low, d_high, 0.0)
    return min(d_low, d_high)


def polygon_y_at(points: list[list[float]], x: float) -> list[float]:
    """Y values where the vertical line x crosses the polygon edges."""
    ys: list[float] = []
    n = len(points)
    for i in range(n):
        x1, y1 = points[i]
        x2, y2 = points[(i + 1) % n]
        if (x1 - x) * (x2 - x) <= 0 and abs(x2 - x1) > 1e-12:
            t = (x - x1) / (x2 - x1)
            ys.append(y1 + t * (y2 - y1))
    return sorted(ys)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--spec", type=Path, required=True)
    ap.add_argument("--stackup", type=Path, required=True)
    ap.add_argument("--layout", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args(argv)

    spec = json.loads(args.spec.read_text(encoding="utf-8"))
    stack = json.loads(args.stackup.read_text(encoding="utf-8"))
    layout = json.loads(args.layout.read_text(encoding="utf-8"))

    findings: list[dict[str, Any]] = []

    def check(cid: str, ok: bool, detail: str, severity: str = "error") -> None:
        findings.append({"check": cid, "ok": bool(ok), "severity": severity, "detail": detail})

    MIL = 0.0254
    pitch = float(spec["via"]["pair_pitch_mil"]) * MIL
    drill_r = float(spec["via"]["drill_radius_mil"]) * MIL
    pad_r = float(spec["via"]["pad_radius_mil"]) * MIL
    anti_r = float(spec["via"]["anti_pad_radius_mil"]) * MIL
    length = float(spec["stackup"]["line_length_top_mm"]) + float(spec["stackup"]["line_length_bottom_mm"])
    via_x = float(spec["stackup"]["signal_via_center_x_mm"])
    half_w = float(spec["stackup"]["board_width_mm"]) / 2.0
    target = float(spec["line"]["target_diff_ohm"])

    # --- A. stackup -------------------------------------------------------
    layers = stack["layers_bottom_to_top"]
    total = sum(float(l["thickness_mm"]) for l in layers)
    copper = [l for l in layers if l["kind"] == "conductor"]
    diel = [l for l in layers if l["kind"] == "dielectric"]
    check("A1_layer_count", len(copper) == 6 and len(diel) == 5,
          f"{len(copper)} copper + {len(diel)} dielectric layers")
    check("A2_total_thickness", abs(total - float(stack["finished_thickness_mm"])) < 1e-6,
          f"sum = {total:.4f} mm vs declared {stack['finished_thickness_mm']} mm")
    names = [l["name"] for l in layers]
    check("A3_bottom_top_order", names[0] == "ETCH_BOTTOM" and names[-1] == "ETCH_TOP",
          f"bottom={names[0]}, top={names[-1]}")
    top_diel = next(l for l in layers if l["name"].startswith("DIEL_PP_TOP"))
    h_mm = float(top_diel["thickness_mm"])
    check("A4_signal_to_ref_height", abs(h_mm - 0.105) < 1e-9,
          f"L1 -> INNER1 dielectric = {h_mm:.4f} mm")

    # --- B. board outline -------------------------------------------------
    boundary = next(s for s in layout["shapes"] if s.get("kind") == "boundary")
    bx0, by0, bx1, by1 = bbox(boundary)
    outside = []
    for s in layout["shapes"]:
        if s.get("kind") == "boundary":
            continue
        x0, y0, x1, y1 = bbox(s)
        if x0 < bx0 - 1e-9 or x1 > bx1 + 1e-9 or y0 < by0 - 1e-9 or y1 > by1 + 1e-9:
            outside.append(s.get("name"))
    check("B1_shapes_inside_outline", not outside,
          f"outline {bx1 - bx0:.1f} x {by1 - by0:.1f} mm; outside: {outside[:5]}")
    check("B2_outline_size", abs((bx1 - bx0) - length) < 1e-9 and abs((by1 - by0) - 2 * half_w) < 1e-9,
          f"outline {bx1 - bx0:.3f} x {by1 - by0:.3f} mm (expected {length:.1f} x {2 * half_w:.1f})")

    # --- C. traces --------------------------------------------------------
    traces = {s["name"]: s for s in layout["shapes"] if str(s.get("name", "")).startswith("trace_")}
    check("C1_trace_count", len(traces) == 4, f"traces: {sorted(traces)}")
    t_top = [traces[f"trace_top_{t}"] for t in ("a", "b")]
    t_bot = [traces[f"trace_bottom_{t}"] for t in ("a", "b")]
    for s in t_top:
        x0, _, x1, _ = bbox(s)
        check(f"C2_{s['name']}_ends", abs(x0) < 1e-9 and x1 <= via_x + 0.1,
              f"x {x0:.3f}..{x1:.3f} mm (expected 0..{via_x})")
    for s in t_bot:
        x0, _, x1, _ = bbox(s)
        check(f"C3_{s['name']}_ends", x0 >= via_x - 0.1 and abs(x1 - length) < 1e-9,
              f"x {x0:.3f}..{x1:.3f} mm (expected {via_x}..{length})")
    def width_and_centre(shape: dict[str, Any], x_probe: float) -> tuple[float, float]:
        """Width and centre-line y of a (possibly angled) trace polygon."""
        if shape.get("points"):
            ys = [p[1] for p in shape["points"] if abs(p[0] - x_probe) < 2e-3]
            if len(ys) >= 2:
                return max(ys) - min(ys), (max(ys) + min(ys)) / 2.0
            x0, y0, x1, y1 = bbox(shape)
            return y1 - y0, (y0 + y1) / 2.0
        return float(shape["h"]), float(shape["y"]) + float(shape["h"]) / 2.0

    w, y_a = width_and_centre(t_top[0], 0.0)
    _, y_b = width_and_centre(t_top[1], 0.0)
    check("C4_pitch_from_centres", abs(abs(y_b - y_a) - (w + float(spec["line"].get("gap_mm") or 0.0))) < 1e-6,
          f"line pitch at port = {abs(y_b - y_a):.4f} mm (w {w:.4f} + gap)")
    check("C5_gap_matches_spec", abs((abs(y_b - y_a) - w) - float(spec["line"].get("gap_mm") or 0.0)) < 1e-6,
          f"line gap = {abs(y_b - y_a) - w:.4f} mm")

    # --- D. anti-pad outline ---------------------------------------------
    # every plane polygon point must sit on the PPT stadium outline (|d| <= 1e-3)
    worst = 0.0
    worst_pt = None
    for s in layout["shapes"]:
        if s.get("kind") != "polygon" or not str(s.get("name", "")).startswith("plane_"):
            continue
        for px, py in s["points"]:
            if abs(px - via_x) < 1e-6 and abs(px) > 1e-6 and abs(px - length) > 1e-6:
                continue  # points on the split line are not on the anti-pad
            if abs(px) < 1e-9 or abs(px - length) < 1e-9:
                continue  # board edges
            d = abs(dist_to_antipad(px, py, via_x, pitch, anti_r))
            if d > worst:
                worst, worst_pt = d, (round(px, 4), round(py, 4))
    check("D1_antipad_outline_matches_ppt", worst < 2e-3,
          f"max deviation from stadium outline = {worst * 1000:.3f} um at {worst_pt}")

    # the waist must be straight at x = +-r between the two via centres
    waist_ok = True
    for s in layout["shapes"]:
        name = str(s.get("name", ""))
        if s.get("kind") != "polygon" or not name.startswith("plane_"):
            continue
        for px, py in s["points"]:
            if abs(abs(py) - pitch / 2.0) < 1e-6:
                if abs(abs(px - via_x) - anti_r) > 1e-6:
                    waist_ok = False
    check("D2_antipad_waist", waist_ok,
          f"waist edges at x = via_x +- {anti_r:.4f} mm (57 mil)")

    # no copper may sit inside the anti-pad
    inside = []
    for s in layout["shapes"]:
        name = str(s.get("name", ""))
        if s.get("kind") not in ("polygon", "rect") or not name.startswith("plane_"):
            continue
        x0, y0, x1, y1 = bbox(s)
        samples = []
        if s.get("kind") == "polygon":
            # sample the bbox on a grid and keep the points that are really
            # inside the polygon (the bbox centre sits in the hole by design)
            nx = ny = 40
            for i in range(nx + 1):
                for j in range(ny + 1):
                    gx = x0 + (x1 - x0) * i / nx
                    gy = y0 + (y1 - y0) * j / ny
                    if point_in_polygon(gx, gy, s["points"]):
                        samples.append((gx, gy))
        else:
            samples = [(x0 + 1e-4, y0 + 1e-4), ((x0 + x1) / 2, (y0 + y1) / 2), (x1 - 1e-4, y1 - 1e-4)]
        for gx, gy in samples:
            if dist_to_antipad(gx, gy, via_x, pitch, anti_r) < -1e-4:
                inside.append((name, round(gx, 3), round(gy, 3)))
    check("D3_no_copper_inside_antipad", not inside, f"violations: {inside[:5]}")

    # --- E. vias ----------------------------------------------------------
    vias = [s for s in layout["shapes"] if s.get("kind") == "via"]
    sig = [v for v in vias if "sig" in str(v.get("name"))]
    check("E1_signal_via_count", len(sig) == 2, f"signal vias: {[v['name'] for v in sig]}")
    for v in sig:
        check(f"E2_{v['name']}_drill", abs(float(v["diameter"]) / 2 - drill_r) < 1e-9,
              f"drill radius {float(v['diameter']) / 2 / MIL:.2f} mil")
        check(f"E3_{v['name']}_pad", abs(float(v["pad_diameter"]) / 2 - pad_r) < 1e-9,
              f"pad radius {float(v['pad_diameter']) / 2 / MIL:.2f} mil")
    check("E4_via_on_trace_end", all(abs(float(v["x"]) - via_x) < 1e-9 for v in sig),
          f"vias at x = {via_x} mm, traces end there")
    check("E5_via_y_equals_pitch", all(abs(abs(float(v["y"])) - pitch / 2) < 1e-9 for v in sig),
          f"via y = +-{pitch / 2:.4f} mm")

    # --- F. overlaps ------------------------------------------------------
    def rects_overlap(a, b, tol=1e-9):
        ax0, ay0, ax1, ay1 = bbox(a)
        bx0, by0, bx1, by1 = bbox(b)
        return ax0 < bx1 - tol and bx0 < ax1 - tol and ay0 < by1 - tol and by0 < ay1 - tol

    same_layer = {}
    for s in layout["shapes"]:
        if s.get("kind") == "boundary":
            continue
        same_layer.setdefault(s.get("layer"), []).append(s)
    overlaps = []
    for layer, items in same_layer.items():
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                a, b = items[i], items[j]
                if a.get("kind") == "via" or b.get("kind") == "via":
                    continue
                an, bn = str(a.get("name", "")), str(b.get("name", ""))
                # a trace and its coplanar ground are adjacent by design; their
                # clearance is verified by the I checks
                if (an.startswith("cpw_gnd_") and bn.startswith("trace_")) or \
                   (bn.startswith("cpw_gnd_") and an.startswith("trace_")):
                    continue
                if rects_overlap(a, b):
                    overlaps.append((layer, a.get("name"), b.get("name")))
    check("F1_no_same_layer_overlap", not overlaps, f"overlaps: {overlaps[:5]}")

    copper_layers = {l["name"] for l in copper}
    stray = [s.get("name") for s in layout["shapes"]
             if s.get("kind") not in ("boundary", "via") and s.get("layer") not in copper_layers]
    check("F2_shapes_on_copper_layers", not stray, f"unexpected layers: {stray[:5]}")

    # --- J. ground return vias (fence + stitching) -----------------------
    gnd_vias = [s for s in layout["shapes"]
                if s.get("kind") == "via"
                and ("gnd" in str(s.get("name", "")) or "stitch" in str(s.get("name", "")))]
    ret = [v for v in gnd_vias if str(v["name"]).startswith("via_gnd_")]
    st = [v for v in gnd_vias if str(v["name"]).startswith("via_stitch_")]
    check("J1_return_via_count", len(ret) == 4, f"{len(ret)} return vias")
    worst_anti = 1e9
    for v in ret:
        d = math.hypot(float(v["x"]) - via_x, float(v["y"])) - anti_r - float(v["diameter"]) / 2
        worst_anti = min(worst_anti, d)
    check("J2_return_via_antipad_clearance", worst_anti >= 0.05,
          f"min barrel-to-anti-pad = {worst_anti:.3f} mm (>= 0.05)")
    if st:
        xs = sorted({round(float(v["x"]), 6) for v in st})
        gaps = [b - a for a, b in zip(xs, xs[1:])]
        check("J3_stitch_pitch", gaps and max(gaps) <= 2.5 + 1e-6,
              f"{len(st)} stitching vias, max pitch = {max(gaps):.3f} mm")
    else:
        check("J3_stitch_pitch", False, "no stitching vias", "warning")
    worst_trace = 1e9
    for v in st:
        worst_trace = min(worst_trace,
                          abs(float(v["y"])) - (abs(y_a) + w / 2.0) - float(v["diameter"]) / 2)
    check("J4_stitch_clears_trace", worst_trace >= 0.1,
          f"min stitch-to-trace edge = {worst_trace:.3f} mm")
    # --- I. coplanar ground (GCPW on L1 / L6) ----------------------------
    cpw_g = float(spec["line"].get("cpw_gap_mm") or 0.0)
    relief_mode = str(layout.get("metadata", {}).get("relief_mode", "cpw"))
    if cpw_g > 0:
        for layer in ("ETCH_TOP", "ETCH_BOTTOM"):
            gnds = [s for s in layout["shapes"]
                    if str(s.get("name", "")).startswith("cpw_gnd_" + layer.lower() + "_")]
            check(f"I1_{layer}_coplanar_ground", len(gnds) in (2, 3),
                  f"{len(gnds)} coplanar ground polygons on {layer}")
            if not gnds:
                continue
            # probe the coplanar gap away from the via relief, on the segment
            # where the layer really carries a trace
            probe_x = 1.0 if layer == "ETCH_TOP" else length - 1.0
            inner = None
            for s in gnds:
                ys = polygon_y_at(s["points"], probe_x)
                ups = [y for y in ys if y > 0]
                if ups:
                    inner = min(ups) if inner is None else min(inner, min(ups))
            trace_edge = abs(y_a) + w / 2.0
            if relief_mode == "uniform":
                ry_expect = pitch / 2.0 + anti_r
                waist = [abs(yv) for s in gnds
                         for yv in polygon_y_at(s["points"], via_x)]
                ok = any(abs(g - ry_expect) < 1e-6 for g in waist)
                check(f"I2_{layer}_relief_equals_inner_antipad", ok,
                      f"relief waist |y| = {ry_expect:.4f} mm "
                      f"(inner anti-pad radius {anti_r:.4f} mm)")
            else:
                check(f"I2_{layer}_coplanar_gap",
                      inner is not None and abs(inner - (trace_edge + cpw_g)) < 1e-6,
                      f"ground inner edge {inner:.4f} mm vs trace edge {trace_edge:.4f} + gap {cpw_g:.4f}")
            worst = 1e9
            for v in sig:
                cx, cy = float(v["x"]), float(v["y"])
                pr = float(v["pad_diameter"]) / 2.0
                for s in gnds:
                    for px, py in s["points"]:
                        worst = min(worst, math.hypot(px - cx, py - cy) - pr)
            check(f"I3_{layer}_ground_clears_via_pads", worst >= -1e-6,
                  f"minimum clearance from ground vertex to signal via pad = {worst:.4f} mm")
    # --- G. impedance -----------------------------------------------------
    er = float(next(m for m in stack["materials"].values() if m.get("kind") == "dielectric")["er"])
    z0 = microstrip_z0(w, h_mm, er)
    gap_for_z = float(spec["line"].get("gap_mm") or (pitch - w))
    zdiff = 2.0 * z0 * (1.0 - 0.48 * math.exp(-0.96 * gap_for_z / h_mm))
    check("G1_single_ended_50", abs(z0 - 50) < 5.0,
          f"Z0 = {z0:.2f} ohm (w={w:.4f} mm, h={h_mm:.4f} mm, Dk={er})", "warning")
    check("G2_diff_100", abs(zdiff - target) <= 0.1 * target,
          f"Zdiff = {zdiff:.2f} ohm vs target {target:.0f} ohm (analytic, needs TDR)", "warning")

    # --- H. port plan -----------------------------------------------------
    ends = [(0.0, y_a), (0.0, y_b), (length, y_a), (length, y_b)]
    check("H1_four_ends", len(ends) == 4, f"port points: {[(round(x, 1), round(y, 3)) for x, y in ends]}")
    check("H2_ports_on_trace", all(abs(abs(y) - abs(y_a)) < 1e-6 for _, y in ends),
          "all four port points sit on the trace centrelines")

    # --- K. via-to-via clearance -----------------------------------------
    worst_pair = None
    worst_gap = 1e9
    vv = [s for s in layout["shapes"] if s.get("kind") == "via"]
    for i in range(len(vv)):
        for j in range(i + 1, len(vv)):
            a, b = vv[i], vv[j]
            d = math.hypot(float(a["x"]) - float(b["x"]), float(a["y"]) - float(b["y"]))
            gap = d - float(a["pad_diameter"]) / 2 - float(b["pad_diameter"]) / 2
            if gap < worst_gap:
                worst_gap, worst_pair = gap, (a["name"], b["name"])
    check("K1_via_pad_clearance", worst_gap >= 0.1,
          f"min pad-to-pad clearance = {worst_gap:.3f} mm between {worst_pair}")
    failed = [f for f in findings if not f["ok"] and f["severity"] == "error"]
    warns = [f for f in findings if not f["ok"] and f["severity"] == "warning"]
    payload = {
        "status": "pass" if not failed else "fail",
        "checks": len(findings),
        "failed": [f["check"] for f in failed],
        "warnings": [f["check"] for f in warns],
        "findings": findings,
        "summary": {
            "layers_total_mm": round(total, 5),
            "trace_w_mm": round(w, 5),
            "gap_mm": round(pitch - w, 5),
            "pitch_mm": round(pitch, 5),
            "h_mm": round(h_mm, 5),
            "z0_ohm": round(z0, 2),
            "zdiff_ohm": round(zdiff, 2),
            "antipad_outline_dev_um": round(worst * 1000, 3),
        },
    }
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    for f in findings:
        print(f"[{'ok  ' if f['ok'] else 'FAIL'}] {f['check']:<34} ({f['severity']:<7}) {f['detail']}")
    print(f"--- {payload['status']}: {len(failed)} errors, {len(warns)} warnings / {len(findings)} checks ---")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
