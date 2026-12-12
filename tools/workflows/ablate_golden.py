#!/usr/bin/env python3
"""Ablation: minimal model (one layer, no vias) to see whether it solves."""
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(r"D:\Work\ADS_AUTO_SIM")
PY = sys.executable
sys.path.insert(0, str(REPO / "src"))

src = json.loads((REPO / "projects/dsp_cpwg_baseline/layout/lane_goldens/TX1_golden_layout.json").read_text(encoding="utf-8")) \
    if (REPO / "projects/dsp_cpwg_baseline/layout/lane_goldens/TX1_golden_layout.json").exists() else None
if src is None:
    src = json.loads((REPO / "projects/dsp_cpwg_baseline/layout/core_pairs/D1_TX1_IN_copy_layout.json").read_text(encoding="utf-8"))

polys = [s for s in src["shapes"] if s["kind"] == "polygon" and s["layer"] == "L4_ART"]
if len(polys) < 2:
    polys = [s for s in src["shapes"] if s["kind"] == "polygon"][:2]
ports = [p for p in src.get("ports", []) if p["layer"] == "L4_ART"][:2]
out = {"units": "mm", "layout_id": "ABL", "shapes": polys, "ports": ports,
       "metadata": {"layout_id": "ABL", "suppress_default_reference_ground_plane": True,
                    "geometry_validation": {"status": "passed", "area_checks": []}}}
tmp = REPO / "projects/dsp_cpwg_baseline/golden/run/ablation_layout.json"
tmp.parent.mkdir(parents=True, exist_ok=True)
tmp.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"ablation: {len(polys)} polygons, {len(ports)} ports, vias 0")

proj = REPO / "projects/dsp_cpwg_baseline/golden/run/ablation.aedt"
r = subprocess.run([PY, str(REPO / "tools/workflows/write_golden_com.py"),
                    "--layout", str(tmp), "--project", str(proj)],
                   capture_output=True, text=True, timeout=1800)
print([l for l in (r.stdout or "").splitlines() if "written" in l or "ports" in l][-3:])

from simads.hfss import layout_ops  # noqa: E402

with layout_ops.open_layout(proj, "CW", version="2026.1") as app:
    layout_ops.add_setup_sweep(app, "GOLD", fmax_ghz=10.0, points=5, delta_s=0.005)
    ok = app.analyze_setup("GOLD")
    print("ablation analyze:", ok)
