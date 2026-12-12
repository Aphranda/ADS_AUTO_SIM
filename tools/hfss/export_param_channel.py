#!/usr/bin/env python3
"""Export Touchstone from an already-solved HFSS 3D design (no re-solve).

Used when analyze_setup() reported False although AEDT logged
"Design setup ... solved correctly" (the solution is on disk either way).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(r"D:\Work\ADS_AUTO_SIM")
sys.path.insert(0, str(REPO / "src"))

from ansys.aedt.core import Hfss  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--project", type=Path, required=True)
ap.add_argument("--design", default="DiffViaChannel")
ap.add_argument("--setup", default="Setup_0to38G")
ap.add_argument("--sweep", default="Sweep_0to38G_401pt")
ap.add_argument("--s4p", type=Path, required=True)
args = ap.parse_args()

app = Hfss(project=str(args.project), design=args.design, version="2026.1",
           non_graphical=True, new_desktop=True, close_on_exit=True)
try:
    print("ports:", list(app.ports), flush=True)
    try:
        print("sweeps:", list(app.existing_analysis_sweeps), flush=True)
    except Exception as exc:  # noqa: BLE001
        print("sweeps !", type(exc).__name__, str(exc)[:100], flush=True)
    args.s4p.parent.mkdir(parents=True, exist_ok=True)
    out = app.export_touchstone(setup=args.setup, sweep=args.sweep,
                                output_file=str(args.s4p))
    size = args.s4p.stat().st_size if args.s4p.exists() else 0
    print(json.dumps({"exported": str(out), "s4p": str(args.s4p), "bytes": size}))
finally:
    try:
        app.release_desktop(False, True)
    except Exception:
        pass
