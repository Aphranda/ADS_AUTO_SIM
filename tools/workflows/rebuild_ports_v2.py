#!/usr/bin/env python3
"""Delete existing ports with app.delete_port, then let AEDT create ports from nets."""
import json
import shutil
import sys
from pathlib import Path

REPO = Path(r"D:\Work\ADS_AUTO_SIM")
sys.path.insert(0, str(REPO / "src"))

from ansys.aedt.core import Hfss3dLayout, settings  # noqa: E402

settings.use_grpc_api = False

SRC = REPO / "projects/dsp_cpwg_baseline/golden/run/TX1_port.aedt"
DST = REPO / "projects/dsp_cpwg_baseline/golden/run/TX1_ports3.aedt"

if DST.exists():
    DST.unlink()
if DST.with_suffix(".aedb").exists():
    shutil.rmtree(DST.with_suffix(".aedb"))
shutil.copy2(SRC, DST)
shutil.copytree(SRC.with_suffix(".aedb"), DST.with_suffix(".aedb"))
for lock in DST.parent.glob("*.lock"):
    lock.unlink(missing_ok=True)

app = Hfss3dLayout(project=str(DST), design="CW", version="2026.1",
                   non_graphical=True, new_desktop=True, close_on_exit=True)
try:
    print("ports before:", app.port_list)
    for name in list(app.port_list):
        try:
            app.delete_port(name)
            print("deleted", name)
        except Exception as exc:
            print("delete", name, "failed:", type(exc).__name__, str(exc)[:90])
    print("ports after:", app.port_list)

    made = []
    for nets in (["D1_TX1_IN-", "D1_TX1_IN+"], "D1_TX1_IN-,D1_TX1_IN+"):
        try:
            res = app.create_ports_by_nets(nets)
            made = list(res or [])
            print("create_ports_by_nets ->", len(made))
            break
        except Exception as exc:
            print("create_ports_by_nets failed:", type(exc).__name__, str(exc)[:110])

    print("ports now:", app.port_list)
    app.save_project()
    print("ValidateCircuit:", app.odesign.ValidateCircuit())
    msgs = app.odesktop.GetMessages(app.project_name, app.design_name, 0)
    errs = [m for m in msgs if "[error]" in m.lower()]
    print("errors:", len(errs))
    for m in errs[:8]:
        print("  ", m[:150])
finally:
    try:
        app.release_desktop(True, True)
    except Exception:
        pass
