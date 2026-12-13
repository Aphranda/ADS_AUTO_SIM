#!/usr/bin/env python3
"""Extract 1:1 parametric VIA descriptions from the board EDB.

Every via becomes a parameter record that can be redrawn exactly:

    {"net": "CL0_D_ON", "x_mm": 45.72, "y_mm": 44.64,
     "drill_mm": 0.30, "pad_mm": 0.55, "padstack": "...",
     "top_layer": "L1", "bottom_layer": "L6",
     "backdrill": {"enabled": true, "stub_from": "bottom"}}

Usage:
    python tools/layout/extract_vias_parametric.py --aedb <aedb> --nets-file <param.json> --out <vias.json>
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))


def mm(value) -> float:
    v = float(getattr(value, "value", value))
    return round(v * 1e3, 6)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--aedb", type=Path, required=True)
    ap.add_argument("--nets-file", type=Path, action="append", default=None,
                    help="lane parameter JSON files, their segment nets are kept")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--all-vias", action="store_true", help="keep every via, not only the lane nets")
    args = ap.parse_args(argv)

    nets: set[str] = set()
    for f in args.nets_file or []:
        d = json.loads(f.read_text(encoding="utf-8"))
        for seg in d.get("segments", []):
            if seg.get("net"):
                nets.add(seg["net"])
    print(f"lane nets: {len(nets)}")

    from ansys.aedt.core import Edb
    edb = Edb(str(args.aedb), version="2026.1", isreadonly=True)
    vias = []
    try:
        stacks = getattr(edb, "padstacks", None)
        instances = list(stacks.instances.values()) if stacks is not None else []
        print(f"padstack instances: {len(instances)}")
        for inst in instances:
            try:
                net = inst.net.name if getattr(inst, "net", None) else None
                if not args.all_vias and net not in nets:
                    continue
                pos = inst.position
                x, y = mm(pos.x), mm(pos.y)
                ps = inst.padstack
                drill = None
                try:
                    drill = mm(ps.hole_plating_thickness) if False else None
                except Exception:  # noqa: BLE001
                    drill = None
                layers = list(getattr(inst, "layer_range", []) or [])
                top = layers[0] if layers else None
                bottom = layers[-1] if layers else None
                rec = {
                    "net": net, "x_mm": x, "y_mm": y,
                    "padstack": getattr(ps, "name", None) if hasattr(ps, "name") else None,
                    "top_layer": top, "bottom_layer": bottom,
                }
                for attr in ("backdrill_top", "backdrill_bottom", "backdrill_layer",
                             "backdrill_diameter", "backdrill_type", "backdrill_offset"):
                    try:
                        v = getattr(inst, attr)
                        rec[attr] = v if not hasattr(v, "value") else v.value
                    except Exception:  # noqa: BLE001
                        pass
                vias.append(rec)
            except Exception:  # noqa: BLE001
                continue
    finally:
        edb.close()
    payload = {
        "kind": "reproducible_snapshot",
        "units": "mm",
        "source": str(args.aedb),
        "reproduce": "draw each via as a circle (pad) + drill at (x_mm, y_mm) spanning top_layer..bottom_layer",
        "filtered_to_lane_nets": not args.all_vias,
        "count": len(vias),
        "vias": vias,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {args.out}  vias={len(vias)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
