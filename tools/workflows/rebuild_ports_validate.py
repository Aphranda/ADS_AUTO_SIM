#!/usr/bin/env python3
"""Rebuild ports with AEDT's own net-based port creator, then validate only.

Prior ports had Reference="" (no reference conductor), which makes the mesh fail.
Here we copy the project (aedt + aedb), delete every port and let AEDT create
ports from the nets, then check ValidateCircuit() and the message window.
"""
import shutil
import sys
from pathlib import Path

REPO = Path(r"D:\Work\ADS_AUTO_SIM")
sys.path.insert(0, str(REPO / "src"))

from ansys.aedt.core import Hfss3dLayout, settings  # noqa: E402

settings.use_grpc_api = False

SRC_DIR = REPO / "projects/dsp_cpwg_baseline/golden/run"
SRC = SRC_DIR / "TX1_port.aedt"
DST = SRC_DIR / "TX1_ports2.aedt"

for suffix in ("", "results"):
    pass

# copy project + its aedb
for p in (SRC, SRC.with_suffix(".aedb")):
    if not p.exists():
        raise SystemExit(f"missing source: {p}")
dst = DST
if dst.exists():
    dst.unlink()
if dst.with_suffix(".aedb").exists():
    shutil.rmtree(dst.with_suffix(".aedb"))
shutil.copy2(SRC, dst)
shutil.copytree(SRC.with_suffix(".aedb"), dst.with_suffix(".aedb"))
for lock in dst.parent.glob("*.lock"):
    lock.unlink(missing_ok=True)

app = Hfss3dLayout(project=str(dst), design="CW", version="2026.1",
                   non_graphical=True, new_desktop=True, close_on_exit=True)
try:
    print("ports before:", app.port_list)
    for name in list(app.port_list):
        try:
            app.modeler.boundaries[name].delete()
        except Exception as exc:
            print("delete", name, "failed:", type(exc).__name__)
    print("ports after delete:", app.port_list)

    for nets in (["D1_TX1_IN-", "D1_TX1_IN+"], "D1_TX1_IN-,D1_TX1_IN+"):
        try:
            made = app.create_ports_by_nets(nets)
            print("create_ports_by_nets ->", len(made) if made else 0)
            break
        except Exception as exc:
            print("create_ports_by_nets failed:", type(exc).__name__, str(exc)[:120])

    print("ports now:", app.port_list)
    app.save_project()
    print("ValidateCircuit:", app.odesign.ValidateCircuit())
    msgs = app.odesktop.GetMessages(app.project_name, app.design_name, 0)
    errs = [m for m in msgs if "[error]" in m.lower()]
    print("errors:", len(errs))
    for m in errs[:6]:
        print("  ", m[:150])
finally:
    try:
        app.release_desktop(True, True)
    except Exception:
        pass
