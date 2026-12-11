#!/usr/bin/env python3
"""Analytical loss budget for the CPWG baseline (+ optional comparison to an s4p).

Why this exists: two rounds of conclusions went wrong because loss numbers were
estimated from memory. This tool always prints the analytical breakdown next to
the measured value, so a mismatch is visible immediately.

Conductor attenuation uses the microstrip/CPWG approximation
    alpha_c [Np/m] = Rs / (w * Z0)
with a ground-return correction factor (default 1.2, CPWG typically 1.2-1.5).
Dielectric attenuation:
    alpha_d [Np/m] = (pi*f/c) * sqrt(eps_eff) * tan(delta)
Roughness multiplier (Hammerstad):
    K = 1 + (2/pi) * atan(1.4 * (rms/delta_skin)^2)

Usage:
    python tools/loss_budget.py --length-mm 50 --w-mm 0.254 --h-mm 0.127 \
        --df 0.003 --roughness-um 0.8 --s4p projects/dsp_cpwg_baseline/results/d50iso_015559.s4p
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
C0 = 299_792_458.0
MU0 = 4e-7 * math.pi


def skin_depth(f: float, sigma: float) -> float:
    return math.sqrt(2.0 / (2 * math.pi * f * MU0 * sigma))


def hammerstad_k(f: float, sigma: float, rms_m: float) -> float:
    delta = skin_depth(f, sigma)
    return 1.0 + (2.0 / math.pi) * math.atan(1.4 * (rms_m / delta) ** 2)


def budget(freqs_ghz, length_mm, w_mm, er, df, sigma=5.8e7, roughness_um=0.0,
           ground_factor=1.2) -> list[dict]:
    rows = []
    w = w_mm * 1e-3
    length_m = length_mm * 1e-3
    eeff = (er + 1) / 2
    rms = roughness_um * 1e-6
    for fg in freqs_ghz:
        f = fg * 1e9
        rs = math.sqrt(math.pi * f * MU0 / sigma)
        ac_np_m = ground_factor * rs / (w * 50.0)
        ad_np_m = (math.pi * f / C0) * math.sqrt(eeff) * df
        k = hammerstad_k(f, sigma, rms) if rms else 1.0
        ac_db = ac_np_m * 8.686 * length_m
        ad_db = ad_np_m * 8.686 * length_m
        rows.append({
            "freq_ghz": fg,
            "conductor_db": round(ac_db, 3),
            "dielectric_db": round(ad_db, 3),
            "total_db": round(ac_db + ad_db, 3),
            "roughness_k": round(k, 3),
            "rough_total_db": round(ac_db * k + ad_db, 3),
        })
    return rows


def measured_loss(s4p: Path, freqs_ghz) -> dict:
    import numpy as np
    import skrf as rf

    n = rf.Network(str(s4p))
    S = n.s
    f = n.f / 1e9
    if n.nports == 4:
        sd21 = 0.5 * (S[:, 2, 0] - S[:, 2, 1] - S[:, 3, 0] + S[:, 3, 1])
    else:
        sd21 = S[:, 1, 0]
    out = {}
    fmax = float(f.max())
    for fg in freqs_ghz:
        if fg > fmax + 1e-6:
            out[fg] = None      # outside the s4p band: no comparison
            continue
        k = int(np.argmin(abs(f - fg)))
        out[fg] = round(-20 * math.log10(max(abs(sd21[k]), 1e-12)), 3)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--length-mm", type=float, default=50.0)
    ap.add_argument("--w-mm", type=float, default=0.254)
    ap.add_argument("--er", type=float, default=3.07)
    ap.add_argument("--df", type=float, default=0.003)
    ap.add_argument("--sigma", type=float, default=5.8e7)
    ap.add_argument("--roughness-um", type=float, default=0.8)
    ap.add_argument("--ground-factor", type=float, default=1.2)
    ap.add_argument("--freqs", default="5,10,28,42,56")
    ap.add_argument("--s4p", type=Path, default=None)
    ap.add_argument("--out", type=Path,
                    default=REPO / "projects/dsp_cpwg_baseline/runs/loss_budget.json")
    args = ap.parse_args(argv)

    freqs = [float(x) for x in args.freqs.split(",") if x.strip()]
    rows = budget(freqs, args.length_mm, args.w_mm, args.er, args.df, args.sigma,
                  args.roughness_um, args.ground_factor)
    measured = measured_loss(args.s4p, freqs) if args.s4p and args.s4p.exists() else {}

    print(f"{'f(GHz)':>7} {'导体':>7} {'介质':>7} {'合计':>7} {'K':>6} {'含粗糙度':>9} {'实测':>7} {'实测/解析':>9}")
    for r in rows:
        m = measured.get(r["freq_ghz"])
        ratio = f"{m / r['total_db']:.2f}" if (m and r["total_db"]) else "-"
        print(f"{r['freq_ghz']:>7.1f} {r['conductor_db']:>7.3f} {r['dielectric_db']:>7.3f} "
              f"{r['total_db']:>7.3f} {r['roughness_k']:>6.3f} {r['rough_total_db']:>9.3f} "
              f"{(m if m is not None else '-'):>7} {ratio:>9}")

    payload = {"schema_version": "0.1.0", "kind": "loss_budget",
               "inputs": {"length_mm": args.length_mm, "w_mm": args.w_mm, "er": args.er,
                          "df": args.df, "sigma": args.sigma,
                          "roughness_um": args.roughness_um,
                          "ground_factor": args.ground_factor},
               "rows": rows, "measured_db": measured,
               "s4p": str(args.s4p) if args.s4p else None}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
