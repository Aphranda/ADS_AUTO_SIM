#!/usr/bin/env python3
"""SDD21 / SCD21 comparison for two mixed-mode channel exports (stub study).

Both files are AEDT mixed-mode exports (Diff_port*/Comm_port*), so the modes are
read directly: SDD21 = S(Diff2,Diff1), SCD21 = S(Comm2,Diff1).

Usage:
    python tools/plot_stub_compare_svg.py --a stub/channel.s4p --b backdrilled/channel.s4p \
        --label-a "stub 0.64 mm" --label-b "back-drill 0.04 mm" --out results/fig_stub_compare.svg
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import skrf as rf

W, H = 980, 620


def modes(path: Path):
    net = rf.Network(str(path))
    names = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("! Port["):
            idx = int(line.split("Port[")[1].split("]")[0])
            names[idx - 1] = line.split("=")[-1].strip()
    diffs = [k for k, v in sorted(names.items()) if "diff" in v.lower()]
    comms = [k for k, v in sorted(names.items()) if "comm" in v.lower()]
    if len(diffs) < 2 or len(comms) < 2:
        raise SystemExit(f"{path}: not a mixed-mode export ({names})")
    s = net.s
    sdd21 = s[:, diffs[1], diffs[0]]
    scd21 = s[:, comms[1], diffs[0]]
    sdd11 = s[:, diffs[0], diffs[0]]
    return net.f / 1e9, sdd21, scd21, sdd11


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", type=Path, required=True)
    ap.add_argument("--b", type=Path, required=True)
    ap.add_argument("--label-a", default="A")
    ap.add_argument("--label-b", default="B")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--title", default="stub / back-drill comparison (mixed-mode)")
    args = ap.parse_args(argv)

    fa, ia, ca, _ = modes(args.a)
    fb, ib, cb, _ = modes(args.b)
    panels = [("SDD21 (dB)", ia, ib, "#1f6feb", "#d1495b", 0),
              ("SCD21 (dB)", ca, cb, "#1f6feb", "#d1495b", 1)]

    left, top, pw, ph, gap = 110, 110, W - 200, 190, 70
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
             f'font-family="Segoe UI, Arial">',
             '<rect width="100%" height="100%" fill="white"/>',
             f'<text x="40" y="34" font-size="17" fill="#111">{args.title}</text>',
             f'<text x="40" y="56" font-size="11" fill="#666">'
             f'A = {args.label_a} · B = {args.label_b} · mixed-mode ports read directly</text>']

    for label, ya, yb, ca_, cb_, pi in panels:
        py0 = top + pi * (ph + gap)
        allv = np.concatenate([20 * np.log10(np.maximum(np.abs(ya), 1e-9)),
                               20 * np.log10(np.maximum(np.abs(yb), 1e-9))])
        vmin, vmax = float(allv.min()) - 2, float(allv.max()) + 2
        fx = fa[0], fa[-1]

        def X(f):
            return left + (f - fx[0]) / (fx[1] - fx[0]) * pw

        def Y(v):
            return py0 + (vmax - v) / (vmax - vmin) * ph

        parts.append(f'<text x="40" y="{py0 - 10}" font-size="13" fill="#123">{label}</text>')
        parts.append(f'<rect x="{left}" y="{py0}" width="{pw}" height="{ph}" fill="#fbfbfb" '
                     f'stroke="#e2e2e2"/>')
        for t in np.linspace(vmin, vmax, 5):
            parts.append(f'<line x1="{left}" y1="{Y(t):.1f}" x2="{left + pw}" y2="{Y(t):.1f}" '
                         f'stroke="#eeeeee"/>')
            parts.append(f'<text x="{left - 8}" y="{Y(t) + 4:.1f}" font-size="10" fill="#777" '
                         f'text-anchor="end">{t:.0f}</text>')
        for f in np.linspace(fx[0], fx[1], 7):
            parts.append(f'<text x="{X(f):.1f}" y="{py0 + ph + 16}" font-size="10" fill="#777" '
                         f'text-anchor="middle">{f:.0f}</text>')
        for series, colour, dash in ((ya, ca_, ""), (yb, cb_, ' stroke-dasharray="6 4"')):
            v = 20 * np.log10(np.maximum(np.abs(series), 1e-9))
            pts = " ".join(f"{X(f):.1f},{Y(val):.1f}" for f, val in zip(fa, v))
            parts.append(f'<polyline points="{pts}" fill="none" stroke="{colour}" '
                         f'stroke-width="2"{dash}/>')
    parts.append(f'<text x="40" y="{H - 22}" font-size="11" fill="#666">'
                 f'实线 = {args.label_a}，虚线 = {args.label_b}；横轴 GHz</text>')
    parts.append("</svg>")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(parts), encoding="utf-8")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
