"""Careful check of the L1/L6 (GCPW) layers of the generated layout.

For a set of x stations it reports:
  * the trace y-span and the coplanar-ground inner edge -> the real gap
  * the clearance between the coplanar ground and the signal via pads
  * a warning when the ground touches the trace or the pad (a short)
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path


def polygon_y_at(points: list[list[float]], x: float) -> list[float]:
    ys: list[float] = []
    n = len(points)
    for i in range(n):
        x1, y1 = points[i]
        x2, y2 = points[(i + 1) % n]
        if (x1 - x) * (x2 - x) <= 0 and abs(x2 - x1) > 1e-12:
            t = (x - x1) / (x2 - x1)
            ys.append(y1 + t * (y2 - y1))
    return sorted(ys)


def seg_point_distance(ax, ay, bx, by, px, py) -> float:
    dx, dy = bx - ax, by - ay
    if abs(dx) < 1e-15 and abs(dy) < 1e-15:
        return math.hypot(px - ax, py - ay)
    t = ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)
    t = max(0.0, min(1.0, t))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def polygon_distance(points: list[list[float]], px: float, py: float) -> float:
    best = 1e9
    n = len(points)
    for i in range(n):
        x1, y1 = points[i]
        x2, y2 = points[(i + 1) % n]
        best = min(best, seg_point_distance(x1, y1, x2, y2, px, py))
    return best


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--layout", type=Path, required=True)
    ap.add_argument("--spec", type=Path, required=True)
    args = ap.parse_args()

    layout = json.loads(args.layout.read_text(encoding="utf-8"))
    spec = json.loads(args.spec.read_text(encoding="utf-8"))
    shapes = layout["shapes"]
    pitch = float(spec["via"]["pair_pitch_mil"]) * 0.0254
    length = float(spec["stackup"]["line_length_top_mm"]) + float(spec["stackup"]["line_length_bottom_mm"])
    via_x = float(spec["stackup"]["signal_via_center_x_mm"])
    cpw_g = float(spec["line"].get("cpw_gap_mm") or 0.0)

    def by(name):
        return next(s for s in shapes if s.get("name") == name)

    problems = 0
    for layer, tag in (("ETCH_TOP", "top"), ("ETCH_BOTTOM", "bottom")):
        trace = by(f"trace_{tag}_a")
        gnds = [s for s in shapes if str(s.get("name", "")).startswith(f"cpw_gnd_{layer.lower()}_")]
        print(f"\n=== {layer} ===")
        print(f"{'x mm':>7} {'trace y-span':>20} {'ground inner':>13} {'gap mm':>8}")
        for x in (0.0, 5.0, 15.0, 28.0, 29.0, 29.4, 29.7, 30.0, 30.3, 30.6, 31.0, 40.0, 55.0, 60.0):
            ys = polygon_y_at(trace["points"], x)
            if not ys:
                continue
            t_lo, t_hi = ys[0], ys[-1]
            g_in = None
            for g in gnds:
                gys = polygon_y_at(g["points"], x)
                if len(gys) >= 2 and min(gys) > 0:
                    g_in = min(gys) if g_in is None else min(g_in, min(gys))
            gap = (g_in - t_hi) if g_in is not None else None
            flag = ""
            if gap is not None and gap < cpw_g - 1e-6:
                flag = "  <-- narrower than spec"
                problems += 1
            print(f"{x:7.2f} {t_lo:9.4f}..{t_hi:<9.4f} "
                  f"{(f'{g_in:13.4f}' if g_in is not None else '          -  ')} "
                  f"{(f'{gap:8.4f}' if gap is not None else '       -')}{flag}")

        # pad clearance
        for v in (s for s in shapes if s.get("kind") == "via" and s["name"].startswith(f"via_sig_")):
            r = float(v["pad_diameter"]) / 2.0
            d = min(polygon_distance(g["points"], float(v["x"]), float(v["y"])) for g in gnds)
            print(f"  pad {v['name']} at ({v['x']:.2f},{v['y']:.3f}) r={r:.4f}: "
                  f"distance to coplanar ground = {d:.4f} mm  "
                  f"{'SHORT!' if d < r else 'ok'}")
            if d < r:
                problems += 1

    print(f"\nproblems: {problems}")
    return 0 if problems == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
