#!/usr/bin/env python3
"""Draw a stackup cross-section SVG, top layer at the top, true thickness scale.

Reads one of config/stackups/*.json (layers_bottom_to_top + materials) and draws
copper as filled metal, dielectrics as translucent sheets, with name / material /
thickness / Dk on the right and z elevation on the left. For a signal layer it
also sketches the trace and, when --port is given, the vertical port arrow down
to the reference plane - i.e. the same geometry the solver sees.

Usage:
    python tools/plot_stackup_svg.py --stackup config/stackups/TU933P_2L_TOP.json \
        --out projects/dsp_cpwg_baseline/results/fig_stackup_2L.svg --port 0.3
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

W, H = 940, 660
COPPER = "#b87333"
COPPER_EDGE = "#7a4a1d"
DIEL = "#9ecfe0"
DIEL_EDGE = "#5c93a8"
TRACE = "#f2c14e"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stackup", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--port", action="store_true", help="draw a vertical port arrow")
    ap.add_argument("--title", default="")
    args = ap.parse_args(argv)

    cfg = json.loads(args.stackup.read_text(encoding="utf-8"))
    layers = list(cfg["layers_bottom_to_top"])          # bottom -> top
    mats = cfg.get("materials", {})
    total = sum(float(l["thickness_mm"]) for l in layers) or 1e-9

    left, right = 150, 610
    top0, plot_h = 88, 470
    scale = plot_h / total                               # px per mm

    def info(layer):
        m = mats.get(layer.get("material"), {})
        er = m.get("er")
        df = m.get("loss_tangent")
        bits = [f"t = {float(layer['thickness_mm']) * 1000:.0f} um"]
        if er is not None:
            bits.append(f"Dk {er}")
        if df is not None:
            bits.append(f"Df {df}")
        return "  ·  ".join(bits)

    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
             f'font-family="Segoe UI, Arial">',
             '<rect width="100%" height="100%" fill="white"/>',
             f'<text x="40" y="34" font-size="17" fill="#111">'
             f'{args.title or cfg.get("stackup_id", "stackup")}</text>',
             f'<text x="40" y="56" font-size="11" fill="#666">'
             f'{cfg.get("name", "")}  ·  modelled {total:.3f} mm  ·  '
             f'{len([l for l in layers if l["kind"] == "conductor"])} copper / '
             f'{len([l for l in layers if l["kind"] == "dielectric"])} dielectric</text>']

    # top-to-bottom drawing: reverse the bottom-to-top list
    top_sorted = list(reversed(layers))
    bands, y = {}, float(top0)
    last_label_y = -99.0
    for layer in top_sorted:
        h = max(float(layer["thickness_mm"]) * scale, 3.0)
        bands[layer["name"]] = (y, y + h)
        is_copper = layer["kind"] == "conductor"
        parts.append(f'<rect x="{left}" y="{y:.1f}" width="{right - left}" height="{h:.1f}" '
                     f'fill="{COPPER if is_copper else DIEL}" '
                     f'fill-opacity="{1 if is_copper else 0.55}" '
                     f'stroke="{COPPER_EDGE if is_copper else DIEL_EDGE}" stroke-width="0.8"/>')
        # z tick only when there is room for it (thin copper layers would collide)
        if y - last_label_y >= 12.0:
            parts.append(f'<text x="{left - 12}" y="{y + 4:.1f}" font-size="10" fill="#888" '
                         f'text-anchor="end">z={(total - (y - top0) / scale):.3f}</text>')
            last_label_y = y
        y += h
    parts.append(f'<text x="{left - 12}" y="{y + 4:.1f}" font-size="10" fill="#888" '
                 f'text-anchor="end">z=0.000</text>')

    # label column: evenly spaced rows + leader lines, so thin layers never collide
    col_x = right + 30
    row_step = plot_h / max(len(top_sorted), 1)
    for i, layer in enumerate(top_sorted):
        y0, y1 = bands[layer["name"]]
        row_y = top0 + row_step * (i + 0.5)
        parts.append(f'<line x1="{right}" y1="{(y0 + y1) / 2:.1f}" x2="{col_x - 6}" '
                     f'y2="{row_y - 4:.1f}" stroke="#bbb" stroke-width="0.7"/>')
        parts.append(f'<text x="{col_x}" y="{row_y - 2:.1f}" font-size="12" fill="#123">'
                     f'{layer["name"]}  <tspan fill="#667" font-size="10.5">'
                     f'{layer.get("role", layer["kind"])} · {layer.get("material", "")}</tspan></text>')
        parts.append(f'<text x="{col_x}" y="{row_y + 11:.1f}" font-size="10.5" fill="#667">'
                     f'{info(layer)}</text>')

    # signal trace + reference + port arrow
    copper = [l for l in layers if l["kind"] == "conductor"]
    if copper:
        sig = cfg.get("geometry", {}).get("signal_layer", copper[-1]["name"])
        ref = cfg.get("geometry", {}).get("reference_ground_layer", copper[0]["name"])
        pos, ys = 0.0, top0
        ytop = {}
        for layer in reversed(layers):
            h = max(float(layer["thickness_mm"]) * scale, 3.0)
            ytop[layer["name"]] = (ys, ys + h)
            ys += h
        if sig in ytop and ref in ytop:
            sy0, sy1 = ytop[sig]
            ry0, ry1 = ytop[ref]
            cx = (left + right) / 2
            parts.append(f'<rect x="{cx - 46:.1f}" y="{sy0:.1f}" width="92" height="{max(sy1 - sy0, 4):.1f}" '
                         f'fill="{TRACE}" stroke="#9a6b00" stroke-width="0.8"/>')
            parts.append(f'<text x="{cx + 54:.1f}" y="{sy0 + 12:.1f}" font-size="11" fill="#7a5a00">trace</text>')
            parts.append(f'<rect x="{cx - 46:.1f}" y="{ry0:.1f}" width="92" height="{max(ry1 - ry0, 4):.1f}" '
                         f'fill="#555" stroke="#222" stroke-width="0.8"/>')
            parts.append(f'<text x="{cx + 54:.1f}" y="{ry0 + 12:.1f}" font-size="11" fill="#333">reference</text>')
            if args.port:
                parts.append(f'<line x1="{cx - 12:.1f}" y1="{sy0:.1f}" x2="{cx - 12:.1f}" y2="{ry0:.1f}" '
                             f'stroke="#c0392b" stroke-width="2" marker-end="url(#ar)"/>')
                parts.append(f'<text x="{cx - 18:.1f}" y="{(sy0 + ry0) / 2:.1f}" font-size="11" fill="#c0392b" '
                             f'text-anchor="end">wave port</text>')
                parts.append('<defs><marker id="ar" markerWidth="8" markerHeight="8" refX="4" refY="4" '
                             'orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="#c0392b"/></marker></defs>')

    parts.append(f'<text x="40" y="{H - 22}" font-size="11" fill="#666">'
                 f'纵向按真实厚度比例绘制（1 mm = {scale:.0f} px）；信号层与参考层同时给出'
                 f'{"，红箭头为竖直波端口方向" if args.port else ""}。</text>')
    parts.append("</svg>")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(parts), encoding="utf-8")
    print(f"wrote {args.out}  ({len(layers)} layers, {total:.3f} mm)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
