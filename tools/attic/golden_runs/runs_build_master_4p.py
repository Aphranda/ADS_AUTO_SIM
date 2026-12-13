#!/usr/bin/env python3
"""Build a port-free 8-layer master of the TX1 cutout (geometry from the layout JSON).

Why a rebuild instead of a copy: the existing TX1.aedb carries two ports, and no
API in pyedb 0.88 / pyaedt 1.10 can remove them - so a clean 4-port model has to
start from geometry without ports. The layout JSON already holds the 1:1 copy
(13 polygons + 354 vias); this script lays it on the TU933P_8L stackup.

Output: .simads/master4p/TX1_master.aedt (+ .aedb), port count 0.
"""
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(r"D:\Work\ADS_AUTO_SIM")
sys.path.insert(0, str(REPO / "src"))

from simads.hfss import layout_ops  # noqa: E402

LAYOUT = REPO / "projects/dsp_cpwg_baseline/layout/cutout_TX1_both_layout.json"
STACKUP = REPO / "config/stackups/TU933P_8L.json"
PROJECT = REPO / ".simads/master4p/TX1_master.aedt"
REPORT = REPO / "projects/dsp_cpwg_baseline/runs/master4p_build.json"

PROJECT.parent.mkdir(parents=True, exist_ok=True)
data = json.loads(LAYOUT.read_text(encoding="utf-8"))
print("shapes:", len(data["shapes"]), "ports in json:", len(data.get("ports") or []), flush=True)

with layout_ops.open_layout(PROJECT, "MASTER", version="2026.1") as app:
    sid = layout_ops.apply_stackup(app, STACKUP)
    print("stackup:", sid, flush=True)
    print("ports after open:", app.port_list, flush=True)

cmd = [sys.executable, str(REPO / "tools/hfss/replace_hfss3dlayout_layout_primitives.py"),
       "--project", str(PROJECT), "--design", "MASTER", "--layout", str(LAYOUT),
       "--signal-layer", "TOP", "--reference-ground-layer", "L2_GND",
       "--via-top-layer", "TOP", "--via-bottom-layer", "L8_BOTTOM",
       "--execute", "--save", "--non-graphical",
       "--output", str(REPORT)]
proc = subprocess.run(cmd, capture_output=True, text=True, timeout=2400)
print("apply rc:", proc.returncode, flush=True)
print((proc.stdout or "")[-1500:], flush=True)
print((proc.stderr or "")[-800:], flush=True)
