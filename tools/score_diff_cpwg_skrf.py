#!/usr/bin/env python3
"""Score a differential CPWG result with scikit-rf (mixed mode + TDR + gates).

Replaces the hand-rolled mixed-mode/TDR code with scikit-rf (open source,
battle-tested): ``Network.se2gmm`` for the mixed-mode transform and
``step_response`` for the TDR.

Port order: (1,2) = differential input at P1, (3,4) = the two launch ports.

Usage:
    python tools/score_diff_cpwg_skrf.py --s4p results/base_10mil.s4p --candidate base_10mil \
        --out results/base_10mil_score.json
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SCORING = ROOT / "config/scoring/diff_cpwg/diff_cpwg_launch_v1.json"


def db(x):
    x = np.asarray(x)
    with np.errstate(divide="ignore"):
        return 20 * np.log10(np.abs(x))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--s4p", required=True)
    ap.add_argument("--candidate", default="unknown")
    ap.add_argument("--out", default=None)
    ap.add_argument("--zref", type=float, default=100.0)
    args = ap.parse_args()

    import skrf as rf

    scoring = json.loads(SCORING.read_text(encoding="utf-8"))
    lo, hi = scoring["band_ghz"]["min"], scoring["band_ghz"]["max"]
    rise = scoring["tdr"]["rise_ps"]

    se = rf.Network(args.s4p)                  # single-ended reference
    fghz = se.f / 1e9
    lo2, hi2 = max(lo, float(fghz[0])), min(hi, float(fghz[-1]))

    mm = rf.Network(args.s4p)
    mm.frequency.unit = "ghz"
    mm.se2gmm(p=2)                            # in-place -> [d1, c1, d2, c2]
    band = mm[f"{lo2:g}-{hi2:g}ghz"]

    sdd11 = band.s[:, 0, 0]
    sdd21 = band.s[:, 2, 0]
    scd21 = band.s[:, 3, 0]
    se_band = se[f"{lo2:g}-{hi2:g}ghz"]
    se_s11 = np.maximum(db(se_band.s[:, 0, 0]), db(se_band.s[:, 1, 1]))

    # TDR from Sdd11 (band-limited step)
    t, step = band.s11.step_response(n=2048)
    step = np.real(step)
    z = args.zref * (1 + step) / (1 - step)
    tn = t * 1e9
    win = (tn > 0.2) & (tn < 3.0)
    z_win = z[win] if np.any(win) else z

    metrics = {
        "zdiff_mean_ohm": round(float(np.median(z_win)), 2),
        "zdiff_min_ohm": round(float(np.min(z_win)), 2),
        "sdd11_worst_db": round(float(np.max(db(sdd11))), 2),
        "sdd21_min_db": round(float(np.min(db(sdd21))), 2),
        "se_s11_worst_db": round(float(np.max(se_s11)), 2),
        "scd21_worst_db": round(float(np.max(db(scd21))), 2),
        "skew_ps": None,
    }

    limits = {m["id"]: m for m in scoring["metrics"]}
    gates = {"G3": True, "G4": True, "G5": True}
    tol = limits["zdiff_mean_ohm"]["tol_pct"] / 100.0
    gates["G3"] &= abs(metrics["zdiff_mean_ohm"] - 100.0) <= 100.0 * tol
    gates["G3"] &= metrics["zdiff_min_ohm"] >= limits["zdiff_min_ohm"]["min"]
    gates["G4"] &= metrics["sdd11_worst_db"] <= limits["sdd11_worst_db"]["max"]
    gates["G4"] &= metrics["sdd21_min_db"] >= limits["sdd21_min_db"]["min"]
    gates["G4"] &= metrics["se_s11_worst_db"] <= limits["se_s11_worst_db"]["max"]
    gates["G5"] &= metrics["scd21_worst_db"] <= limits["scd21_worst_db"]["max"]

    out = {
        "schema_version": "0.1.0",
        "score_profile_id": scoring["score_profile_id"],
        "candidate_id": args.candidate,
        "s4p": str(args.s4p),
        "engine": "scikit-rf " + rf.__version__,
        "band_ghz": [float(band.f[0]), float(band.f[-1])],
        "metrics": metrics,
        "gates": {k: ("pass" if v else "fail") for k, v in gates.items()},
        "verdict": "PASS" if all(gates.values()) else "FAIL",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    dest = Path(args.out) if args.out else Path(args.s4p).with_name("score.json")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(metrics, indent=2))
    print("gates:", out["gates"], "->", out["verdict"])
    print("wrote", dest)
    return 0 if out["verdict"] == "PASS" else 4


if __name__ == "__main__":
    raise SystemExit(main())
