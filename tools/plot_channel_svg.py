#!/usr/bin/env python3
"""Two-panel SVG of a built HFSS channel from its build.json solids.

Panel A: plan view (x-y) of every solid that lies on L1/L6 (pads, traces) plus
         the via barrels as circles; a zoom of the connector region.
Panel B: side view (x-z) of the stackup with the trace/pad/via/ground-via
         columns, so "pad -> via -> bottom trace" is visible as a section.

Nothing is invented: every coordinate comes from the AEDT read-back bbox in
build.json (`solids[*].bbox_mm`), which is what makes the figure auditable
against the model.

Usage:
    python tools/plot_channel_svg.py --build projects/Diff_Via_Sim/rebuild/s2_connector/build.json \
        --out results/fig_channel_s2.svg [--zoom 4]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

W = 980
COL_PAD = "#f2c14e"
COL_TRACE_A = "#1f6feb"
COL_TRACE_B = "#d1495b"
COL_VIA = "#333333"
COL_GND = "#2e8b57"
COL_PLANE = "#c9d3dd"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--zoom", type=float, default=4.0, help="zoom window length at the connector, mm")
    ap.add_argument("--title", default="")
    args = ap.parse_args(argv)

    b = json.loads(args.build.read_text(encoding="utf-8"))
    # prefer the planned per-solid geometry: after the boolean unions the read-back
    # bbox of a united solid spans every layer it touches (one block for the whole
    # signal path), which is useless for a plan/side drawing
    solids = b.get("plan_solids") or b.get("solids") or []
    source = "plan" if b.get("plan_solids") else "AEDT read-back"
    stub_mm = b.get("stub_mm") or 0.0
    stub_txt = f"（残桩 {stub_mm:.3f} mm）" if stub_mm else ""
    by_name = {s["name"]: s for s in solids}

    def bb(name):
        s = by_name.get(name)
        return s["bbox_mm"] if s else None

    # ---- panel A: plan ----------------------------------------------------
    x_lo = min(s["bbox_mm"][0][0] for s in solids)
    x_hi = max(s["bbox_mm"][1][0] for s in solids)
    # plan-view y range = the copper band only (the air box spans +/-13 mm and
    # squashes everything into a thin strip)
    copper = [s for s in solids if s["name"].startswith(("trace", "pad", "connector", "gnd_"))]
    y_lo = min(s["bbox_mm"][0][1] for s in copper)
    y_hi = max(s["bbox_mm"][1][1] for s in copper)
    margin = max((y_hi - y_lo) * 0.15, 0.2)
    y_lo -= margin
    y_hi += margin
    ax, ay = 120, 96
    aw = W - ax - 260
    ah = int(aw * (y_hi - y_lo) / max(x_hi - x_lo, 1e-9))
    ah = max(180, min(ah, 230))

    def px(x):
        return ax + (x - x_lo) / (x_hi - x_lo) * aw

    def py(y):
        return ay + (y_hi - y) / (y_hi - y_lo) * ah

    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="900" '
             f'font-family="Segoe UI, Arial">',
             '<rect width="100%" height="100%" fill="white"/>',
             f'<text x="40" y="34" font-size="17" fill="#111">'
             f'{args.title or args.build.parent.name}</text>',
             f'<text x="40" y="56" font-size="11" fill="#666">'
             f'stage={b.get("stage")} scheme={b.get("port_scheme")} · '
             f'connector={b.get("connector")} · solids={len(solids)} · '
             f'x {x_lo:.2f}–{x_hi:.2f} mm, y {y_lo:.2f}–{y_hi:.2f} mm</text>',
             f'<text x="40" y="{ay - 12}" font-size="13" fill="#123">plan view (x-y)</text>']

    # planes as a light background band
    for s in solids:
        if s["name"].startswith("plane_L"):
            parts.append(f'<rect x="{px(s["bbox_mm"][0][0]):.1f}" y="{py(s["bbox_mm"][1][1]):.1f}" '
                         f'width="{px(s["bbox_mm"][1][0]) - px(s["bbox_mm"][0][0]):.1f}" '
                         f'height="{max(py(s["bbox_mm"][0][1]) - py(s["bbox_mm"][1][1]), 1):.1f}" '
                         f'fill="{COL_PLANE}" fill-opacity="0.35"/>')
    order = [("trace_L1_", COL_TRACE_A), ("trace_L6_", COL_TRACE_B),
             ("connector_pad_", COL_PAD), ("pad_L1_", COL_PAD), ("pad_L6_", COL_PAD)]
    for prefix, colour in order:
        for s in solids:
            if not s["name"].startswith(prefix):
                continue
            x0, y0 = s["bbox_mm"][0][0], s["bbox_mm"][0][1]
            x1, y1 = s["bbox_mm"][1][0], s["bbox_mm"][1][1]
            parts.append(f'<rect x="{px(x0):.1f}" y="{py(y1):.1f}" width="{px(x1) - px(x0):.1f}" '
                         f'height="{max(py(y0) - py(y1), 1.2):.1f}" fill="{colour}" fill-opacity="0.85" '
                         f'stroke="#333" stroke-width="0.3"/>')
    for s in solids:
        if "_barrel" in s["name"] or s["name"].startswith("gnd_barrel"):
            x0, y0 = s["bbox_mm"][0][0], s["bbox_mm"][0][1]
            x1, y1 = s["bbox_mm"][1][0], s["bbox_mm"][1][1]
            r = max((x1 - x0) / 2, 0.03)
            colour = COL_GND if s["name"].startswith("gnd_") else COL_VIA
            parts.append(f'<circle cx="{px((x0 + x1) / 2):.1f}" cy="{py((y0 + y1) / 2):.1f}" '
                         f'r="{max(px(x0 + r) - px(x0), 1.2):.1f}" fill="{colour}" fill-opacity="0.9"/>')

    # connector zoom
    zx1 = x_lo + args.zoom
    zay = ay + ah + 54
    zaw = 360
    zah = int(zaw * (y_hi - y_lo) / max(zx1 - x_lo, 1e-9))
    zah = max(120, min(zah, 200))

    def zpx(x):
        return ax + (x - x_lo) / (zx1 - x_lo) * zaw

    def zpy(y):
        return zay + (y_hi - y) / (y_hi - y_lo) * zah

    parts.append(f'<text x="40" y="{zay - 10}" font-size="13" fill="#123">'
                 f'connector zoom (x {x_lo:.2f}–{zx1:.2f} mm)</text>')
    parts.append(f'<rect x="{ax}" y="{zay}" width="{zaw}" height="{zah}" fill="#fbfbfb" stroke="#ddd"/>')
    for prefix, colour in order:
        for s in solids:
            if not s["name"].startswith(prefix):
                continue
            x0, y0 = s["bbox_mm"][0][0], s["bbox_mm"][0][1]
            x1, y1 = s["bbox_mm"][1][0], s["bbox_mm"][1][1]
            if x0 >= zx1:
                continue
            parts.append(f'<rect x="{zpx(x0):.1f}" y="{zpy(y1):.1f}" '
                         f'width="{max(zpx(min(x1, zx1)) - zpx(x0), 0.8):.1f}" '
                         f'height="{max(zpy(y0) - zpy(y1), 1.2):.1f}" fill="{colour}" '
                         f'fill-opacity="0.85" stroke="#333" stroke-width="0.3"/>')
    # dimensions from the actual bbox
    pa, pb = bb("connector_pad_a"), bb("connector_pad_b")
    ta, tb = bb("trace_L1_a"), bb("trace_L1_b")
    if pa and ta:
        parts.append(f'<text x="{ax + zaw + 18}" y="{zay + 16}" font-size="11" fill="#333">'
                     f'pad {pa[1][0] - pa[0][0]:.3f} × {pa[1][1] - pa[0][1]:.3f} mm</text>')
    if ta and tb:
        parts.append(f'<text x="{ax + zaw + 18}" y="{zay + 34}" font-size="11" fill="#333">'
                     f'trace_w {ta[1][1] - ta[0][1]:.3f} mm · pitch '
                     f'{(tb[0][1] + tb[1][1]) / 2 - (ta[0][1] + ta[1][1]) / 2:.3f} mm</text>')
        parts.append(f'<text x="{ax + zaw + 18}" y="{zay + 52}" font-size="11" fill="#667">'
                     f'pad 中心 y = {(pa[0][1] + pa[1][1]) / 2:+.3f} mm（应等于 -pitch/2）</text>'
                     if pa else '')

    # ---- panel B: side view (x-z) ----------------------------------------
    sx, sy = 120, zay + zah + 70
    sw = W - sx - 260
    z_lo = min(s["bbox_mm"][0][2] for s in solids if s["name"].startswith(("plane", "diel", "trace")))
    z_hi = max(s["bbox_mm"][1][2] for s in solids if s["name"].startswith(("plane", "diel", "trace")))
    sh = 170

    def szx(x):
        return sx + (x - x_lo) / (x_hi - x_lo) * sw

    def szy(z):
        return sy + (z_hi - z) / (z_hi - z_lo) * sh

    parts.append(f'<text x="40" y="{sy - 10}" font-size="13" fill="#123">'
                 f'side view (x-z): L1 trace -> via -> trace on L{b.get("bottom_layer", 6)}'
                 f'{stub_txt}</text>')
    parts.append(f'<rect x="{sx}" y="{sy}" width="{sw}" height="{sh}" fill="#fbfbfb" stroke="#ddd"/>')
    for s in solids:
        if not s["name"].startswith(("diel_", "plane_L")):
            continue
        x0, z0 = s["bbox_mm"][0][0], s["bbox_mm"][0][2]
        x1, z1 = s["bbox_mm"][1][0], s["bbox_mm"][1][2]
        colour = COL_PLANE if s["name"].startswith("plane") else "#e8f1f5"
        parts.append(f'<rect x="{szx(x0):.1f}" y="{szy(z1):.1f}" width="{szx(x1) - szx(x0):.1f}" '
                     f'height="{max(szy(z0) - szy(z1), 0.8):.1f}" fill="{colour}" stroke="#c3ccd4" stroke-width="0.2"/>')
    for s in solids:
        if not s["name"].startswith(("trace_", "connector_pad_")):
            continue
        x0, z0 = s["bbox_mm"][0][0], s["bbox_mm"][0][2]
        x1, z1 = s["bbox_mm"][1][0], s["bbox_mm"][1][2]
        colour = COL_TRACE_A if s["name"].endswith("_a") else COL_TRACE_B
        if s["name"].startswith("connector_pad_"):
            colour = COL_PAD
        parts.append(f'<rect x="{szx(x0):.1f}" y="{szy(z1):.1f}" width="{max(szx(x1) - szx(x0), 0.8):.1f}" '
                     f'height="{max(szy(z0) - szy(z1), 1.2):.1f}" fill="{colour}"/>')
    for s in solids:
        if "barrel" not in s["name"]:
            continue
        xc = (s["bbox_mm"][0][0] + s["bbox_mm"][1][0]) / 2
        z0, z1 = s["bbox_mm"][0][2], s["bbox_mm"][1][2]
        colour = COL_GND if s["name"].startswith("gnd_") else COL_VIA
        parts.append(f'<line x1="{szx(xc):.1f}" y1="{szy(z1):.1f}" x2="{szx(xc):.1f}" '
                     f'y2="{szy(z0):.1f}" stroke="{colour}" stroke-width="1.6"/>')

    # legend
    lx, ly = 640, ay + 4
    for i, (label, colour) in enumerate((("L1 trace / pad", COL_PAD),
                                         (f'bottom trace (L{b.get("bottom_layer", 6)})', COL_TRACE_B),
                                         ("signal via", COL_VIA), ("ground via", COL_GND),
                                         ("plane", COL_PLANE))):
        parts.append(f'<rect x="{lx}" y="{ly + 18 * i}" width="12" height="12" fill="{colour}" '
                     f'fill-opacity="0.85" stroke="#555" stroke-width="0.3"/>')
        parts.append(f'<text x="{lx + 18}" y="{ly + 28 + 18 * i}" font-size="11" fill="#333">{label}</text>')

    parts.append(f'<text x="40" y="{sy + sh + 34}" font-size="10.5" fill="#666">'
                 f'坐标来源：{source}（{len(solids)} 个实体）'
                 + ("" if source == "plan" else
                    f'，bbox_match={sum(1 for s in solids if s.get("bbox_match"))}/{len(solids)}')
                 + '</text>')
    parts.append("</svg>")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(parts), encoding="utf-8")
    print(f"wrote {args.out}  ({len(solids)} solids)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
