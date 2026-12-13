#!/usr/bin/env python3
"""Replace pin ports with four WAVE ports on a 2L differential pair (EDB API).

Why: DSP-T07 only allows wave ports above 30 GHz. The AEDT-side edge-port route
fails on the mirrored trace ("only 3 of 4 succeed", verified: the gRPC session
died with GetAllPortsList), but pyedb exposes the EDB wave-port primitives:

  excitation_manager.create_bundle_wave_port(primitives_id, points_on_edge, ...)
      "Coordinate of the point to define the edge terminal. The point must be
       close to the target edge but not on the two ends of the edge."

Deletion uses the documented LayoutObj.delete() through pyedb's `.core` handle.

Usage: python runs_make_wave_ports.py <project.aedb> [length_mm] [w_mil] [s_mil]
"""
import sys
from pathlib import Path

import pyedb

ARGV = sys.argv[1:]
PROJ = Path(ARGV[0])
LENGTH = float(ARGV[1]) if len(ARGV) > 1 else 50.0
W = float(ARGV[2]) * 0.0254 / 1000 if len(ARGV) > 2 else 8.2 * 0.0254 / 1000
S = float(ARGV[3]) * 0.0254 / 1000 if len(ARGV) > 3 else 8.8 * 0.0254 / 1000
H_FACTOR = float(ARGV[4]) if len(ARGV) > 4 else 5.0
V_FACTOR = float(ARGV[5]) if len(ARGV) > 5 else 3.0
LENGTH_M = LENGTH * 1e-3          # EDB coordinates are metres, arguments are mm/mil
YC = S / 2 + W / 2
EPS = 0.02e-3          # 20 um inside the end, "close to the edge, not at the ends"
Z0 = 50.0

edb = pyedb.Edb(str(PROJ))
try:
    print("ports before:", list(edb.ports.keys()), flush=True)
    for name in list(edb.ports.keys()):
        edb.ports[name].core.delete()
    edb.save()
    print("ports after delete:", list(edb.ports.keys()), flush=True)

    raw = edb.modeler.primitives
    prims = list(raw.values()) if hasattr(raw, "values") else list(raw)
    traces = {}
    for p in prims:
        net = str(getattr(p, "net_name", ""))
        if str(getattr(p, "layer_name", "")) == "TOP" and net in ("SIG_P", "SIG_N"):
            traces[net] = p
    print("traces:", {k: v.id for k, v in traces.items()}, flush=True)

    made = []
    for tag, y in (("P", YC), ("N", -YC)):
        prim = traces.get(f"SIG_{tag}")
        if prim is None:
            print(f"missing trace SIG_{tag}", flush=True)
            continue
        for end, x in (("1", EPS), ("2", LENGTH_M - EPS)):
            name = f"W{end}_{tag}"
            try:
                port = edb.excitation_manager.create_bundle_wave_port(
                    [prim.id], [[x, y]], port_name=name,
                    horizontal_extent_factor=H_FACTOR, vertical_extent_factor=V_FACTOR,
                    pec_launch_width="0.01mm")
                made.append(name)
                print(f"created {name} at ({x:.3f},{y:.3f}) mm", flush=True)
            except Exception as exc:  # noqa: BLE001
                print(f"FAILED {name}: {type(exc).__name__}: {str(exc)[:160]}", flush=True)
    edb.save()
    print("final ports:", list(edb.ports.keys()), flush=True)
finally:
    edb.close()

print("made:", made, flush=True)
