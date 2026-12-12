#!/usr/bin/env python3
"""Classify the core differential pairs built by run_core_pair_models.py.

Classes (all rule-based, so they can be re-derived):
  * layer        : TOP / L4_ART
  * family       : D1_TX / D1_RX / CL / DIFFPAIR / other (from pair id prefix)
  * length band  : short <20 mm, mid 20-30 mm, long >=30 mm
  * gap band     : tight <=10 mil, wide >10 mil
  * target Z     : 93 / 95 / 100 ohm from the board's net table (or unknown)

Usage:
    python tools/extract/classify_core_pairs.py
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
EV = REPO / "projects/dsp_cpwg_baseline/evidence"
RUN = REPO / "projects/dsp_cpwg_baseline/runs/core_pair_models.json"
TABLE = Path(r"D:\Work\DSP\Data\800G_V21_差分阻抗匹配表.xlsx")
OUT = EV / "core_pairs_classified.json"


def load_targets() -> dict[str, int]:
    try:
        import pandas as pd

        df = pd.read_excel(TABLE, header=None)
        targets = {}
        for i in range(1, len(df)):
            net, z = str(df.iloc[i, 0]), str(df.iloc[i, 1])
            digits = "".join(ch for ch in z if ch.isdigit())
            if net == "nan" or not digits:
                continue
            targets[net] = int(digits)
        return targets
    except Exception:
        return {}


def family_of(pair_id: str) -> str:
    for prefix in ("D1_TX", "D1_RX", "CL", "DIFFPAIR"):
        if pair_id.startswith(prefix):
            return prefix.rstrip("_")
    return "other"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run", type=Path, default=RUN)
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args(argv)

    run = json.loads(args.run.read_text(encoding="utf-8"))
    params = json.loads((EV / "diff_pairs_params.json").read_text(encoding="utf-8"))
    nets = {p["pair_id"]: (p.get("p_net"), p.get("n_net")) for p in params.get("pairs") or []}
    targets = load_targets()

    import re
    lane_rx = re.compile(r"D1_TX(\d+)_IN")
    rows = []
    for b in run.get("built") or []:
        pid = b["pair_id"]
        p_net, n_net = nets.get(pid, (None, None))
        tgt = None
        for net in (p_net, n_net):
            if net and net in targets:
                tgt = targets[net]
                break
        length = float(b["length_mm"])
        gap = float(b["gap_mil"])
        nets_str = f"{p_net} {n_net}"
        m = lane_rx.search(nets_str)
        lane = int(m.group(1)) if m else None
        rows.append({
            "pair_id": pid,
            "lane": lane,
            "direction": "chip_tx" if lane is not None else "other",
            "layer": b["layer"],
            "family": family_of(pid),
            "length_mm": round(length, 2),
            "length_band": "short" if length < 20 else ("mid" if length < 30 else "long"),
            "width_mil": b["width_mil"],
            "gap_mil": b["gap_mil"],
            "gap_band": "tight" if gap <= 10.0 else "wide",
            "mismatch_mm": b.get("mismatch_mm"),
            "target_ohm": tgt,
            "model": b["layout"],
            "svg": b["svg"],
        })

    summary = {
        "count": len(rows),
        "by_layer": dict(Counter(r["layer"] for r in rows)),
        "by_family": dict(Counter(r["family"] for r in rows)),
        "by_length_band": dict(Counter(r["length_band"] for r in rows)),
        "by_gap_band": dict(Counter(r["gap_band"] for r in rows)),
        "by_target": dict(Counter(str(r["target_ohm"]) for r in rows)),
        "by_direction": dict(Counter(r["direction"] for r in rows)),
        "lanes": sorted(r["lane"] for r in rows if r["lane"] is not None),
    }
    payload = {"schema_version": "0.1.0", "kind": "core_pairs_classified",
               "source_run": str(args.run), "rules": {
                   "layer": "copper layer of the routed run",
                   "family": "pair id prefix",
                   "length_band": "short<20, mid 20-30, long>=30 mm",
                   "gap_band": "tight<=10 mil else wide",
                   "target_ohm": "from 800G_V21 differential impedance table (net lookup)"},
               "summary": summary, "pairs": rows}
    args.out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"{'pair':14} {'layer':7} {'family':8} {'L(mm)':7} {'band':6} {'w':5} {'gap':6} {'gapb':6} {'target':6}")
    for r in rows:
        print(f"{r['pair_id']:14} {r['layer']:7} {r['family']:8} {r['length_mm']:7} "
              f"{r['length_band']:6} {r['width_mil']:5} {r['gap_mil']:6} {r['gap_band']:6} {str(r['target_ohm']):6}")
    print("summary:", json.dumps(summary, ensure_ascii=False))
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
