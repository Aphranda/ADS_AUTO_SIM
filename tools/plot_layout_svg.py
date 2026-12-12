#!/usr/bin/env python3
"""Plan view (top-down) SVG of chosen layers of an EDB: signal + reference.

Draws every polygon on the requested layers, coloured by net, plus the vias as
small circles, all in one common coordinate frame so layers can be compared
directly. Arc control points (the 1.79e308 sentinels pyedb returns) are dropped.

Usage:
    python tools/plot_layout_svg.py --aedb cutout/TX1_4p.aedb \
        --layers TOP,L4_ART,L3_GND,L2_GND --out fig_layers.svg
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pyedb

NET_COLOURS = {
    "D1_TX1_IN+": "#d1495b",
    "D1_TX1_IN-": "#1f6feb",
    "SIG_P": "#d1495b",
    "SIG_N": "#1f6feb",
    "GND": "#9aa5b1",
}
W = 980


def clean_points(prim):
    out = []
    for p in prim.polygon_data.points:
        x, y = float(p[0]), float(p[1])
        if abs(x) < 1e6 and abs(y) < 1e6:
            out.append((x, y))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--aedb", type=Path, required=True)
    ap.add_argument("--layers", required=True, help="comma separated, drawn top-down")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--title", default="")
    args = ap.parse_args(argv)
    layers = [s.strip() for s in args.layers.split(",")]

    edb = pyedb.Edb(str(args.aedb))
    try:
        raw = edb.modeler.primitives
        prims = list(raw.values()) if hasattr(raw, "values") else list(raw)
        shapes = {}
        for p in prims:
            nm = str(getattr(p, "layer_name", ""))
            if nm in layers:
                shapes.setdefault(nm, []).append(
                    {"net": str(getattr(p, "net_name", "")), "pts": clean_points(p)})
        vias = []
        try:
            for name, inst in edb.padstacks.instances.items():
                pos = inst.position
                vias.append((float(pos[0]), float(pos[1])))
        except Exception:  # noqa: BLE001
            pass
    finally:
        edb.close()

    allpts = [pt for layer in shapes.values() for s in layer for pt in s["pts"]]
    if not allpts:
        raise SystemExit("no geometry on the requested layers")
    xs = [p[0] for p in allpts]
    ys = [p[1] for p in allpts]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    span_x, span_y = max(x1 - x0, 1e-9), max(y1 - y0, 1e-9)

    panel_w = W - 300
    panel_h = int(panel_w * span_y / span_x) if span_x else 300
    panel_h = max(160, min(panel_h, 420))
    gap, top = 66, 92
    H = top + (panel_h + gap) * len(layers) + 40

    def sx(x):
        return 120 + (x - x0) / span_x * panel_w

    def sy(y, py):
        return py + (y1 - y) / span_y * panel_h

    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
             f'font-family="Segoe UI, Arial">',
             '<rect width="100%" height="100%" fill="white"/>',
             f'<text x="40" y="34" font-size="17" fill="#111">'
             f'{args.title or args.aedb.name}</text>',
             f'<text x="40" y="56" font-size="11" fill="#666">'
             f'{len(layers)} layers, common frame x {x0 * 1e3:.2f}–{x1 * 1e3:.2f} mm, '
             f'y {y0 * 1e3:.2f}–{y1 * 1e3:.2f} mm, {len(vias)} vias</text>']

    for i, layer in enumerate(layers):
        py = top + i * (panel_h + gap)
        parts.append(f'<text x="40" y="{py + 18}" font-size="13" fill="#123">{layer}</text>')
        parts.append(f'<rect x="120" y="{py}" width="{panel_w}" height="{panel_h}" '
                     f'fill="#fbfbfb" stroke="#dddddd"/>')
        n_poly = 0
        # ground first, signals on top, so the traces stay readable
        ordered = sorted(shapes.get(layer, []), key=lambda s: 0 if s["net"] == "GND" else 1)
        for shape in ordered:
            pts = shape["pts"]
            if len(pts) < 3:
                continue
            d = " ".join(f"{sx(x):.1f},{sy(y, py):.1f}" for x, y in pts)
            colour = NET_COLOURS.get(shape["net"], "#c8a2c8")
            is_gnd = shape["net"] == "GND"
            parts.append(f'<polygon points="{d}" fill="{colour}" '
                         f'fill-opacity="{0.22 if is_gnd else 0.85}" '
                         f'stroke="{colour}" stroke-width="{0.3 if is_gnd else 1.0}"/>')
            n_poly += 1
        for x, y in vias:
            parts.append(f'<circle cx="{sx(x):.1f}" cy="{sy(y, py):.1f}" r="1.6" '
                         f'fill="#333" fill-opacity="0.7"/>')
        parts.append(f'<text x="{120 + panel_w + 12}" y="{py + 16}" font-size="10.5" fill="#667">'
                     f'{n_poly} polygons</text>')

    lx = 130
    for net, colour in NET_COLOURS.items():
        parts.append(f'<rect x="{lx}" y="{H - 26}" width="12" height="12" fill="{colour}" '
                     f'fill-opacity="0.6" stroke="{colour}"/>')
        parts.append(f'<text x="{lx + 18}" y="{H - 16}" font-size="11" fill="#333">{net}</text>')
        lx += 130
    parts.append(f'<circle cx="{lx}" cy="{H - 20}" r="4" fill="#333" fill-opacity="0.7"/>')
    parts.append(f'<text x="{lx + 12}" y="{H - 16}" font-size="11" fill="#333">via</text>')
    parts.append("</svg>")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(parts), encoding="utf-8")
    print(f"wrote {args.out}  ({len(layers)} panels)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
