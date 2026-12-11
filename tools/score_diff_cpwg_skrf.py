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
    ap.add_argument("--length-mm", type=float, default=50.0, help="trace length; sets the TDR window")
    ap.add_argument("--w-mm", type=float, default=0.254, help="trace width for the loss budget")
    ap.add_argument("--df", type=float, default=0.003, help="dielectric loss tangent for the loss budget")
    ap.add_argument("--er", type=float, default=3.07, help="Dk for the loss budget")
    args = ap.parse_args()

    import skrf as rf

    scoring = json.loads(SCORING.read_text(encoding="utf-8"))
    lo, hi = scoring["band_ghz"]["min"], scoring["band_ghz"]["max"]
    rise = scoring["tdr"]["rise_ps"]

    se = rf.Network(args.s4p)                  # single-ended reference
    fghz = se.f / 1e9
    lo2, hi2 = max(lo, float(fghz[0])), min(hi, float(fghz[-1]))

    # Mixed mode is computed explicitly: the exported port order is
    #   ][1]=P1_1 (x=0,+y)  [2]=P1_2 (x=0,-y)  [3]=P2_1 (x=L,+y)  [4]=P2_2 (x=L,-y)
    # skrf's se2gmm orders the modes differently ([d1,d2,c1,c2] in 2.3.0), which
    # silently mixed SDD21 up with SCD11 (SDD21 read -76 dB instead of -3 dB).
    S = se.s
    sdd11 = 0.5 * (S[:, 0, 0] - S[:, 0, 1] - S[:, 1, 0] + S[:, 1, 1])
    sdd21 = 0.5 * (S[:, 2, 0] - S[:, 2, 1] - S[:, 3, 0] + S[:, 3, 1])
    scd21 = 0.5 * (S[:, 2, 0] + S[:, 2, 1] - S[:, 3, 0] - S[:, 3, 1])

    mask = (fghz >= lo2) & (fghz <= hi2)
    band_f = se.f[mask]
    band_sdd11 = sdd11[mask]
    band_sdd21 = sdd21[mask]
    band_scd21 = scd21[mask]
    se_band = se[f"{lo2:g}-{hi2:g}ghz"]
    se_s11 = np.maximum(db(se_band.s[:, 0, 0]), db(se_band.s[:, 1, 1]))

    # TDR from Sdd11 (band-limited step), one-port network built from the
    # differential reflection so skrf only handles the time-domain transform.
    # DC extrapolation is required: without it skrf warns 'Frequency does not
    # begin from 0' and the step response carries an offset (79 ohm vs 99 ohm).
    # Build the time-domain network from ALL points: truncating to the profile
    # band (0.1-40 GHz) drops 0.05-0.1 GHz and shifts the DC extrapolation by ~6%.
    s11_net = rf.Network(frequency=rf.Frequency.from_f(se.f, unit="hz"),
                         s=sdd11.reshape(-1, 1, 1), z0=args.zref)
    s11_net = s11_net.extrapolate_to_dc(kind="linear")
    t, step = s11_net.s11.step_response(n=4096)
    step = np.real(step)
    z = args.zref * (1 + step) / (1 - step)
    tn = t * 1e9
    t_line_ns = args.length_mm / 150.0          # ~6.7 ps/mm effective, TU-933+
    # Middle of the line: the first ~1/4 is launch discontinuity, the last ~1/4
    # is already the far-end open. Report the window so the number is auditable.
    win = (tn >= 0.25 * t_line_ns) & (tn <= 0.75 * t_line_ns)
    z_win = z[win] if np.any(win) else z

    power_sum = np.abs(band_sdd11) ** 2 + np.abs(band_sdd21) ** 2
    # G7: measured loss must agree with the analytical budget (0.8-1.4x).
    # Two rounds of conclusions went wrong by trusting remembered loss numbers.
    ratio = None
    ref_ghz = 10.0 if lo2 <= 10.0 <= hi2 else round((lo2 + hi2) / 2, 3)
    try:
        import importlib.util as _ilu

        _spec = _ilu.spec_from_file_location("loss_budget", ROOT / "tools/loss_budget.py")
        _mod = _ilu.module_from_spec(_spec)
        _spec.loader.exec_module(_mod)
        _budget = _mod.budget

        rows = _budget([ref_ghz], args.length_mm, args.w_mm, args.er, args.df)
        analytic = rows[0]["total_db"] if rows else 0.0
        k = int(np.argmin(abs(band_f / 1e9 - ref_ghz)))
        measured = -20 * np.log10(max(abs(band_sdd21[k]), 1e-12))
        if analytic > 0:
            ratio = round(float(measured / analytic), 3)
    except Exception as exc:  # noqa: BLE001 - surfaced for debugging
        print(f"G7 error: {type(exc).__name__}: {exc}")
        ratio = None

    metrics = {
        "power_sum_max": round(float(np.max(power_sum)), 3),
        "zdiff_mean_ohm": round(float(np.median(z_win)), 2),
        "zdiff_min_ohm": round(float(np.min(z_win)), 2),
        "sdd11_worst_db": round(float(np.max(db(band_sdd11))), 2),
        "sdd21_min_db": round(float(np.min(db(band_sdd21))), 2),
        "se_s11_worst_db": round(float(np.max(se_s11)), 2),
        "scd21_worst_db": round(float(np.max(db(band_scd21))), 2),
        "skew_ps": None,
        "loss_ratio": ratio,
        "loss_ref_ghz": ref_ghz,
        "short_line_bias": args.length_mm < 35.0,
        "tdr_window_ns": [round(0.25*t_line_ns, 3), round(0.75*t_line_ns, 3)],
    }

    limits = {m["id"]: m for m in scoring["metrics"]}
    gates = {"G3": True, "G4": True, "G5": True, "G6": True, "G7": True}
    tol = limits["zdiff_mean_ohm"]["tol_pct"] / 100.0
    gates["G3"] &= abs(metrics["zdiff_mean_ohm"] - 100.0) <= 100.0 * tol
    gates["G3"] &= metrics["zdiff_min_ohm"] >= limits["zdiff_min_ohm"]["min"]
    gates["G4"] &= metrics["sdd11_worst_db"] <= limits["sdd11_worst_db"]["max"]
    gates["G4"] &= metrics["sdd21_min_db"] >= limits["sdd21_min_db"]["min"]
    gates["G4"] &= metrics["se_s11_worst_db"] <= limits["se_s11_worst_db"]["max"]
    gates["G5"] &= metrics["scd21_worst_db"] <= limits["scd21_worst_db"]["max"]
    # G7 fails closed: no ratio means no evidence that loss is consistent
    gates["G7"] &= metrics.get("loss_ratio") is not None and 0.8 <= float(metrics["loss_ratio"]) <= 1.4

    out = {
        "schema_version": "0.1.0",
        "score_profile_id": scoring["score_profile_id"],
        "candidate_id": args.candidate,
        "s4p": str(args.s4p),
        "engine": "scikit-rf " + rf.__version__,
        "band_ghz": [round(lo2, 3), round(hi2, 3)],
        "metrics": metrics,
        "gates": {k: ("pass" if v else "fail") for k, v in gates.items()},
        "verdict": "PASS" if all(gates.values()) else "FAIL",
        "notes": (["length < 35 mm: pin-port launch biases Zdiff low by ~4%; de-embed before quoting"]
                  if args.length_mm < 35.0 else []),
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
