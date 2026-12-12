#!/usr/bin/env python3
"""Heatmap SVG of a parametric grid: Zdiff(w, s) from runs_param_grid.py output.

Cells are coloured by Zdiff with 100 ohm as green and +/-10 % as red; each cell
prints the value, so the figure is readable without a colour bar. Missing points
are drawn grey and labelled with their status.

Usage:
    python tools/plot_param_heatmap_svg.py --grid results/param/param_grid.json \
        --out results/fig_param_zdiff.svg
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

W = 760


def colour(value: float) -> str:
    if value is None:
        return "#d9d9d9"
    d = abs(value - 100.0) / 10.0          # 0 at 100 ohm, 1 at +/-10 %
    d = min(d, 1.0)
    r = int(40 + 180 * d)
    g = int(150 - 90 * d)
    b = int(70 - 20 * d)
    return f"rgb({r},{g},{b})"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--grid", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--title", default="Zdiff(w, s) parametric grid")
    args = ap.parse_args(argv)

    data = json.loads(args.grid.read_text(encoding="utf-8"))
    rows = data["rows"]
    ws = sorted({r["w_mil"] for r in rows})
    ss = sorted({r["s_mil"] for r in rows}, reverse=True)
    by_key = {(r["w_mil"], r["s_mil"]): r for r in rows}

    cell = 108
    left, top = 150, 120
    width = left + cell * len(ws) + 40
    height = top + cell * len(ss) + 130

    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
             f'font-family="Segoe UI, Arial">',
             '<rect width="100%" height="100%" fill="white"/>',
             f'<text x="40" y="38" font-size="17" fill="#111">{args.title}</text>',
             f'<text x="40" y="60" font-size="11" fill="#666">'
             f'w (mil) on x, s (mil) on y · cell = Zdiff mean over the band · '
             f'100 Ω ±10 % gate</text>',
             f'<text x="40" y="{top + cell * len(ss) / 2:.0f}" font-size="12" fill="#333" '
             f'transform="rotate(-90 40 {top + cell * len(ss) / 2:.0f})">s (mil)</text>']

    for j, s in enumerate(ss):
        parts.append(f'<text x="{left - 12}" y="{top + j * cell + cell / 2 + 4:.0f}" '
                     f'font-size="12" fill="#333" text-anchor="end">{s:g}</text>')
    for i, w in enumerate(ws):
        parts.append(f'<text x="{left + i * cell + cell / 2:.0f}" y="{top - 14}" '
                     f'font-size="12" fill="#333" text-anchor="middle">{w:g}</text>')

    for j, s in enumerate(ss):
        for i, w in enumerate(ws):
            r = by_key.get((w, s), {})
            v = r.get("zdiff_mean_ohm")
            x, y = left + i * cell, top + j * cell
            parts.append(f'<rect x="{x + 2}" y="{y + 2}" width="{cell - 4}" height="{cell - 4}" '
                         f'rx="6" fill="{colour(v)}" stroke="#ffffff" stroke-width="2"/>')
            if v is None:
                parts.append(f'<text x="{x + cell / 2}" y="{y + cell / 2}" font-size="11" '
                             f'fill="#333" text-anchor="middle">{r.get("status", "missing")}</text>')
            else:
                parts.append(f'<text x="{x + cell / 2}" y="{y + cell / 2 - 2}" font-size="17" '
                             f'fill="#08121c" text-anchor="middle">{v:.1f}</text>')
                parts.append(f'<text x="{x + cell / 2}" y="{y + cell / 2 + 16}" font-size="10" '
                             f'fill="#08121c" text-anchor="middle">Ω</text>')

    # gate reference swatches
    ly = height - 44
    for k, (label, val) in enumerate((("95.0", 95.0), ("100.0", 100.0), ("105.0", 105.0))):
        parts.append(f'<rect x="{left + k * 120}" y="{ly}" width="20" height="14" '
                     f'fill="{colour(val)}"/>')
        parts.append(f'<text x="{left + k * 120 + 26}" y="{ly + 12}" font-size="11" fill="#333">'
                     f'{label} Ω</text>')
    parts.append(f'<text x="{left + 3 * 120 + 40}" y="{ly + 12}" font-size="11" fill="#667">'
                 f'grey = 未解出（见 status）</text>')
    parts.append("</svg>")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(parts), encoding="utf-8")
    print(f"wrote {args.out}  ({len(rows)} points)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
