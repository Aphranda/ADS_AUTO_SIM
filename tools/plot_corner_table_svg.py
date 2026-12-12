#!/usr/bin/env python3
"""Corner-table SVG from runs/param_channel_sweep.json (one group per metric).

Bars per variant for Zdiff mean / min, SDD11 worst and SCD21 worst, with the gate
thresholds drawn as dashed lines, so a corner study is one picture instead of a
table nobody re-reads.

Usage:
    python tools/plot_corner_table_svg.py --sweep runs/param_channel_sweep.json \
        --out results/fig_corner_table.svg
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

W = 980
PANELS = [
    ("zdiff_mean_ohm", "Zdiff mean (ohm)", [85, 95, 100, 105, 115], 95.0, 105.0),
    ("zdiff_min_ohm", "Zdiff min (ohm)", [70, 80, 90, 100], None, None),
    ("sdd11_worst_db", "SDD11 worst (dB)", [-25, -20, -15, -12, -5, 0], -15.0, None),
    ("scd21_worst_db", "SCD21 worst (dB)", [-40, -30, -22, -15, -5], -22.0, None),
]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sweep", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--title", default="")
    args = ap.parse_args(argv)

    d = json.loads(args.sweep.read_text(encoding="utf-8"))
    rows = d["rows"]
    tags = [r["tag"] for r in rows]

    left, top = 110, 110
    panel_w = W - left - 60
    panel_h = 150
    gap = 58
    H = top + len(PANELS) * (panel_h + gap) + 60

    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
             f'font-family="Segoe UI, Arial">',
             '<rect width="100%" height="100%" fill="white"/>',
             f'<text x="40" y="34" font-size="17" fill="#111">'
             f'{args.title or args.sweep.name}</text>',
             f'<text x="40" y="56" font-size="11" fill="#666">'
             f'{d.get("verdict")} · solved {d.get("solved")}/{d.get("variants")} · '
             f'{d.get("elapsed_s")} s · spec {Path(d.get("spec", "")).name}</text>']

    for pi, (key, label, ticks, lo_gate, hi_gate) in enumerate(PANELS):
        py = top + pi * (panel_h + gap)
        vals = [r.get("metrics", {}).get(key) for r in rows]
        finite = [v for v in vals if isinstance(v, (int, float))]
        if not finite:
            continue
        vmin, vmax = min(min(finite), ticks[0]), max(max(finite), ticks[-1])
        pad = (vmax - vmin) * 0.15 or 1.0
        vmin, vmax = vmin - pad, vmax + pad

        def ymap(v):
            return py + (vmax - v) / (vmax - vmin) * panel_h

        parts.append(f'<text x="40" y="{py - 10}" font-size="13" fill="#123">{label}</text>')
        parts.append(f'<rect x="{left}" y="{py}" width="{panel_w}" height="{panel_h}" '
                     f'fill="#fbfbfb" stroke="#e2e2e2"/>')
        for t in ticks:
            if vmin <= t <= vmax:
                dash = ""
                colour = "#dddddd"
                if (lo_gate is not None and t == lo_gate) or (hi_gate is not None and t == hi_gate):
                    dash = ' stroke-dasharray="5 4"'
                    colour = "#c0392b"
                parts.append(f'<line x1="{left}" y1="{ymap(t):.1f}" x2="{left + panel_w}" '
                             f'y2="{ymap(t):.1f}" stroke="{colour}"{dash}/>')
                parts.append(f'<text x="{left - 10}" y="{ymap(t) + 4:.1f}" font-size="10" '
                             f'fill="#777" text-anchor="end">{t:g}</text>')
        slot = panel_w / max(len(rows), 1)
        for i, (tag, v) in enumerate(zip(tags, vals)):
            if not isinstance(v, (int, float)):
                continue
            bx = left + slot * i + slot * 0.22
            bw = slot * 0.56
            # bar from the panel floor to the value (bars from v to v would be
            # invisible - the first render had zero-height columns)
            y_top, y_floor = ymap(v), ymap(vmin)
            y0, y1 = y_top, y_floor
            colour = "#1f6feb" if v >= 0 else "#0a7d4f"
            parts.append(f'<rect x="{bx:.1f}" y="{min(y_top, y_floor):.1f}" width="{bw:.1f}" '
                         f'height="{abs(y_floor - y_top):.1f}" fill="{colour}" fill-opacity="0.75"/>')
            parts.append(f'<text x="{bx + bw / 2:.1f}" y="{min(y_top, y_floor) - 4:.1f}" font-size="11" '
                         f'fill="#123" text-anchor="middle">{v:g}</text>')
            if pi == 0:
                parts.append(f'<text x="{bx + bw / 2:.1f}" y="{py + panel_h + 18}" font-size="11" '
                             f'fill="#333" text-anchor="middle">{tag}</text>')
    parts.append(f'<text x="40" y="{H - 18}" font-size="10.5" fill="#666">'
                 f'红色虚线 = 判据门限（Zdiff 95–105 Ω / SDD11 ≤ -15 dB / SCD21 ≤ -22 dB）</text>')
    parts.append("</svg>")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(parts), encoding="utf-8")
    print(f"wrote {args.out} ({len(rows)} variants)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
