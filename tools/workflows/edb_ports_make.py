#!/usr/bin/env python3
"""Create ports in EDB (with reference polygon) for one golden lane, then validate."""
import shutil
import sys
from pathlib import Path

REPO = Path(r"D:\Work\ADS_AUTO_SIM")
sys.path.insert(0, str(REPO / "src"))

AEDB_SRC = Path(r"D:\Work\DSP\Data\800G_87803_1291434\800G_87803_1291434-24.1.aedb")
WORK = REPO / "projects/dsp_cpwg_baseline/golden/run/edb_ports"
AEDB = WORK / AEDB_SRC.name
NETS = ("D1_TX1_IN-", "D1_TX1_IN+")
REFL = "L3_GND"

if WORK.exists():
    shutil.rmtree(WORK, ignore_errors=True)
WORK.mkdir(parents=True, exist_ok=True)
shutil.copytree(AEDB_SRC, AEDB)

from ansys.aedt.core import Edb  # noqa: E402

edb = Edb(str(AEDB), version="2026.1", isreadonly=False)
try:
    prims = list(edb.modeler.primitives)
    print("primitives:", len(prims))
    by_net = {}
    for p in prims:
        by_net.setdefault(getattr(p, "net_name", None), []).append(p)
    gnd_cands = [p for p in prims
                 if str(getattr(p, "layer_name", "")) == REFL and str(getattr(p, "net_name", "")) == "GND"]
    print("nets found:", [n for n in by_net if n in NETS], "| GND polys on", REFL, ":", len(gnd_cands))
    if not gnd_cands:
        print("no GND polygon on", REFL)
    ref = gnd_cands[0] if gnd_cands else None

    for net in NETS:
        items = by_net.get(net) or []
        if not items:
            print("no primitives for", net)
            continue
        sig = items[0]
        try:
            pts = list(sig.polygon_data.points)
            import math
            pts = [(float(q[0]), float(q[1])) for q in pts
                   if math.isfinite(float(q[0])) and abs(float(q[1])) < 1e6]
            term = pts[0] if pts else None
            rpt = None
            if ref is not None:
                gpts = [(float(q[0]), float(q[1])) for q in ref.polygon_data.points
                        if math.isfinite(float(q[0])) and abs(float(q[1])) < 1e6]
                rpt = gpts[0] if gpts else None
            created = edb.excitation_manager.create_edge_port_on_polygon(
                polygon=sig,
                reference_polygon=ref,
                terminal_point=list(term) if term else None,
                reference_point=list(rpt) if rpt else None,
                port_name=f"P_{net[-1]}",
                port_impedance=50.0,
                force_circuit_port=False,
            )
            print(f"port for {net}: created={created} ports={list(edb.ports)}")
        except Exception as exc:
            print(f"port for {net} failed: {type(exc).__name__}: {str(exc)[:140]}")
    edb.save()
finally:
    edb.close()
print("saved copy:", AEDB)
