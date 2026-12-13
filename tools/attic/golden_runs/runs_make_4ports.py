#!/usr/bin/env python3
"""Build a 4-port TX1 cutout: delete the 2 bad ports, add near+far pairs.

The deletion uses the open-source ansys-edb-core API through pyedb's `.core`
handle (`edb.ports[name].core.delete()`), which is the gRPC `Delete` RPC that
pyedb's own wrapper does not surface.

Port plan (topology read from the polygon geometry, not guessed):
  near pair = the two TOP connector pads at the bottom cut (y ~ 0.00945),
              reference plane L2_GND (127 um below TOP)
  far pair  = the two L4_ART traces at the top cut (y ~ 0.03270),
              reference plane L3_GND (127 um above L4_ART)

Output: cutout/TX1_4p.aedb (port-free source TX1.aedb is left untouched).
"""
import shutil
import sys
from pathlib import Path

import pyedb

REPO = Path(r"D:\Work\ADS_AUTO_SIM")
SRC = REPO / "projects/dsp_cpwg_baseline/golden/run/cutout/TX1.aedb"
DST = REPO / "projects/dsp_cpwg_baseline/golden/run/cutout/TX1_4p.aedb"
N_TOP, N_BOT = 2e-6, 2e-6   # how close to the boundary counts as "on the end edge"


def load_points(prim):
    return [(float(p[0]), float(p[1])) for p in prim.polygon_data.points
            if abs(float(p[0])) < 1e6 and abs(float(p[1])) < 1e6]


def edge_point(prim, side: str):
    """Midpoint of the polygon boundary at its extreme y (side='top'/'bottom')."""
    pts = load_points(prim)
    ys = [p[1] for p in pts]
    edge_y = max(ys) if side == "top" else min(ys)
    band = [p for p in pts if abs(p[1] - edge_y) <= 3e-6]
    xs = [p[0] for p in band]
    return [(min(xs) + max(xs)) / 2.0, edge_y]


def pick(prims, layer, net):
    cands = [p for p in prims if str(p.layer_name) == layer and str(p.net_name) == net]
    return max(cands, key=lambda p: len(load_points(p))) if cands else None


def main() -> int:
    if DST.exists():
        shutil.rmtree(DST)
    shutil.copytree(SRC, DST)

    edb = pyedb.Edb(str(DST))
    try:
        for name in list(edb.ports.keys()):
            edb.ports[name].core.delete()
            print("deleted port", name, flush=True)
        edb.save()
        print("ports now:", list(edb.ports.keys()), flush=True)

        raw = edb.modeler.primitives
        prims = list(raw.values()) if hasattr(raw, "values") else list(raw)
        em = edb.excitation_manager

        plan = []
        for net, tag in (("D1_TX1_IN-", "N"), ("D1_TX1_IN+", "P")):
            near = pick(prims, "TOP", net)
            far = pick(prims, "L4_ART", net)
            if near is not None:
                plan.append((near, "bottom", f"P1_{tag}", "L2_GND"))
            if far is not None:
                plan.append((far, "top", f"P2_{tag}", "L3_GND"))

        for prim, side, name, ref in plan:
            point = edge_point(prim, side)
            try:
                port = em.create_edge_port_vertical(
                    prim.id, point, port_name=name, impedance=50, reference_layer=ref)
                print(f"created {name} on {prim.layer_name} {prim.net_name} at {point} "
                      f"ref={ref} -> {port}", flush=True)
            except Exception as exc:  # noqa: BLE001
                print(f"FAILED {name} at {point}: {type(exc).__name__}: {str(exc)[:160]}",
                      flush=True)
        edb.save()
        print("final ports:", list(edb.ports.keys()), flush=True)
    finally:
        edb.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
