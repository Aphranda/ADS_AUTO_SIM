#!/usr/bin/env python3
"""Score a diff-CPWG candidate from its Touchstone file.

Turns the 4-port single-ended result into mixed-mode S-parameters, extracts the
gate metrics defined by config/scoring/diff_cpwg/diff_cpwg_launch_v1.json and
writes score.json (worst-case aggregation, TDR from Sdd11).

Port order is fixed: (1,2) = differential input pair at P1, (3,4) = the two
launch ports J1/J2.

Usage:
    python tools/score_diff_cpwg.py --s4p results/base/design.s4p \
        --candidate v0_base --out results/base/score.json
"""
from __future__ import annotations

import argparse
import cmath
import json
import math
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCORING = ROOT / "config/scoring/diff_cpwg/diff_cpwg_launch_v1.json"


# --------------------------------------------------------------------------- #
# Touchstone
# --------------------------------------------------------------------------- #
def read_touchstone(path: Path):
    freqs, mats, fmt, unit = [], [], "MA", "GHz"
    n = 4
    buf = []
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.strip()
        if not line or line.startswith("!"):
            continue
        if line.startswith("#"):
            parts = line[1:].upper().split()
            for p in parts:
                if p in ("HZ", "KHZ", "MHZ", "GHZ"):
                    unit = p
                if p in ("RI", "MA", "DB"):
                    fmt = p
            continue
        if line.startswith(("[", "(")):
            continue
        buf.extend(float(v) for v in line.replace(",", " ").split())
        while len(buf) >= 1 + 2 * n * n:
            f = buf[0]
            vals = buf[1:1 + 2 * n * n]
            buf = buf[1 + 2 * n * n:]
            M = [[0j] * n for _ in range(n)]
            k = 0
            for i in range(n):
                for j in range(n):
                    a, b = vals[k], vals[k + 1]
                    k += 2
                    if fmt == "RI":
                        M[i][j] = complex(a, b)
                    elif fmt == "MA":
                        M[i][j] = cmath.rect(a, math.radians(b))
                    else:
                        M[i][j] = cmath.rect(10 ** (a / 20), math.radians(b))
            scale = {"HZ": 1e-9, "KHZ": 1e-6, "MHZ": 1e-3, "GHZ": 1.0}[unit]
            freqs.append(f * scale)
            mats.append(M)
    return freqs, mats


def mixed_mode(S):
    """4-port -> [d1,d2,c1,c2] mixed mode, pair1=(1,2), pair2=(3,4)."""
    r = 1 / math.sqrt(2)
    M = [[r, -r, 0, 0], [0, 0, r, -r], [r, r, 0, 0], [0, 0, r, r]]
    out = [[0j] * 4 for _ in range(4)]
    for i in range(4):
        for j in range(4):
            out[i][j] = sum(M[i][a] * S[a][b] * M[j][b] for a in range(4) for b in range(4))
    return out


# --------------------------------------------------------------------------- #
# metrics
# --------------------------------------------------------------------------- #
def db(x):
    return 20 * math.log10(abs(x)) if abs(x) > 1e-15 else -300.0


