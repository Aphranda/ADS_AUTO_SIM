#!/usr/bin/env python3
"""Create one port and immediately read its Reference (seconds, no solve)."""
import json
import sys
from pathlib import Path

REPO = Path(r"D:\Work\ADS_AUTO_SIM")
sys.path.insert(0, str(REPO / "src"))

from ansys.aedt.core import Hfss3dLayout, settings  # noqa: E402

settings.use_grpc_api = False
PROJ = REPO / "projects/dsp_cpwg_baseline/golden/run/TX1_ports3.aedt"
LAYOUT = REPO / "projects/dsp_cpwg_baseline/layout/lane_goldens/TX1_HTX1_golden_layout.json"

data = json.loads(LAYOUT.read_text(encoding="utf-8"))
ports = [p for p in data.get("ports", []) if p.get("layer") == "L4_ART"]
pt = ports[0] if ports else {"name": "PT", "x": 0.0, "y": 0.0}

app = Hfss3dLayout(project=str(PROJ), design="CW", version="2026.1",
                   non_graphical=True, new_desktop=True, close_on_exit=True)


def show(tag):
    print(f"--- {tag}: ports={app.port_list}")
    try:
        b = app.boundaries
        print("   boundaries type:", type(b).__name__)
        for name in app.port_list:
            try:
                obj = b[name]
                props = getattr(obj, "props", None)
                if props is not None:
                    keys = [k for k in props.keys() if "refer" in k.lower() or "type" in k.lower()]
                    print("   ", name, {k: props[k] for k in keys})
                else:
                    print("   ", name, "no props attr")
            except Exception as exc:
                print("   ", name, "read failed:", type(exc).__name__)
    except Exception as exc:
        print("   boundaries unavailable:", type(exc).__name__, str(exc)[:80])


try:
    show("before")
    try:
        app.create_pin_port(name="TP1", x=float(pt["x"]), y=float(pt["y"]),
                            top_layer="L4_ART", bottom_layer="L3_GND")
        print("pin port created")
    except Exception as exc:
        print("create_pin_port failed:", type(exc).__name__, str(exc)[:140])
    show("after pin")

    # if reference is still empty, try an edge port on the net's object
    try:
        objs = app.modeler.objects_by_net
        names = list(objs.get("D1_TX1_IN-", []) or [])
        print("objects for net:", names[:4])
        if names:
            app.create_edge_port(assignment=str(names[0]), edge_number=1,
                                 reference_primitive="gnd_l3", reference_edge_number=0)
            print("edge port created")
    except Exception as exc:
        print("create_edge_port failed:", type(exc).__name__, str(exc)[:140])
    show("after edge")
finally:
    try:
        app.release_desktop(False, False)
    except Exception:
        pass
