#!/usr/bin/env python3
"""Mixed-mode scoring for the parametric via channel (terminal S-parameter data).

HFSS exports a *terminal* Touchstone: one port per terminal, not a differential
port. The differential result is formed with the standard mixed-mode transform
(Pozar / ANSYS "Differential Pairs" definition):

    SDD11 = 0.5*(S11 - S12 - S21 + S22)
    SDD21 = 0.5*(S31 - S32 - S41 + S42)
    SCD21 = 0.5*(S31 + S32 - S41 - S42)      (mode conversion)
    Zdiff,in = 100*(1+SDD11)/(1-SDD11)

`--pairs` names the port grouping explicitly, because the Touchstone header does
not: "1,2;3,4" = differential pair (1,2) at one end and (3,4) at the other;
"1,2;3;4" = differential pair (1,2) and two single-ended ports 3, 4 (the DSP
"diff -> 2x50 ohm" fan-out). Reading the header first is mandatory - ROUND_25
mis-scored a file because S31 was the insertion loss, not crosstalk.

Gates (docs/diff_cpwg/00_DESIGN_PROPOSAL.md §4 / DSP-T0x):
    G3 diff Z0 100 +/- 10 ohm; single-ended 50 +/- 5 ohm
    G4 SDD11 <= -15 dB, SDD21 >= -1.5 dB @20 GHz, SE S11 <= -15 dB
    G5 SCD21 <= -22 dB

Usage:
    python tools/score_channel_mixed_mode.py --s4p x.s4p --pairs "1,2;3,4" \
        --out x_score.json --length-mm 60
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import skrf as rf

REF_DIFF = 100.0
REF_SE = 50.0


def db(x):
    return 20 * np.log10(np.maximum(np.abs(x), 1e-12))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--s4p", type=Path, required=True)
    ap.add_argument("--pairs", default="1,2;3,4",
                    help="'<a>,<b>;<c>,<d>' differential pairs, or '<a>,<b>;<c>;<d>' diff + 2 SE")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--fcheck", type=float, default=20.0, help="frequency for the SDD21 gate")
    ap.add_argument("--length-mm", type=float, default=60.0)
    args = ap.parse_args(argv)

    net = rf.Network(str(args.s4p))
    f = net.f
    s = net.s
    groups = []
    for chunk in args.pairs.split(";"):
        ids = [int(v) - 1 for v in chunk.split(",") if v.strip()]
        groups.append(ids)
    header = [ln.strip() for ln in args.s4p.read_text(encoding="utf-8", errors="replace").splitlines()
              if ln.startswith("! Port[")]

    metrics, gates = {}, {}
    # The channel builder declares the differential pairs in the setup, so AEDT
    # exports a MIXED-MODE Touchstone: ports are Diff_port1/Comm_port1/... Applying
    # the terminal->mixed-mode formula to such a file is wrong (that mistake gave
    # -13 dB SDD11 for a run whose real SDD11 is -49 dB, R92). Detect and use the
    # exported modes directly.
    names = {int(ln.split("Port[")[1].split("]")[0]): ln.split("=")[-1].strip() for ln in header}
    mixed = any("diff" in v.lower() for v in names.values()) and \
        any("comm" in v.lower() for v in names.values())
    if mixed:
        diffs = [k - 1 for k, v in sorted(names.items()) if "diff" in v.lower()]
        comms = [k - 1 for k, v in sorted(names.items()) if "comm" in v.lower()]
        metrics["scheme"] = "mixed-mode-export"
        if len(diffs) >= 2 and len(comms) >= 2:
            d1, d2 = diffs[0], diffs[1]
            c1, c2 = comms[0], comms[1]
            sdd11, sdd21 = s[:, d1, d1], s[:, d2, d1]
            scd21 = s[:, c2, d1]
            sdd22 = s[:, d2, d2]
            zin = REF_DIFF * (1 + sdd11) / (1 - sdd11)
            metrics.update({
                "sdd11_worst_db": round(float(np.max(db(sdd11))), 2),
                "sdd21_min_db": round(float(np.min(db(sdd21))), 2),
                "sdd22_worst_db": round(float(np.max(db(sdd22))), 2),
                "scd21_worst_db": round(float(np.max(db(scd21))), 2),
                "zdiff_mean_ohm": round(float(np.median(np.real(zin))), 2),
                "zdiff_min_ohm": round(float(np.min(np.real(zin))), 2),
            })
            k = int(np.argmin(abs(f - args.fcheck * 1e9)))
            metrics["sdd21_db_at_fcheck"] = round(float(db(sdd21)[k]), 2)
            gates = {
                "G3": abs(metrics["zdiff_mean_ohm"] - REF_DIFF) <= 10.0,
                "G4": metrics["sdd11_worst_db"] <= -15.0 and metrics["sdd21_db_at_fcheck"] >= -1.5,
                "G5": metrics["scd21_worst_db"] <= -22.0,
            }
            verdict = "PASS" if all(gates.values()) else "FAIL"
            payload = {"schema_version": "0.1.0", "kind": "channel_mixed_mode_score",
                       "s4p": str(args.s4p), "pairs": "mixed-mode-export", "port_header": header,
                       "points": int(len(f)),
                       "f_ghz": [round(float(f[0] / 1e9), 4), round(float(f[-1] / 1e9), 4)],
                       "length_mm": args.length_mm, "metrics": metrics, "gates": gates,
                       "verdict": verdict}
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
            print(json.dumps({"pairs": "mixed-mode-export", "metrics": metrics,
                              "gates": gates, "verdict": verdict}, ensure_ascii=False, indent=2))
            return 0 if verdict == "PASS" else 4
    if len(groups) == 2 and len(groups[0]) == 2 and len(groups[1]) == 2:
        a, b = groups[0]
        c, d = groups[1]
        sdd11 = 0.5 * (s[:, a, a] - s[:, a, b] - s[:, b, a] + s[:, b, b])
        sdd21 = 0.5 * (s[:, c, a] - s[:, c, b] - s[:, d, a] + s[:, d, b])
        sdd22 = 0.5 * (s[:, c, c] - s[:, c, d] - s[:, d, c] + s[:, d, d])
        scd21 = 0.5 * (s[:, c, a] + s[:, c, b] - s[:, d, a] - s[:, d, b])
        zin = REF_DIFF * (1 + sdd11) / (1 - sdd11)
        metrics.update({
            "scheme": "diff-diff",
            "sdd11_worst_db": round(float(np.max(db(sdd11))), 2),
            "sdd21_min_db": round(float(np.min(db(sdd21))), 2),
            "sdd22_worst_db": round(float(np.max(db(sdd22))), 2),
            "scd21_worst_db": round(float(np.max(db(scd21))), 2),
            "zdiff_mean_ohm": round(float(np.median(np.real(zin))), 2),
            "zdiff_min_ohm": round(float(np.min(np.real(zin))), 2),
        })
        k = int(np.argmin(abs(f - args.fcheck * 1e9)))
        metrics["sdd21_db_at_fcheck"] = round(float(db(sdd21)[k]), 2)
        gates = {
            "G3": abs(metrics["zdiff_mean_ohm"] - REF_DIFF) <= 10.0,
            "G4": metrics["sdd11_worst_db"] <= -15.0 and metrics["sdd21_db_at_fcheck"] >= -1.5,
            "G5": metrics["scd21_worst_db"] <= -22.0,
        }
    elif len(groups) == 3 and len(groups[0]) == 2:
        a, b = groups[0]
        p, n = groups[1][0], groups[2][0]
        sdd11 = 0.5 * (s[:, a, a] - s[:, a, b] - s[:, b, a] + s[:, b, b])
        sdd21 = 0.5 * (s[:, p, a] - s[:, p, b] - s[:, n, a] + s[:, n, b])
        scd21 = 0.5 * (s[:, p, a] + s[:, p, b] - s[:, n, a] - s[:, n, b])
        zin = REF_DIFF * (1 + sdd11) / (1 - sdd11)
        se_s11_p = db(s[:, p, p])
        se_s11_n = db(s[:, n, n])
        se_z_p = REF_SE * (1 + s[:, p, p]) / (1 - s[:, p, p])
        metrics.update({
            "scheme": "diff-se",
            "sdd11_worst_db": round(float(np.max(db(sdd11))), 2),
            "sdd21_min_db": round(float(np.min(db(sdd21))), 2),
            "scd21_worst_db": round(float(np.max(db(scd21))), 2),
            "zdiff_mean_ohm": round(float(np.median(np.real(zin))), 2),
            "se_s11_worst_db": round(float(max(se_s11_p.max(), se_s11_n.max())), 2),
            "se_z0_mean_ohm": round(float(np.median(np.real(se_z_p))), 2),
        })
        k = int(np.argmin(abs(f - args.fcheck * 1e9)))
        metrics["sdd21_db_at_fcheck"] = round(float(db(sdd21)[k]), 2)
        gates = {
            "G3": abs(metrics["zdiff_mean_ohm"] - REF_DIFF) <= 10.0
                  and abs(metrics["se_z0_mean_ohm"] - REF_SE) <= 5.0,
            "G4": metrics["sdd11_worst_db"] <= -15.0 and metrics["se_s11_worst_db"] <= -15.0
                  and metrics["sdd21_db_at_fcheck"] >= -1.5,
            "G5": metrics["scd21_worst_db"] <= -22.0,
        }
    else:
        raise SystemExit(f"unsupported --pairs grouping: {args.pairs}")

    verdict = "PASS" if all(gates.values()) else "FAIL"
    payload = {"schema_version": "0.1.0", "kind": "channel_mixed_mode_score",
               "s4p": str(args.s4p), "pairs": args.pairs, "port_header": header,
               "points": int(len(f)), "f_ghz": [round(float(f[0] / 1e9), 4), round(float(f[-1] / 1e9), 4)],
               "length_mm": args.length_mm, "metrics": metrics, "gates": gates,
               "verdict": verdict,
               "notes": "terminal->mixed-mode transform; header lines recorded so the pairing is auditable"}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"pairs": args.pairs, "metrics": metrics, "gates": gates,
                      "verdict": verdict}, ensure_ascii=False, indent=2))
    return 0 if verdict == "PASS" else 4


if __name__ == "__main__":
    raise SystemExit(main())
