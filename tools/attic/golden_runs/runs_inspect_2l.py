#!/usr/bin/env python3
"""Read-only pyedb probe of the 3-layer cutout (no AEDT licence needed).

Confirms the facts a handover must not guess: layer list, primitive count,
via count and port names of TX1_2L.aedb.
"""
import json
from pathlib import Path

import pyedb

REPO = Path(r"D:\Work\ADS_AUTO_SIM")
PROJ = REPO / "projects/dsp_cpwg_baseline/golden/run/cutout/TX1_2L.aedb"
OUT = REPO / "projects/dsp_cpwg_baseline/runs/inspect_TX1_2L.json"

edb = pyedb.Edb(str(PROJ))
try:
    def names(obj):
        if hasattr(obj, "keys"):
            return list(obj.keys())
        return [getattr(o, "name", None) or str(o) for o in obj]

    layers = names(edb.stackup.layers)
    prims = len(edb.modeler.primitives)
    padstacks = edb.padstacks.instances
    vias = len(padstacks)
    ports = names(edb.ports)
    payload = {
        "project": str(PROJ),
        "layers": layers,
        "layer_count": len(layers),
        "primitives": prims,
        "vias": vias,
        "ports": ports,
        "ports_type": type(edb.ports).__name__,
        "padstacks_type": type(padstacks).__name__,
    }
finally:
    try:
        edb.close()
    except Exception:
        pass

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
print("RESULT " + json.dumps(payload, ensure_ascii=False))
