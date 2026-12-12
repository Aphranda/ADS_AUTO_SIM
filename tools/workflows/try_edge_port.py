#!/usr/bin/env python3
"""Try to create one valid edge port (with reference) by scanning trace edges."""
import sys
from pathlib import Path

REPO = Path(r"D:\Work\ADS_AUTO_SIM")
sys.path.insert(0, str(REPO / "src"))

from ansys.aedt.core import Hfss3dLayout, settings  # noqa: E402

settings.use_grpc_api = False
PROJ = REPO / "projects/dsp_cpwg_baseline/golden/run/TX1_ports3.aedt"

app = Hfss3dLayout(project=str(PROJ), design="CW", version="2026.1",
                   non_graphical=True, new_desktop=True, close_on_exit=True)


def prims():
    m = app.modeler
    for attr in ("_primitives", "primitives", "objects"):
        try:
            v = getattr(m, attr)
            if callable(v):
                v = v()
            if v:
                return v
        except Exception:
            continue
    return {}


def errors(tag=None):
    app.odesign.ValidateCircuit()
    msgs = app.odesktop.GetMessages(app.project_name, app.design_name, 0)
    errs = [m for m in msgs if "[error]" in m.lower()]
    if tag:
        errs = [m for m in errs if tag in m]
    return errs


try:
    items = prims()
    names = list(items.keys()) if hasattr(items, "keys") else [getattr(p, "name", "?") for p in items]
    print("primitives:", len(names))
    traces = [n for n in names if "D1_TX1_IN" in str(n)]
    print("traces:", traces[:6])
    if not traces:
        raise SystemExit("no trace objects found")

    target = traces[0]
    obj = items[target] if hasattr(items, "__getitem__") else None
    n_edges = 0
    try:
        n_edges = len(obj.edges)
    except Exception as exc:
        print("edge count failed:", type(exc).__name__)
    print("target:", target, "edges:", n_edges)

    base_errs = len(errors())
    print("baseline errors:", base_errs)

    for e in range(1, max(3, n_edges) + 1):
        try:
            app.create_edge_port(assignment=target, edge_number=e,
                                 reference_primitive="gnd_l3",
                                 reference_edge_number=0)
        except Exception as exc:
            print(f"edge {e}: create failed {type(exc).__name__}: {str(exc)[:90]}")
            continue
        bad = errors(tag=target)
        print(f"edge {e}: errors-for-port={len(bad)}")
        if not bad:
            print("  -> edge", e, "looks valid")
            break
finally:
    try:
        app.release_desktop(True, True)
    except Exception:
        pass