def tdr_zdiff(freqs, sdd11, zref=100.0, rise_ps=8.0, nfft=8192):
    import numpy as np

    f = np.asarray(freqs, float)
    df = float(f[1] - f[0])
    n = nfft
    dt = 1.0 / (n * df * 1e9)
    H = np.zeros(n // 2 + 1, complex)
    k = np.rint(f / df).astype(int)
    ok = (k >= 0) & (k < H.size)
    S = np.asarray(sdd11, complex)
    H[k[ok]] = S[ok]
    H[0] = H[1]                      # hold DC at the first measured point
    impulse = np.fft.irfft(H, n=n)
    step = 2.0 * np.cumsum(impulse)      # the other half of the edge sits at t < 0
    t = np.arange(n) * dt
    half = n // 4
    step, t = step[:half], t[:half]
    sigma = (rise_ps * 1e-12) / 2.2
    half_win = max(3, int(4 * sigma / dt))
    xs = np.arange(-half_win, half_win + 1) * dt
    g = np.exp(-0.5 * (xs / max(sigma, 1e-15)) ** 2)
    g /= g.sum()
    smooth = np.convolve(step, g, mode="same")
    z = np.where(np.abs(1 - smooth) > 1e-6, zref * (1 + smooth) / (1 - smooth), 1e6)
    return t, z

def group_delay_ps(freqs, s, f_lo=1.0):
    pts = [(f, cmath.phase(s[i])) for i, f in enumerate(freqs) if f >= f_lo]
    if len(pts) < 3:
        return 0.0
    (f0, p0), (f1, p1) = pts[0], pts[-1]
    dphi = p1 - p0
    while dphi > math.pi:
        dphi -= 2 * math.pi
    while dphi < -math.pi:
        dphi += 2 * math.pi
    return -dphi / (2 * math.pi * (f1 - f0) * 1e9) * 1e12


def evaluate(s4p: Path, scoring: dict, candidate: str):
    freqs, mats = read_touchstone(s4p)
    lo, hi = scoring["band_ghz"]["min"], scoring["band_ghz"]["max"]
    band = [i for i, f in enumerate(freqs) if lo <= f <= hi]
    sdd11 = [mixed_mode(mats[i])[0][0] for i in band]
    sdd21 = [mixed_mode(mats[i])[1][0] for i in band]
    scd21 = [mixed_mode(mats[i])[3][0] for i in band]
    fb = [freqs[i] for i in band]
    se_s11 = [db(mats[i][2][2]) for i in band]
    se_s33 = [db(mats[i][3][3]) for i in band]

    rise = scoring["tdr"]["rise_ps"]
    t, z = tdr_zdiff(fb, sdd11, rise_ps=rise)
    t_ns = [x * 1e9 for x in t]
    # differential section window: between 2 ns and the pad (board length / v)
    z_win = [zz for tt, zz in zip(t_ns, z) if 0.2 < tt < 3.0]
    zdiff_ser = sorted(z_win)[int(0.5 * len(z_win))] if z_win else 0.0
    zdiff_min = min(z_win) if z_win else 0.0

    skew_ps = abs(group_delay_ps(fb, [mats[i][2][0] for i in band])
                  - group_delay_ps(fb, [mats[i][3][1] for i in band]))

    metrics = {
        "zdiff_mean_ohm": round(zdiff_ser, 2),
        "zdiff_min_ohm": round(zdiff_min, 2),
        "se_z0_mean_ohm": None,
        "sdd11_worst_db": round(max(db(x) for x in sdd11), 2),
        "sdd21_min_db": round(min(db(x) for x in sdd21), 2),
        "se_s11_worst_db": round(max(max(se_s11), max(se_s33)), 2),
        "scd21_worst_db": round(max(db(x) for x in scd21), 2),
        "skew_ps": round(skew_ps, 3),
    }

    gates = {}
    limits = {m["id"]: m for m in scoring["metrics"]}
    def chk(gate, ok):
        gates[gate] = gates.get(gate, True) and ok
    tol = limits["zdiff_mean_ohm"]["tol_pct"] / 100.0
    chk("G3", abs(metrics["zdiff_mean_ohm"] - 100.0) <= 100.0 * tol)
    chk("G3", metrics["zdiff_min_ohm"] >= limits["zdiff_min_ohm"]["min"])
    chk("G4", metrics["sdd11_worst_db"] <= limits["sdd11_worst_db"]["max"])
    chk("G4", metrics["sdd21_min_db"] >= limits["sdd21_min_db"]["min"])
    chk("G4", metrics["se_s11_worst_db"] <= limits["se_s11_worst_db"]["max"])
    chk("G5", metrics["scd21_worst_db"] <= limits["scd21_worst_db"]["max"])
    chk("G5", metrics["skew_ps"] <= limits["skew_ps"]["max"])

    verdict = "PASS" if all(gates.values()) else "FAIL"
    return {
        "schema_version": "0.1.0",
        "score_profile_id": scoring["score_profile_id"],
        "candidate_id": candidate,
        "s4p": str(s4p),
        "band_ghz": [lo, hi],
        "metrics": metrics,
        "gates": {k: ("pass" if v else "fail") for k, v in sorted(gates.items())},
        "verdict": verdict,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--s4p", required=True)
    ap.add_argument("--candidate", default="unknown")
    ap.add_argument("--out", default=None)
    ap.add_argument("--scoring", default=str(SCORING))
    args = ap.parse_args()
    scoring = json.loads(Path(args.scoring).read_text(encoding="utf-8"))
    score = evaluate(Path(args.s4p), scoring, args.candidate)
    out = Path(args.out) if args.out else Path(args.s4p).with_name("score.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(score, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(score["metrics"], indent=2))
    print("gates:", score["gates"], "->", score["verdict"])
    print("wrote", out)
    return 0 if score["verdict"] == "PASS" else 4


if __name__ == "__main__":
    raise SystemExit(main())
