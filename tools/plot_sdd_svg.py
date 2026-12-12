#!/usr/bin/env python3
"""Plot differential S-parameters and differential input impedance to SVG.

No matplotlib on this machine, so the SVG is written directly (same approach as
the other plot_*_svg tools in this repo).

The port order comes from the Touchstone header; pass it explicitly when the file
is not (P1_T1, P1_T2, P2_T1, P2_T2):

    python tools/plot_sdd_svg.py --s4p a.s4p --out a.svg                 # (1,2)(3,4)
    python tools/plot_sdd_svg.py --s4p a.s4p --out a.svg --pairs 1,3,2,4 # (1,3)(2,4)

Why this matters: ROUND_25 scored TX1_wave_40g.s4p with the wrong pairing and read
"port faces interconnect"; with (1,3)(2,4) the same file is a plain mismatched
line. Always read the `! Port[n] = ...` lines first.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import skrf as rf

W, H = 820, 620
COLOURS = {"sdd11": "#c0392b", "sdd21": "#1f6feb", "zdiff": "#0a7d4f"}


def mm_sdd(net, pairs):
    a, b, c, d = pairs
    s = net.s
    sdd11 = 0.5 * (s[:, a, a] - s[:, a, b] - s[:, b, a] + s[:, b, b])
    sdd21 = 0.5 * (s[:, c, a] - s[:, c, b] - s[:, d, a] + s[:, d, b])
    scd21 = 0.5 * (s[:, c, a] + s[:, c, b] - s[:, d, a] - s[:, d, b])
    zin = 100.0 * (1 + sdd11) / (1 - sdd11)
    return sdd11, sdd21, scd21, zin


def db(x):
    return 20 * np.log10(np.maximum(np.abs(x), 1e-12))


def polyline(f, y, xmap, ymap):
    pts = " ".join(f"{xmap(fx):.1f},{ymap(v):.1f}" for fx, v in zip(f, y))
    return f'<polyline fill="none" stroke-width="1.6" points="{pts}"/>'


def ticks(lo, hi, n=6):
    """Nice ticks: step from {1,2,5} x 10^k so labels read -60, -40, -20, 0."""
    span = max(hi - lo, 1e-9)
    raw = span / n
    mag = 10 ** np.floor(np.log10(raw))
    step = min((m * mag for m in (1, 2, 5, 10)), key=lambda s: abs(s - raw))
    start = np.ceil(lo / step) * step
    out = []
    v = start
    while v <= hi + 1e-9:
        out.append(float(v))
        v += step
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--s4p", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--pairs", default="1,2,3,4",
                    help="port numbers for near-T1,near-T2,far-T1,far-T2 (1-based)")
    ap.add_argument("--title", default="")
    args = ap.parse_args(argv)

    pairs = [int(x) - 1 for x in args.pairs.split(",")]
    net = rf.Network(str(args.s4p))
    f_ghz = net.f / 1e9
    sdd11, sdd21, scd21, zin = mm_sdd(net, pairs)

    # panel 1: dB, autoscaled to the data with a floor
    d11, d21 = db(sdd11), db(sdd21)
    lo = max(-60.0, float(np.nanmin([d11.min(), d21.min()])) - 4)
    hi = min(2.0, max(0.0, float(np.nanmax([d11.max(), d21.max()])) + 2))
    # panel 2: differential input impedance
    z = np.real(zin)
    zlo = max(0.0, float(np.nanmin(z)) - 15)
    zhi = float(np.nanmax(z)) + 15

    def make_panel(top, height, lo_v, hi_v, series, ylabel):
        left, right = 78, W - 40
        xmap = lambda fx: left + (fx - f_ghz[0]) / max(f_ghz[-1] - f_ghz[0], 1e-9) * (right - left)
        ymap = lambda v: top + (hi_v - v) / max(hi_v - lo_v, 1e-9) * height
        out = [f'<rect x="{left}" y="{top}" width="{right - left}" height="{height}" '
               f'fill="#fbfbfb" stroke="#cccccc"/>']
        for v in ticks(lo_v, hi_v, 6):
            out.append(f'<line x1="{left}" y1="{ymap(v):.1f}" x2="{right}" y2="{ymap(v):.1f}" '
                       f'stroke="#e6e6e6"/>')
            out.append(f'<text x="{left - 8}" y="{ymap(v) + 4:.1f}" font-size="11" '
                       f'text-anchor="end" fill="#555">{v:.0f}</text>')
        for fv in ticks(f_ghz[0], f_ghz[-1], 8):
            out.append(f'<line x1="{xmap(fv):.1f}" y1="{top}" x2="{xmap(fv):.1f}" '
                       f'y2="{top + height}" stroke="#e6e6e6"/>')
            out.append(f'<text x="{xmap(fv):.1f}" y="{top + height + 16}" font-size="11" '
                       f'text-anchor="middle" fill="#555">{fv:.1f}</text>')
        for label, values, colour in series:
            out.append(polyline(f_ghz, values, xmap, ymap).replace(
                'stroke-width="1.6"', f'stroke="{colour}" stroke-width="1.6"'))
        out.append(f'<text x="16" y="{top + height / 2:.1f}" font-size="12" fill="#333" '
                   f'transform="rotate(-90 16 {top + height / 2:.1f})">{ylabel}</text>')
        legend_x = W - 200
        for i, (label, _v, colour) in enumerate(series):
            out.append(f'<line x1="{legend_x}" y1="{top + 18 + 18 * i}" x2="{legend_x + 26}" '
                       f'y2="{top + 18 + 18 * i}" stroke="{colour}" stroke-width="2"/>')
            out.append(f'<text x="{legend_x + 32}" y="{top + 22 + 18 * i}" font-size="12" '
                       f'fill="#333">{label}</text>')
        return out

    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
             f'font-family="Segoe UI, Arial">',
             '<rect width="100%" height="100%" fill="white"/>',
             f'<text x="78" y="26" font-size="16" fill="#111">{args.title or args.s4p.name}</text>',
             f'<text x="78" y="44" font-size="11" fill="#666">pairs used: '
             f'{args.pairs}  ·  points {len(f_ghz)}  ·  '
             f'{f_ghz[0]:.3g}–{f_ghz[-1]:.3g} GHz</text>']
    parts += make_panel(64, 220, lo, hi,
                        [("SDD11", d11, COLOURS["sdd11"]), ("SDD21", d21, COLOURS["sdd21"])],
                        "dB")
    parts += make_panel(340, 200, zlo, zhi, [("Re Zdiff in", z, COLOURS["zdiff"])], "ohm")
    parts.append(f'<text x="78" y="{H - 18}" font-size="11" fill="#666">'
                 f'Re Zdiff in = 100*(1+SDD11)/(1-SDD11), differential reference 100 ohm; '
                 f'SCD21 worst {db(scd21).max():.1f} dB</text>')
    parts.append("</svg>")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(parts), encoding="utf-8")
    print(f"wrote {args.out}  ({len(f_ghz)} points)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
