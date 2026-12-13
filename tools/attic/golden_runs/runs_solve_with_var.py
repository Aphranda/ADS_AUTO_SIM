#!/usr/bin/env python3
"""Solve cutout_TX1 low-frequency, working around the 'no design variables' bug.

agent-6 found pyaedt 1.10 raises "'nonetype' object is not iterable on
_get_var_list_from_aedt" when the design has no variables; the workaround is to
create a dummy design variable so the variable manager has something to iterate.
"""
import sys
import time
from pathlib import Path

REPO = Path(r"D:\Work\ADS_AUTO_SIM")
sys.path.insert(0, str(REPO / "src"))

from ansys.aedt.core import Hfss3dLayout, settings  # noqa: E402
from simads.hfss import layout_ops               # noqa: E402

settings.use_grpc_api = False
PROJ = REPO / "projects/dsp_cpwg_baseline/golden/run/cutout/TX1.aedb"
S4P = REPO / "projects/dsp_cpwg_baseline/results/golden_TX1.s4p"

t0 = time.time()
app = Hfss3dLayout(project=str(PROJ), version="2026.1", non_graphical=True,
                   new_desktop=True, close_on_exit=True)
try:
    print("opened", round(time.time() - t0, 1), "ports", app.port_list, flush=True)
    # workaround: give the design at least one variable
    try:
        app["dummy_len"] = "1mm"
        print("variable set", round(time.time() - t0, 1), flush=True)
    except Exception as exc:
        print("variable set failed:", type(exc).__name__, str(exc)[:80], flush=True)

    print("validate", app.odesign.ValidateCircuit(), flush=True)
    layout_ops.add_setup_sweep(app, "LOW", fmax_ghz=1.0, points=2, delta_s=0.1)
    print("setup ok", round(time.time() - t0, 1), flush=True)
    ok = app.analyze_setup("LOW")
    print("analyze", ok, round(time.time() - t0, 1), flush=True)
    try:
        app.save_project()
    except Exception:
        pass
    try:
        layout_ops.export(app, "LOW", "SwLOW", str(S4P))
        print("exported", S4P.exists(), S4P.stat().st_size if S4P.exists() else 0, flush=True)
    except Exception as exc:
        print("export failed:", type(exc).__name__, str(exc)[:140], flush=True)
finally:
    try:
        app.release_desktop(True, True)
    except Exception:
        pass
print("done", round(time.time() - t0, 1), flush=True)
