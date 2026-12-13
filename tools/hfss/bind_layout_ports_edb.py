#!/usr/bin/env python3
"""Bind layout-declared ports to signal+reference polygons in the EDB.

Why a separate pass: `app.modeler.edb` is not available while the project is
being built, and an app-level `create_edge_port` leaves the port on its own net
(the trace stays on `SIG_A`, the port gets net `P1_T1`) which makes the port
electrically open. Opening the saved EDB with pyedb and calling
`excitation_manager.create_edge_port_on_polygon(signal, reference)` binds the port
to both polygons, which is what the 2-port CPWG flow already does.

Usage:
    python tools/hfss/bind_layout_ports_edb.py \
        --aedb projects/Diff_Via_Sim/layout/quick/diff_via_channel_3dl_bound.aedb \
        --layout projects/Diff_Via_Sim/layout/quick/layout.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(r"D:\Work\ADS_AUTO_SIM")
sys.path.insert(0, str(REPO / "src"))

from ansys.aedt.core import Edb  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--aedb", type=Path, required=True)
    ap.add_argument("--layout", type=Path, required=True)
    ap.add_argument("--version", default="2026.1")
    ap.add_argument("--json", type=Path, default=None)
    args = ap.parse_args(argv)

    layout = json.loads(args.layout.read_text(encoding="utf-8"))
    edb = Edb(str(args.aedb), version=args.version, isreadonly=False)
    report = {"edb": str(args.aedb), "ports": {}}
    try:
        # pyedb primitives expose the AEDT name as `aedt_name` (`.name` is not set)
        prims = {getattr(p, "aedt_name", None) or getattr(p, "name", None): p
                 for p in edb.modeler.primitives}
        for port in layout.get("ports", []):
            hfss = (port.get("metadata") or {}).get("hfss") or {}
            name = port["name"]
            sig_name = hfss.get("primitive")
            ref_name = hfss.get("reference_primitive")
            if not ref_name:
                report["ports"][name] = {"skipped": "no reference_primitive"}
                continue
            sig = prims.get(sig_name)
            ref = prims.get(ref_name)
            if sig is None or ref is None:
                report["ports"][name] = {"error": f"missing {sig_name}/{ref_name}",
                                         "known": len(prims)}
                continue
            if name in edb.ports:
                edb.ports[name].delete()
            bb = sig.bbox if isinstance(getattr(sig, "bbox", None), (list, tuple)) else sig.bbox()
            y_mid = (bb[1] + bb[3]) / 2.0
            edge = int(hfss.get("edge", 1))
            if edge == 1:
                terminal = [bb[0], y_mid]
            elif edge == 3:
                terminal = [bb[2], y_mid]
            elif edge == 0:
                terminal = [(bb[0] + bb[2]) / 2.0, bb[1]]
            else:
                terminal = [(bb[0] + bb[2]) / 2.0, bb[3]]
            rb = ref.bbox if isinstance(getattr(ref, "bbox", None), (list, tuple)) else ref.bbox()
            reference = [(rb[0] + rb[2]) / 2.0, (rb[1] + rb[3]) / 2.0]
            ok = edb.excitation_manager.create_edge_port_on_polygon(
                polygon=sig, reference_polygon=ref,
                terminal_point=terminal, reference_point=reference,
                port_name=name, port_impedance=50.0, force_circuit_port=False,
            )
            port_obj = edb.ports.get(name)
            if port_obj is not None:
                props = port_obj._hfss_port_property
                props.hfss_type = "Gap"
                props.orientation = "Vertical"
                props.layer_alignment = "Upper"
                props.horizontal_extent_factor = 2.0
                props.vertical_extent_factor = 2.0
                props.radial_extent_factor = 2.0
                port_obj._hfss_port_property = props
            report["ports"][name] = {"created": bool(ok), "net": port_obj.net.name
                                     if port_obj is not None and port_obj.net else None,
                                     "terminal": terminal, "reference": reference}
        edb.save()
    finally:
        edb.close()
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    bad = [k for k, v in report["ports"].items() if not v.get("created")]
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
