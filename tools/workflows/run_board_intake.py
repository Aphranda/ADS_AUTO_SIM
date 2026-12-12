#!/usr/bin/env python3
"""W5 board intake: EDB -> pair table -> statistics -> layout schema.

One workflow, three steps, all evidence under projects/dsp_cpwg_baseline/evidence/.
Each step is a separate script so it can be run alone, but this driver makes the
chain a first-class workflow with a single verdict.

Usage:
    python tools/workflows/run_board_intake.py [--aedb <path>]
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PY = sys.executable
EV = REPO / "projects/dsp_cpwg_baseline/evidence"
DEFAULT_AEDB = Path(r"D:\Work\DSP\Data\800G_87803_1291434\800G_87803_1291434-24.1.aedb")


def run(cmd: list[str]) -> tuple[int, str]:
    proc = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True, timeout=1800)
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--aedb", type=Path, default=DEFAULT_AEDB)
    ap.add_argument("--out", type=Path, default=REPO / "projects/dsp_cpwg_baseline/runs/board_intake.json")
    args = ap.parse_args(argv)

    steps = []
    t0 = time.time()
    if not args.aedb.exists():
        payload = {"schema_version": "0.1.0", "kind": "board_intake", "verdict": "FAIL",
                   "error": f"aedb not found: {args.aedb}", "steps": []}
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        print(payload["error"])
        return 2

    chain = [
        ("extract", [PY, str(REPO / "tools/extract/extract_board_pairs.py"),
                     "--aedb", str(args.aedb),
                     "--out", str(EV / "diff_pairs_params.json")]),
        ("stats", [PY, str(REPO / "tools/extract/pairs_stats.py")]),
        ("schema", [PY, str(REPO / "tools/extract/params_to_layout.py")]),
        ("dxf", [PY, str(REPO / "tools/extract/edb_to_dxf.py"), "--aedb", str(args.aedb),
                  "--layers", "TOP,L4_ART", "--out", str(EV / "board.dxf")]),
        ("svg_top", [PY, str(REPO / "tools/extract/render_dxf_svg.py"), "--dxf", str(EV / "board.dxf"),
                      "--layers", "TOP", "--out", str(EV / "board_top.svg")]),
        ("svg_l4", [PY, str(REPO / "tools/extract/render_dxf_svg.py"), "--dxf", str(EV / "board.dxf"),
                     "--layers", "L4_ART", "--out", str(EV / "board_l4.svg")]),
    ]
    failed = None
    for name, cmd in chain:
        rc, out = run(cmd)
        steps.append({"step": name, "returncode": rc, "tail": out[-600:] if rc else ""})
        print(f"{'OK  ' if rc == 0 else 'FAIL'}  {name}")
        if rc != 0:
            failed = name
            break

    params = EV / "diff_pairs_params.json"
    layout = EV / "board_param_layout.json"
    pairs = 0
    if params.exists():
        try:
            pairs = len(json.loads(params.read_text(encoding="utf-8")).get("pairs") or [])
        except Exception:
            pairs = 0

    svg_ok = (EV / "board_top.svg").exists() and (EV / "board_l4.svg").exists()
    verdict = "PASS" if (failed is None and pairs >= 10 and layout.exists() and svg_ok) else "FAIL"
    payload = {"schema_version": "0.1.0", "kind": "board_intake", "aedb": str(args.aedb),
               "verdict": verdict, "failed_step": failed, "pair_count": pairs,
               "wall_s": round(time.time() - t0, 1), "steps": steps,
               "artifacts": [str(params), str(EV / "diff_pairs_stats.json"), str(layout),
                              str(EV / "board.dxf"), str(EV / "board_top.svg"), str(EV / "board_l4.svg")]}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"verdict: {verdict}  pairs={pairs}  -> {args.out}")
    return 0 if verdict == "PASS" else 4


if __name__ == "__main__":
    raise SystemExit(main())
