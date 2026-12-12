#!/usr/bin/env python3
"""Fix attempt: recreate pin ports slightly INSIDE the trace, then validate+solve.

agent-5 found the real blocker: mesh fails with
  "failed to collect the port geometry needed for meshing"
  "The edge port geometry is no longer valid or is incompatible with the port type"
So the ports are not sitting on valid metal. We copy the project, delete all ports,
and place fresh pin ports 50 um inside each trace end (along the trace direction).
"""
import shutil
import sys
from pathlib import Path

REPO = Path(r"D:\Work\ADS_AUTO_SIM")
sys.path.insert(0, str(REPO / "src"))

from ansys.aedt.core import Hfss3dLayout, settings  # noqa: E402
from simads.hfss import layout_ops               # noqa: E402

settings.use_grpc_api = False       # needed for odesktop.GetMessages in 1.10

SRC = REPO / "projects/dsp_cpwg_baseline/golden/run/TX1_port.aedt"
DST = REPO / "projects/dsp_cpwg_baseline/golden/run/TX1_fix.aedt"
LAYOUT = REPO / "projects/dsp_cpwg_baseline/layout/lane_goldens/TX1_HTX1_golden_layout.json"
S4P = REPO / "projects/dsp_cpwg_baseline/results/golden_TX1.s4p"

if DST.exists():
    DST.unlink()
shutil.copy2(SRC, DST)
for lock in DST.parent.glob("*.lock"):
    lock.unlink(missing_ok=True)

import json

data = json.loads(LAYOUT.read_text(encoding="utf-8"))
ports = data.get("ports") or []
sites = {}
for p in ports:
    layer = str(p.get("layer", "L4_ART"))
    sites.setdefault(layer, []).append((str(p["name"]), float(p["x"]), float(p["y"])))

app = Hfss3dLayout(project=str(DST), design="CW", version="2026.1",
                   non_graphical=True, new_desktop=True, close_on_exit=True)
try:
    print("ports before:", app.port_list)
    for name in list(app.port_list):
        try:
            app.modeler.delete_ports([name]) if hasattr(app.modeler, "delete_ports") else None
        except Exception:
            pass
    try:
        for p in list(app.ports):
            p.delete()
    except Exception as exc:
        print("delete via port objects failed:", type(exc).__name__)
    print("ports after delete:", app.port_list)

    ref = {"L4_ART": "L3_GND", "TOP": "L2_GND"}
    made = []
    for layer, items in sites.items():
        # shift each site 50 um inward toward the trace centre (use pair direction)
        shifted = []
        for i, (nm, x, y) in enumerate(items):
            other = items[1 - i] if len(items) >= 2 else items[0]
            dx, dy = other[1] - x, other[2] - y
            norm = (dx * dx + dy * dy) ** 0.5 or 1.0
            shifted.append((nm, x + 0.05 * dx / norm, y + 0.05 * dy / norm))
        try:
            made += layout_ops.add_pin_ports(app, shifted, top=layer, bottom=ref.get(layer, "L2_GND"))
        except Exception as exc:
            print("add_pin_ports failed:", type(exc).__name__, str(exc)[:140])
    print("ports recreated:", len(made), "->", app.port_list)
    app.save_project()

    print("ValidateCircuit:", app.odesign.ValidateCircuit())
    msgs = app.odesktop.GetMessages(app.project_name, app.design_name, 0)
    errs = [m for m in msgs if "[error]" in m.lower()]
    print("errors:", len(errs))
    for m in errs[:6]:
        print("  ", m[:160])

    if not errs:
        ok = app.analyze_setup("GOLD")
        print("analyze:", ok)
        try:
            layout_ops.export(app, "GOLD", "SwGOLD", str(S4P))
            print("exported:", S4P.exists())
        except Exception as exc:
            print("export failed:", type(exc).__name__, str(exc)[:140])
finally:
    try:
        app.release_desktop(True, True)
    except Exception:
        pass
