#!/usr/bin/env python3
"""Replace pin ports with TWO DIFFERENTIAL WAVE PORTS (one per pair end).

Why: per-line wave ports on this 1.3:1 coplanar pair cannot be made both
non-overlapping and correctly referenced (ROUND_25: overlap at extent 5x, and at
1.2x they interconnect - S31 = 0.995 at 50 MHz). A differential wave port spans
the pair by construction, so there is nothing to overlap.

API (pyedb 0.88, documented):
    excitation_manager.create_differential_wave_port(
        positive_primitive_id, positive_points_on_edge,
        negative_primitive_id, negative_points_on_edge,
        port_name=..., horizontal_extent_factor=..., vertical_extent_factor=...)
    -> BundleTerminal
"The point must be close to the target edge but not on the two ends of the edge."

Deletion of the pin ports uses the documented LayoutObj.delete() via `.core`.

Usage: python runs_make_diff_wave_ports.py <project.aedb> [length_mm] [w_mil] [s_mil] [h_factor] [v_factor]
"""
import sys
from pathlib import Path

import pyedb

ARGV = sys.argv[1:]
PROJ = Path(ARGV[0])
LENGTH_M = (float(ARGV[1]) if len(ARGV) > 1 else 50.0) * 1e-3
W = (float(ARGV[2]) if len(ARGV) > 2 else 8.2) * 0.0254e-3
S = (float(ARGV[3]) if len(ARGV) > 3 else 8.8) * 0.0254e-3
H_FACTOR = float(ARGV[4]) if len(ARGV) > 4 else 3.0
V_FACTOR = float(ARGV[5]) if len(ARGV) > 5 else 3.0
YC = S / 2 + W / 2
EPS = 0.02e-3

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
    print("traces:", {k: v.id for k, v in traces.items()},
          "y_pitch_mm:", round(YC * 1e3, 3), flush=True)

    for end, x in (("1", EPS), ("2", LENGTH_M - EPS)):
        name = f"DIFF{end}"
        try:
            term = edb.excitation_manager.create_differential_wave_port(
                traces["SIG_P"].id, [x, YC],
                traces["SIG_N"].id, [x, -YC],
                port_name=name,
                horizontal_extent_factor=H_FACTOR,
                vertical_extent_factor=V_FACTOR,
                pec_launch_width="0.01mm")
            print(f"created {name} at x={x * 1e3:.3f} mm -> {term}", flush=True)
        except Exception as exc:  # noqa: BLE001
            print(f"FAILED {name}: {type(exc).__name__}: {str(exc)[:180]}", flush=True)
    edb.save()
    print("final ports:", list(edb.ports.keys()), flush=True)
finally:
    edb.close()
