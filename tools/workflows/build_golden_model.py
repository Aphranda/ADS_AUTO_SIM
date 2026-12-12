#!/usr/bin/env python3
"""Create an 8-layer 3D Layout project carrying one golden lane, then stop.

Step 1 of "golden solve": build the project + stackup and apply the lane's
polygons/vias. Solving is a separate step so a failure here is reported clearly.
"""
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(r"D:\Work\ADS_AUTO_SIM")
sys.path.insert(0, str(REPO / "src"))

from simads.hfss import layout_ops  # noqa: E402

LANE = "TX1_HTX1"
layout_json = REPO / f"projects/dsp_cpwg_baseline/layout/lane_goldens/{LANE}_golden_layout.json"
project = REPO / f"projects/dsp_cpwg_baseline/golden/run/{LANE}_model.aedt"
project.parent.mkdir(parents=True, exist_ok=True)

data = json.loads(layout_json.read_text(encoding="utf-8"))
layers = sorted({s["layer"] for s in data["shapes"] if s["kind"] in ("polygon", "rect")})
print("polygon layers:", layers, "vias:", sum(1 for s in data["shapes"] if s["kind"] == "via"))

with layout_ops.open_layout(project, "GOLD", version="2026.1") as app:
    sid = layout_ops.apply_stackup(app, REPO / "config/stackups/TU933P_8L.json")
    print("stackup:", sid)

cmd = [sys.executable, str(REPO / "tools/hfss/replace_hfss3dlayout_layout_primitives.py"),
       "--project", str(project), "--design", "GOLD", "--layout", str(layout_json),
       "--signal-layer", "TOP", "--reference-ground-layer", "L2_GND",
       "--via-top-layer", "TOP", "--via-bottom-layer", "L8_BOTTOM",
       "--execute", "--save", "--non-graphical", "--output",
       str(project.parent / "apply_report.json")]
proc = subprocess.run(cmd, capture_output=True, text=True, timeout=2400)
print("apply rc:", proc.returncode)
print((proc.stdout or "")[-1200:])
print((proc.stderr or "")[-600:])
