"""Compute differential S-parameters from a 4-port Touchstone and plot SVGs.

Pure numpy + stdlib: no AEDT needed, so results can be re-plotted any time.

Input port order (as created by build_diff_via_pcb.add_edge_ports):
    1 = P1a (L1 trace a, x=0)      2 = P1b (L1 trace b, x=0)
    3 = P2a (L6 trace a, x=60)     4 = P2b (L6 trace b, x=60)
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path

import numpy as np


def parse_touchstone(path: Path) -> tuple[np.ndarray, np.ndarray, int]:
    freqs: list[float] = []
    rows: list[list[complex]] = []
    import re as _re

    match = _re.search(r"\.s(\d+)p$", path.name, _re.IGNORECASE)
    nport = int(match.group(1)) if match else 0
    scale = 1e9
    data_format = "MA"
    buf: list[float] = []
    for raw in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        if not line or line[0] in "![":
            continue
        if line[0] == "#":
            parts = line.upper().split()
            if "HZ" in parts:
                scale = 1.0
            elif "KHZ" in parts:
                scale = 1e3
            elif "MHZ" in parts:
                scale = 1e6
            elif "GHZ" in parts:
                scale = 1e9
            for fmt in ("DB", "MA", "RI"):
                if fmt in parts:
                    data_format = fmt
            continue
        if line[0].isalpha() and "=" in line:
            continue
        buf.extend(float(v) for v in line.replace(",", " ").split())
        need = 1 + 2 * nport * nport
        while nport and len(buf) >= need:
            chunk, buf = buf[:need], buf[need:]
            freqs.append(chunk[0] * scale / 1e9)
            m = chunk[1:]
            vals = []
            for i in range(nport * nport):
                a, b = m[2 * i], m[2 * i + 1]
                if data_format == "RI":
                    vals.append(complex(a, b))
                elif data_format == "DB":
                    vals.append((10.0 ** (a / 20.0)) *
                                complex(math.cos(math.radians(b)), math.sin(math.radians(b))))
                else:  # MA: magnitude / angle in degrees
                    vals.append(a * complex(math.cos(math.radians(b)), math.sin(math.radians(b))))
            rows.append(vals)
    return np.array(freqs), np.array(rows, dtype=complex), nport


def db(v: np.ndarray) -> np.ndarray:
    return 20.0 * np.log10(np.abs(v) + 1e-15)


def tdr(freq_ghz: np.ndarray, s11: np.ndarray, z0: float = 100.0, rise_ps: float = 10.0):
    n = 2 * (len(freq_ghz) - 1)
    df = (freq_ghz[1] - freq_ghz[0]) * 1e9
    h = np.fft.irfft(s11, n=n)
    t_ns = np.arange(n) / (n * df) * 1e9
    step = np.cumsum(h)
    step = step / max(step[-1], 1e-30)
    sigma = rise_ps / 2.355
    dt = t_ns[1] - t_ns[0]
    k = np.arange(-max(1, int(8 * sigma / dt)), max(1, int(8 * sigma / dt)) + 1) * dt
    kernel = np.exp(-0.5 * (k / sigma) ** 2)
    kernel /= kernel.sum()
    step_f = np.convolve(step, kernel, mode="same")
    return t_ns, z0 * (1 + step_f) / (1 - step_f + 1e-12)


def svg(xs, ys, path: Path, title: str, ylabel: str = "dB") -> None:
    w, h, m = 900, 500, 80
    x0, x1 = float(min(xs)), float(max(xs))
    y0, y1 = float(min(ys)), float(max(ys))
    if y1 - y0 < 1e-9:
        y1 = y0 + 1.0
    pad = (y1 - y0) * 0.08
    y0 -= pad
    y1 += pad
    px = lambda x: m + (x - x0) / (x1 - x0) * (w - 2 * m)
    py = lambda y: h - m - (y - y0) / (y1 - y0) * (h - 2 * m)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
           f'font-family="Segoe UI, Arial">',
           f'<rect width="{w}" height="{h}" fill="#fff"/>',
           f'<text x="{w/2}" y="30" text-anchor="middle" font-size="18" fill="#111">{title}</text>']
    for i in range(6):
        yv = y0 + (y1 - y0) * i / 5
        out.append(f'<line x1="{m}" y1="{py(yv):.1f}" x2="{w-m}" y2="{py(yv):.1f}" stroke="#e9e9e9"/>')
        out.append(f'<text x="{m-9}" y="{py(yv)+4:.1f}" text-anchor="end" font-size="11" fill="#444">{yv:.1f}</text>')
    for i in range(7):
        xv = x0 + (x1 - x0) * i / 6
        out.append(f'<text x="{px(xv):.1f}" y="{h-m+18}" text-anchor="middle" font-size="11" fill="#444">{xv:.0f}</text>')
    out.append(f'<line x1="{m}" y1="{h-m}" x2="{w-m}" y2="{h-m}" stroke="#333"/>')
    out.append(f'<line x1="{m}" y1="{m}" x2="{m}" y2="{h-m}" stroke="#333"/>')
    out.append(f'<text x="{w/2}" y="{h-18}" text-anchor="middle" font-size="13" fill="#222">Frequency (GHz)</text>')
    out.append(f'<text x="20" y="{h/2}" text-anchor="middle" font-size="13" fill="#222" '
               f'transform="rotate(-90 20 {h/2})">{ylabel}</text>')
    pts = " ".join(f"{px(x):.1f},{py(y):.1f}" for x, y in zip(xs, ys))
    out.append(f'<polyline points="{pts}" fill="none" stroke="#c0392b" stroke-width="2.2"/>')
    out.append("</svg>")
    path.write_text("\n".join(out), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--touchstone", type=Path, required=True)
    ap.add_argument("--out-dir", type=Path, required=True)
    args = ap.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    f, s, nport = parse_touchstone(args.touchstone)
    if nport != 4:
        raise SystemExit(f"expected a 4-port Touchstone, got {nport}")
    s11, s12, s21, s22 = s[:, 0], s[:, 1], s[:, 4], s[:, 5]
    s31, s32, s41, s42 = s[:, 8], s[:, 9], s[:, 12], s[:, 13]

    curves = {
        "Sdd11": 0.5 * (s11 - s12 - s21 + s22),
        "Sdd21": 0.5 * (s31 - s32 - s41 + s42),
        "Scc11": 0.5 * (s11 + s12 + s21 + s22),
        "Scd21": 0.5 * (s31 - s32 + s41 - s42),
    }
    with (args.out_dir / "mixed_mode.csv").open("w", newline="", encoding="utf-8") as fp:
        wr = csv.writer(fp)
        wr.writerow(["freq_GHz"] + list(curves))
        for i, fv in enumerate(f):
            wr.writerow([f"{fv:.4f}"] + [f"{db(v[i]):.4f}" for v in curves.values()])
    summary = {}
    for name, data in curves.items():
        svg(list(f), list(db(data)), args.out_dir / f"{name.lower()}.svg",
            f"{name} — M9 6-layer 60 mm differential via channel")
        summary[name] = {
            "at_19ghz_db": round(float(np.interp(19.0, f, db(data))), 2),
            "min_db": round(float(db(data).min()), 2),
            "max_db": round(float(db(data).max()), 2),
        }
    t_ns, z = tdr(f, curves["Sdd11"])
    if len(t_ns) != len(z):
        t_ns = np.linspace(0.0, float(t_ns[-1]), len(z))
    mask = (t_ns >= 0) & (t_ns <= 0.8)
    svg(list(t_ns[mask]), list(z[mask]), args.out_dir / "tdr.svg",
        "Differential TDR @10 ps (100 ohm reference)", ylabel="Impedance (ohm)")
    band = (t_ns > 0.05) & (t_ns < 0.5)
    result = {"points": int(len(f)), "f_min_ghz": float(f.min()), "f_max_ghz": float(f.max()),
              "summary": summary,
              "tdr": {"z_min": round(float(z[band].min()), 2),
                      "z_max": round(float(z[band].max()), 2),
                      "z_mean": round(float(z[band].mean()), 2)}}
    (args.out_dir / "sparam_summary.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
