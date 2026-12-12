#!/usr/bin/env python3
"""Render a DXF (from board EDB) to SVG for visual review.

Each LWPOLYLINE becomes a stroked path with its own width; layers get distinct
colours. Optional --bbox clips to a window (mm) so a single differential pair can
be inspected.

Usage:
    python tools/extract/render_dxf_svg.py --dxf evidence/board.dxf --out evidence/board.svg
    python tools/extract/render_dxf_svg.py --dxf evidence/board.dxf \
        --bbox 80 45 95 65 --out evidence/board_zoom.svg
"""
from __future__ import annotations

import argparse
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
COLORS = {"TOP": "#c0392b", "L4_ART": "#1f6feb", "L2_GND": "#c9a227", "L3_GND": "#c9a227"}


def load(dxf: Path, layers: set[str] | None):
    import ezdxf

    doc = ezdxf.readfile(str(dxf))
    items = []
    for e in doc.modelspace():
        layer = str(e.dxf.get("layer", "")).upper()
        if layers and layer not in layers:
            continue
        kind = e.dxftype()
        if kind not in ("LWPOLYLINE", "LINE", "SOLID"):
            continue
        import math
        if kind == "LWPOLYLINE":
            pts = [(float(x), float(y)) for x, y, *_ in e.get_points()]
            w = float(e.dxf.get("const_width", 0) or 0)
        elif kind == "LINE":
            pts = [(float(e.dxf.start.x), float(e.dxf.start.y)),
                   (float(e.dxf.end.x), float(e.dxf.end.y))]
            w = 0.05
        else:  # SOLID: filled quad -> outline polygon
            pts = [(float(v[0]), float(v[1])) for v in (e.dxf.vtx0, e.dxf.vtx1, e.dxf.vtx3, e.dxf.vtx2)]
            w = 0.05
        pts = [(x, y) for x, y in pts if math.isfinite(x) and math.isfinite(y)]
        if len(pts) < 2:
            continue
        items.append({"layer": layer, "pts": pts, "w": w})
    return items


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dxf", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--layers", default="TOP,L4_ART")
    ap.add_argument("--bbox", nargs=4, type=float, default=None,
                    metavar=("XMIN", "YMIN", "XMAX", "YMAX"), help="clip window in mm")
    ap.add_argument("--width", type=int, default=1400, help="image width in px")
    args = ap.parse_args(argv)

    layers = {x.strip().upper() for x in args.layers.split(",") if x.strip()}
    items = load(args.dxf, layers)
    if not items:
        print("no polylines found")
        return 2

    xs = sorted(x for it in items for x, _ in it["pts"])
    ys = sorted(y for it in items for _, y in it["pts"])
    if args.bbox:
        xmin, ymin, xmax, ymax = args.bbox
    else:
        # 2-98 percentile: a few degenerate primitives carry absurd coordinates
        k = lambda v, q: v[int(len(v) * q)]
        xmin, xmax = k(xs, 0.02), k(xs, 0.98)
        ymin, ymax = k(ys, 0.02), k(ys, 0.98)
    items = [it for it in items
             if any(xmin <= x <= xmax and ymin <= y <= ymax for x, y in it["pts"])]
    if not items:
        print("nothing inside the bbox")
        return 2

    span = max(xmax - xmin, ymax - ymin)
    scale = (args.width - 40) / span
    height = (ymax - ymin) * scale + 40

    def sx(x): return (x - xmin) * scale + 20
    def sy(y): return (ymax - y) * scale + 20

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{args.width}" height="{height:.1f}" '
           f'viewBox="0 0 {args.width} {height:.1f}">',
           f'<rect width="{args.width}" height="{height:.1f}" fill="#0d1117"/>']
    for it in items:
        color = COLORS.get(it["layer"], "#8b949e")
        pts = " ".join(f"{sx(x):.2f},{sy(y):.2f}" for x, y in it["pts"])
        sw = max(0.8, it["w"] * scale)
        out.append(f'<polyline points="{pts}" fill="none" stroke="{color}" '
                   f'stroke-width="{sw:.2f}" stroke-linecap="round" stroke-linejoin="round" '
                   f'opacity="0.9"/>')
    legend = "  ".join(f'{k}: {sum(1 for i in items if i["layer"] == k)}' for k in sorted(layers))
    out.append(f'<text x="20" y="{height - 8:.1f}" fill="#8b949e" font-size="14" '
               f'font-family="monospace">{legend}   window {xmin:.2f},{ymin:.2f} .. {xmax:.2f},{ymax:.2f} mm</text>')
    out.append("</svg>")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(out), encoding="utf-8")
    print(f"wrote {args.out} ({len(items)} polylines, {args.width}x{height:.0f}px)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
