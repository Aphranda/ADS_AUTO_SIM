#!/usr/bin/env python3
"""Ablation builder for the TX1_2L cutout (pyedb only, no AEDT licence).

Copies TX1_2L.aedb and removes geometry so a failing solve can be attributed:

    python runs_ablate_2l.py novias      # delete every via, keep polygons
    python runs_ablate_2l.py nognd       # delete GND-net polygons, keep vias
    python runs_ablate_2l.py both        # both of the above

Each variant lands in .simads/ablate/<name>/ as a self-contained .aedb.
"""
import shutil
import sys
from pathlib import Path

import pyedb

REPO = Path(r"D:\Work\ADS_AUTO_SIM")
SRC = REPO / "projects/dsp_cpwg_baseline/golden/run/cutout/TX1_2L.aedb"
DST_ROOT = REPO / ".simads/ablate"


def build(name: str, drop_vias: bool, drop_gnd: bool) -> Path:
    dst = DST_ROOT / name / "TX1_2L.aedb"
    if dst.exists():
        shutil.rmtree(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(SRC, dst)
    edb = pyedb.Edb(str(dst))
    removed = {"vias": 0, "primitives": 0}
    try:
        if drop_vias:
            for _, inst in list(edb.padstacks.instances.items()):
                try:
                    inst.delete()
                    removed["vias"] += 1
                except Exception:
                    pass
        if drop_gnd:
            for _, prim in list(edb.modeler.primitives.items()):
                net = str(getattr(prim, "net_name", "") or "")
                if net.upper().startswith("GND"):
                    try:
                        prim.delete()
                        removed["primitives"] += 1
                    except Exception:
                        pass
        edb.save()
    finally:
        edb.close()
    print(f"{name}: removed {removed}, dst={dst}")
    return dst


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "novias"
    build(which, drop_vias=which in ("novias", "both"), drop_gnd=which in ("nognd", "both"))
