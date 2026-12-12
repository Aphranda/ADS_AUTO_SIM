#!/usr/bin/env python3
"""Solve the golden model with explicit blocking wait + polling for solution data."""
import sys
import time
from pathlib import Path

REPO = Path(r"D:\Work\ADS_AUTO_SIM")
sys.path.insert(0, str(REPO / "src"))

from ansys.aedt.core import Hfss3dLayout  # noqa: E402
from simads.hfss import layout_ops      # noqa: E402

PROJ = REPO / "projects/dsp_cpwg_baseline/golden/run/TX1_port.aedt"
S4P = REPO / "projects/dsp_cpwg_baseline/results/golden_TX1.s4p"


def has_data(app, setup_sweep="GOLD : SwGOLD") -> bool:
    try:
        sol = app.post.get_solution_data(expressions=["S(P1_P,P1_P)"],
                                         setup_sweep_name=setup_sweep)
        return bool(sol) and not isinstance(sol, bool)
    except Exception:
        return False


app = Hfss3dLayout(project=str(PROJ), design="CW", version="2026.1",
                   non_graphical=False, new_desktop=True, close_on_exit=True)
try:
    try:
        app.odesktop.EnableAutoWaitForSimulation(True)
        print("auto-wait enabled")
    except Exception as exc:
        print("auto-wait unavailable:", type(exc).__name__)
    try:
        ok = app.analyze_setup("GOLD", blocking=True)
    except TypeError:
        ok = app.analyze_setup("GOLD")
    print("analyze:", ok)

    for i in range(24):                       # up to ~4 minutes
        if has_data(app):
            print("solution data available after", (i + 1) * 10, "s")
            try:
                layout_ops.export(app, "GOLD", "SwGOLD", str(S4P))
                print("exported:", S4P.exists(), S4P.stat().st_size if S4P.exists() else 0)
            except Exception as exc:
                print("export failed:", type(exc).__name__, str(exc)[:140])
            break
        time.sleep(10)
    else:
        print("no solution data after waiting")
finally:
    try:
        app.release_desktop(True, True)
    except Exception:
        pass
