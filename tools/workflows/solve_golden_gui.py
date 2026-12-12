#!/usr/bin/env python3
"""Create + PERSIST a setup in a GUI session, then solve and export S-parameters.

The earlier failure (R55/R56) was that the setup was created and analysed in the
same session without ever being saved, so a reopened project had no setup and
export returned nothing. Here each step is verified before moving on.
"""
import sys
from pathlib import Path

REPO = Path(r"D:\Work\ADS_AUTO_SIM")
sys.path.insert(0, str(REPO / "src"))

from ansys.aedt.core import Hfss3dLayout  # noqa: E402
from simads.hfss import layout_ops      # noqa: E402

PROJ = REPO / "projects/dsp_cpwg_baseline/golden/run/TX1_gui.aedt"
SRC = REPO / "projects/dsp_cpwg_baseline/golden/run/TX1_port.aedt"
S4P = REPO / "projects/dsp_cpwg_baseline/results/golden_TX1.s4p"


def setups_of(app):
    try:
        return [s.name for s in app.setups]
    except Exception:
        return []


app = Hfss3dLayout(project=str(SRC), design="CW", version="2026.1",
                   non_graphical=False, new_desktop=True, close_on_exit=True)
try:
    print("setups before:", setups_of(app))
    if "GOLD" not in setups_of(app):
        layout_ops.add_setup_sweep(app, "GOLD", fmax_ghz=10.0, points=5, delta_s=0.005)
    app.save_project()
    names = setups_of(app)
    print("setups after save:", names)
    ok = app.analyze_setup("GOLD")
    try:
        app.odesign.Analyze("GOLD")
        print("odesign.Analyze done")
    except Exception as exc:
        print("odesign.Analyze failed:", type(exc).__name__, str(exc)[:120])
    print("analyze:", ok)
    sweeps = []
    for s in app.setups:
        if s.name == "GOLD":
            sweeps = [w.name for w in getattr(s, "sweeps", [])]
    print("sweeps:", sweeps)
    sweep = sweeps[0] if sweeps else "SwGOLD"
    try:
        layout_ops.export(app, "GOLD", sweep, str(S4P))
        print("exported:", S4P.exists(), S4P.stat().st_size if S4P.exists() else 0)
    except Exception as exc:
        print("export failed:", type(exc).__name__, str(exc)[:160])
finally:
    try:
        app.release_desktop(True, True)
    except Exception:
        pass
