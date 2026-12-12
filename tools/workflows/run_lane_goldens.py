#!/usr/bin/env python3
"""Generate 1:1 "golden" models for the 8 DSP TX lanes and gate them.

Each lane is copied from EDB with `copy_board_geometry.py` (exact polygon outlines,
arc tessellation) and must pass `check_layout_constraints.py` (R1-R7, area <=0.5%).

Usage:
    python tools/workflows/run_lane_goldens.py [--pattern "D1_TX[0-9]+_IN"]
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PY = sys.executable
EV = REPO / "projects/dsp_cpwg_baseline/evidence"
OUT_DIR = REPO / "projects/dsp_cpwg_baseline/layout/lane_goldens"
RUN = REPO / "projects/dsp_cpwg_baseline/runs/lane_goldens.json"
AEDB = Path(r"D:\Work\DSP\Data\800G_87803_1291434\800G_87803_1291434-24.1.aedb")


def run(cmd: list[str]) -> tuple[int, str]:
    proc = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True, timeout=1800)
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pattern", default=r"D1_TX([0-9]+)_IN")
    ap.add_argument("--aedb", type=Path, default=AEDB)
    ap.add_argument("--out", type=Path, default=RUN)
    args = ap.parse_args(argv)

    params = json.loads((EV / "diff_pairs_params.json").read_text(encoding="utf-8"))
    rx = re.compile(args.pattern)
    lanes = []
    for p in params.get("pairs") or []:
        names = " ".join(str(x) for x in (p.get("p_net"), p.get("n_net")))
        m = rx.search(names)
        if not m:
            continue
        lanes.append({"pair_id": p["pair_id"], "lane": int(m.group(1)),
                      "nets": [p["p_net"], p["n_net"]],
                      "width_mil": (p.get("width_mil") or {}).get("p"),
                      "gap_mil": p.get("pitch_mil") and round((p.get("pitch_mil") or 0) - (p.get("width_mil") or {}).get("p", 0), 3),
                      "length_mm": p.get("length_p_mm"),
                      "layers": p.get("layers")})
    lanes.sort(key=lambda r: r["lane"])
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    built = []
    for lane in lanes:
        name = f"TX{lane['lane']}_{lane['pair_id']}"
        layout = OUT_DIR / f"{name}_golden_layout.json"
        svg = OUT_DIR / f"{name}_golden.svg"
        rc_copy, out_copy = run([PY, str(REPO / "tools/layout/copy_board_geometry.py"),
                                 "--aedb", str(args.aedb),
                                 "--nets", ",".join(lane["nets"]),
                                 "--label", name, "--out", str(layout), "--svg", str(svg)])
        con_json = OUT_DIR / f"{name}_constraints.json"
        rc_con, _ = run([PY, str(REPO / "tools/layout/check_layout_constraints.py"),
                         "--layout", str(layout), "--json-out", str(con_json)])
        try:
            con = json.loads(con_json.read_text(encoding="utf-8"))
        except Exception:
            con = {"verdict": "FAIL", "violations": [{"rule": "R0", "detail": "no report"}],
                   "by_rule": {}}
        meta = {}
        if layout.exists():
            try:
                meta = (json.loads(layout.read_text(encoding="utf-8")).get("metadata") or {})
            except Exception:
                meta = {}
        gv = meta.get("geometry_validation") or {}
        checks_list = gv.get("area_checks") or []
        worst = max((c.get("rel_error") or 0) for c in checks_list) if checks_list else None
        built.append({**lane, "golden": str(layout.relative_to(REPO)),
                      "svg": str(svg.relative_to(REPO)),
                      "copy_rc": rc_copy, "constraints": con.get("verdict"),
                      "violations": len(con.get("violations") or []),
                      "polygons": gv.get("polygon_count"), "vias": gv.get("via_count"),
                      "worst_area_error": worst})

    ok = [b for b in built if b["copy_rc"] == 0 and b["constraints"] == "PASS"]
    payload = {"schema_version": "0.1.0", "kind": "lane_goldens",
               "verdict": "PASS" if len(ok) == len(built) and built else "FAIL",
               "lanes_expected": len(lanes), "lanes_ok": len(ok),
               "aedb": str(args.aedb), "pattern": args.pattern,
               "wall_s": None, "lanes": built}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    for b in built:
        print(f"{b['constraints']:5} TX{b['lane']:<2} {b['pair_id']:14} polys={b['polygons']} "
              f"vias={b['vias']} worst_area_err={b['worst_area_error']}")
    print(f"verdict: {payload['verdict']}  ({len(ok)}/{len(built)}) -> {args.out}")
    return 0 if payload["verdict"] == "PASS" else 4


if __name__ == "__main__":
    raise SystemExit(main())
