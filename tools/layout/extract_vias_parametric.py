"""Export board padstack instances and distinguish drilled vias from pins (PyEDB gRPC)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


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
    if not args.all_vias and not nets:
        ap.error("provide --all-vias or --nets-file with nonempty segment nets")

    from ansys.aedt.core import Edb
    edb = Edb(str(args.aedb), version="2026.1", isreadonly=True)
    try:
        payload = extract(edb.padstacks.instances, None if args.all_vias else nets)
        payload["signal_layers"] = list(edb.stackup.signal_layers)
    finally:
        edb.close()
    payload["source"] = str(args.aedb)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {args.out}  instances={payload['instance_count']} vias={payload['count']}")
    return 0


def dimensions(ps):
    hole = ps.hole_diameter
    pads = {}
    for layer, pad in ps.pad_by_layer.items():
        if pad is not None and pad.shape == "circle":
            pads[layer] = mm(pad.parameters_values[0])
    return {"drill_mm": mm(hole) if hole is not None else None, "circle_pads_mm": pads}


def extract(instances, nets=None):
    definitions = {}
    vias, others = [], []
    for key, inst in instances.items():
        try:
            net = inst.net_name
            if nets is not None and net not in nets:
                continue
            x, y = inst.position
            name = inst.padstack_definition
            if name not in definitions:
                definitions[name] = dimensions(inst.padstack_def)
            record = {
                "id": key, "net": net, "x_mm": mm(x), "y_mm": mm(y),
                "padstack": name, "is_pin": inst.is_pin,
                "top_layer": inst.start_layer, "bottom_layer": inst.stop_layer,
                "drill_mm": definitions[name]["drill_mm"],
                "backdrill_top": inst.backdrill_top, "backdrill_bottom": inst.backdrill_bottom,
                "backdrill_type": inst.backdrill_type, "backdrill_layer": inst.backdrill_layer,
                "backdrill_diameter_mm": mm(inst.backdrill_diameter),
                "backdrill_offset_mm": mm(inst.backdrill_offset),
            }
            is_via = (not record["is_pin"] and record["top_layer"] != record["bottom_layer"]
                      and (record["drill_mm"] or 0) > 0)
            (vias if is_via else others).append(record)
        except Exception as exc:
            raise RuntimeError(f"Failed to extract padstack instance {key}: {exc}") from exc
    if not vias and not others:
        raise ValueError("No matching padstack instances. Check EDB and network names.")
    return {"kind": "parametric", "units": "mm", "filtered_to_lane_nets": nets is not None,
            "instance_count": len(vias) + len(others), "count": len(vias),
            "definitions": definitions, "vias": vias, "other_instances": others}


if __name__ == "__main__":
    raise SystemExit(main())
