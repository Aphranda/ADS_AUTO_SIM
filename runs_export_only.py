#!/usr/bin/env python3
"""Re-export an existing solved 3D Layout design to Touchstone (no re-solve).

The project keeps its solution, so a wrong file extension can be fixed in
seconds instead of re-running the 20-minute solve.

Usage:
    python runs_export_only.py <aedb> <setup> <sweep> <out_with_matching_extension>
"""
import sys
from pathlib import Path

REPO = Path(r"D:\Work\ADS_AUTO_SIM")
sys.path.insert(0, str(REPO / "src"))

from ansys.aedt.core import Hfss3dLayout  # noqa: E402
from simads.hfss import layout_ops  # noqa: E402

PROJ = Path(sys.argv[1])
SETUP, SWEEP, OUT = sys.argv[2], sys.argv[3], Path(sys.argv[4])

app = Hfss3dLayout(project=str(PROJ), version="2026.1", non_graphical=True,
                   new_desktop=True, close_on_exit=True)
try:
    ports = list(app.port_list)
    print("ports:", ports, flush=True)
    suffix = f".s{len(ports)}p"
    if OUT.suffix.lower() != suffix:
        OUT = OUT.with_suffix(suffix)
    result = layout_ops.export(app, SETUP, SWEEP, OUT, attempts=2)
    print("EXPORT", result, flush=True)
finally:
    try:
        app.release_desktop(False, True)
    except Exception:
        pass
