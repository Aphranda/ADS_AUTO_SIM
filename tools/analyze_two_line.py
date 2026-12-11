#!/usr/bin/env python3
"""Two-line extraction: separate line attenuation from launch loss.

The pin-port model is not energy conserving above ~10 GHz (R19), so a single
length cannot give a trustworthy loss number. With two lengths of the same
cross-section the launch contribution cancels:

    S21(L2)/S21(L1) = exp(-gamma * (L2 - L1))
    alpha [dB/mm] = -20*log10|S21(L2)/S21(L1)| / (L2 - L1)
    launch_loss(L1) = -20*log10|S21(L1)| - alpha * L1

Usage:
    python tools/analyze_two_line.py --short a.s4p --short-mm 2 --long b.s4p --long-mm 50
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))


def load_sdd21(path: Path):
    import skrf as rf

    n = rf.Network(str(path))
    S = n.s
    if n.nports == 4:
        sdd21 = 0.5 * (S[:, 2, 0] - S[:, 2, 1] - S[:, 3, 0] + S[:, 3, 1])
        sdd11 = 0.5 * (S[:, 0, 0] - S[:, 0, 1] - S[:, 1, 0] + S[:, 1, 1])
    else:
        sdd21 = S[:, 1, 0]
        sdd11 = S[:, 0, 0]
    return n.f, sdd21, sdd11


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--short", type=Path, required=True)
    ap.add_argument("--short-mm", type=float, required=True)
    ap.add_argument("--long", type=Path, required=True)
    ap.add_argument("--long-mm", type=float, required=True)
    ap.add_argument("--out", type=Path, default=REPO / "projects/dsp_cpwg_baseline/results/two_line.json")
    args = ap.parse_args(argv)

    import numpy as np

    f1, s21_1, _ = load_sdd21(args.short)
    f2, s21_2, _ = load_sdd21(args.long)
    common = sorted(set(np.round(f1, 0)) & set(np.round(f2, 0)))
    if not common:
        print("no common frequency points", file=sys.stderr)
        return 2
    idx1 = {round(v, 0): i for i, v in enumerate(f1)}
    idx2 = {round(v, 0): i for i, v in enumerate(f2)}
    rows = []
    for fq in common:
        a, b = s21_1[idx1[fq]], s21_2[idx2[fq]]
        if abs(a) < 1e-9:
            continue
        ratio = b / a
        atten_per_mm = -20 * math.log10(max(abs(ratio), 1e-12)) / (args.long_mm - args.short_mm)
        launch_db = -20 * math.log10(max(abs(a), 1e-12)) - atten_per_mm * args.short_mm
        rows.append({"freq_ghz": round(fq / 1e9, 6),
                     "s21_short_db": round(20 * math.log10(max(abs(a), 1e-12)), 3),
                     "s21_long_db": round(20 * math.log10(max(abs(b), 1e-12)), 3),
                     "atten_db_per_mm": round(atten_per_mm, 5),
                     "launch_db_per_port": round(launch_db, 3),
                     "line_50mm_db": round(atten_per_mm * args.long_mm, 3)})

    payload = {"schema_version": "0.1.0", "kind": "two_line",
               "short_mm": args.short_mm, "long_mm": args.long_mm,
               "short_s4p": str(args.short), "long_s4p": str(args.long),
               "rows": rows}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"{'f(GHz)':>8} {'S21短':>8} {'S21长':>8} {'α(dB/mm)':>10} {'每端口损耗':>10} {'50mm线损':>9}")
    for r in rows:
        print(f"{r['freq_ghz']:>8.2f} {r['s21_short_db']:>8.2f} {r['s21_long_db']:>8.2f} "
              f"{r['atten_db_per_mm']:>10.4f} {r['launch_db_per_port']:>10.2f} {r['line_50mm_db']:>9.2f}")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
