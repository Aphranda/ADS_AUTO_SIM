#!/usr/bin/env python3
"""Extract the pin-port launch reactance and de-embed it from short lines.

The TDR of a short line is dominated by the pin-port series reactance (R31), so
20 mm reads ~4% low. Here the launch is modelled as a series impedance
Z_p = j*w*L at each port, and L is fitted so that the de-embedded 20 mm line
matches the launch-insensitive 50 mm reference.

Method (per frequency):
    mixed-mode 2-port -> ABCD (M)
    de-embed:            M' = P^-1 * M * P^-1,  P = [[1, jwL], [0, 1]]
    Z0                    = sqrt(B'/C')

Usage:
    python tools/deembed_launch.py --short results/d20_*.s4p --ref results/d50iso_*.s4p
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import sys
from pathlib import Path

import numpy as np
import skrf as rf

ROOT = Path(__file__).resolve().parents[1]


def mixed_mode_s2p(path: Path):
    n = rf.Network(str(path))
    S = n.s
    sdd = np.array([[0.5 * (S[:, 0, 0] - S[:, 0, 1] - S[:, 1, 0] + S[:, 1, 1]),
                     0.5 * (S[:, 0, 2] - S[:, 0, 3] - S[:, 1, 2] + S[:, 1, 3])],
                    [0.5 * (S[:, 2, 0] - S[:, 2, 1] - S[:, 3, 0] + S[:, 3, 1]),
                     0.5 * (S[:, 2, 2] - S[:, 2, 3] - S[:, 3, 2] + S[:, 3, 3])]])
    # sdd[i, j] is already (freq, ) per element
    return n.f, sdd


def abcd_from_s(s11, s12, s21, s22, z0=100.0):
    den = 2 * s21
    a = ((1 + s11) * (1 - s22) + s12 * s21) / den
    b = z0 * ((1 + s11) * (1 + s22) - s12 * s21) / den
    c = ((1 - s11) * (1 - s22) - s12 * s21) / (z0 * den)
    d = ((1 - s11) * (1 + s22) + s12 * s21) / den
    return a, b, c, d


def deembed(a, b, c, d, zp):
    """Remove a series impedance zp at both ports: M' = P^-1 M P^-1."""
    # P^-1 = [[1, -zp], [0, 1]]
    a1 = a - c * zp
    b1 = b - (a + d) * zp + c * zp * zp
    c1 = c
    d1 = d - c * zp
    # right multiply by P^-1
    a2 = a1
    b2 = b1 - a1 * zp
    c2 = c1
    d2 = d1 - c1 * zp
    return a2, b2, c2, d2


def z0_from_abcd(a, b, c, d, freqs, pick_ghz=1.0):
    k = int(np.argmin(abs(freqs / 1e9 - pick_ghz)))
    val = b[k] / c[k] if abs(c[k]) > 0 else np.nan
    return float(np.real(np.sqrt(val)))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--short", type=Path, required=True)
    ap.add_argument("--ref", type=Path, required=True)
    ap.add_argument("--ref-z0", type=float, default=None,
                    help="reference Zdiff (default: read from the ref score or 99.1)")
    ap.add_argument("--out", type=Path, default=ROOT / "projects/dsp_cpwg_baseline/results/deembed.json")
    args = ap.parse_args(argv)

    f_s, s_s = mixed_mode_s2p(args.short)
    f_r, s_r = mixed_mode_s2p(args.ref)
    ref_z0 = args.ref_z0
    if ref_z0 is None:
        score = sorted(glob.glob(str(ROOT / "projects/dsp_cpwg_baseline/results/*score.json")))
        ref_z0 = 99.11
        for p in score:
            data = json.loads(Path(p).read_text(encoding="utf-8"))
            if "d50iso" in p:
                ref_z0 = (data.get("metrics") or {}).get("zdiff_mean_ohm", ref_z0)
                break

    # fit L on the short line: find L so that de-embedded Z0 == ref_z0
    best = None
    for l_nh in np.arange(0.0, 3.01, 0.05):
        zp = 1j * 2 * np.pi * f_s * l_nh * 1e-9
        a, b, c, d = abcd_from_s(s_s[0, 0], s_s[0, 1], s_s[1, 0], s_s[1, 1])
        a2, b2, c2, d2 = deembed(a, b, c, d, zp)
        z0 = z0_from_abcd(a2, b2, c2, d2, f_s)
        err = abs(z0 - ref_z0)
        if best is None or err < best[0]:
            best = (err, l_nh, z0)

    err, l_nh, z0_fit = best
    # apply the fitted L to the short line
    zp = 1j * 2 * np.pi * f_s * l_nh * 1e-9
    a, b, c, d = abcd_from_s(s_s[0, 0], s_s[0, 1], s_s[1, 0], s_s[1, 1])
    a2, b2, c2, d2 = deembed(a, b, c, d, zp)
    z0_corr = z0_from_abcd(a2, b2, c2, d2, f_s)
    # and on the reference for sanity (should barely move)
    zp_r = 1j * 2 * np.pi * f_r * l_nh * 1e-9
    ar, br, cr, dr = abcd_from_s(s_r[0, 0], s_r[0, 1], s_r[1, 0], s_r[1, 1])
    ar2, br2, cr2, dr2 = deembed(ar, br, cr, dr, zp_r)
    z0_ref_after = z0_from_abcd(ar2, br2, cr2, dr2, f_r)

    payload = {"schema_version": "0.1.0", "kind": "deembed_launch",
               "short": str(args.short), "ref": str(args.ref),
               "ref_z0_ohm": ref_z0, "fitted_L_nh": round(float(l_nh), 3),
               "z0_fit_error_ohm": round(float(err), 3),
               "short_z0_deembedded_ohm": round(float(z0_corr), 3),
               "ref_z0_after_deembed_ohm": round(float(z0_ref_after), 3)}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
