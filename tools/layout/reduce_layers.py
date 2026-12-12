#!/usr/bin/env python3
"""Reduce the cutout model to signal + reference layers only (keep vias).

Copies TX1.aedb -> TX1_2L.aedb, then removes every stackup layer that is not one
of the kept signal/reference layers. Vias that only span kept layers survive.
"""
import shutil
import sys
from pathlib import Path

REPO = Path(r"D:\Work\ADS_AUTO_SIM")
sys.path.insert(0, str(REPO / "src"))

from ansys.aedt.core import Edb  # noqa: E402

SRC = REPO / "projects/dsp_cpwg_baseline/golden/run/cutout/TX1.aedb"
DST = REPO / "projects/dsp_cpwg_baseline/golden/run/cutout/TX1_2L.aedb"
KEEP = {"TOP", "L4_ART", "L3_GND"}

if DST.exists():
    shutil.rmtree(DST, ignore_errors=True)
shutil.copytree(SRC, DST)

edb = Edb(str(DST), version="2026.1", isreadonly=False)
try:
    raw = edb.stackup.layers
    names = [n for n in raw] if raw and isinstance(next(iter(raw)), str) else [l.name for l in raw]
    print("layers before:", names, flush=True)
    vias_before = len(list(edb.padstacks.vias))
    print("vias before:", vias_before, flush=True)

    removed = []
    for name in names:
        if name in KEEP:
            continue
        try:
            edb.stackup.remove_layer(name)
            removed.append(name)
        except Exception as exc:
            print(f"remove {name} failed: {type(exc).__name__}: {str(exc)[:80]}", flush=True)
    print("removed:", removed, flush=True)
    raw2 = edb.stackup.layers
    print("layers after:", [n for n in raw2] if raw2 and isinstance(next(iter(raw2)), str) else [l.name for l in raw2], flush=True)
    edb.save()
    print("saved", DST, flush=True)
finally:
    edb.close()
