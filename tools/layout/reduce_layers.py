#!/usr/bin/env python3
"""Reduce the cutout model to ONE signal layer + ONE reference layer (2L).

The previous version kept `TOP`, `L3_GND`, `L4_ART` and deleted *every* other
stackup layer, dielectrics included. That produced a 3-copper-layer stackup with
no dielectric between the copper at all, and it dropped `L2_GND` - the plane the
TOP trace is actually referenced to. HFSS 3D Layout accepts that model
(`ValidateCircuit=1`) but the solver then dies with

    process hf3d error: Failure in processing solution for output.

This version keeps the signal layer, the dielectric below it and the reference
plane, and removes everything below the reference plane - so the stackup stays
physically valid and the reference plane survives.

Usage:
    python tools/layout/reduce_layers.py                 # TOP + L2_GND
    python tools/layout/reduce_layers.py --signal TOP --reference L2_GND
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

import pyedb  # noqa: E402

CUTOUT = REPO / "projects/dsp_cpwg_baseline/golden/run/cutout"
DEFAULT_SRC = CUTOUT / "TX1.aedb"
DEFAULT_DST = CUTOUT / "TX1_2L.aedb"
OUT = REPO / "projects/dsp_cpwg_baseline/runs/reduce_layers.json"
NON_STACKUP = {"Outline", "Rats", "Errors", "Symbols", "Postprocessing", "SIwave Regions"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", type=Path, default=DEFAULT_SRC)
    ap.add_argument("--dst", type=Path, default=DEFAULT_DST)
    ap.add_argument("--signal", default="TOP")
    ap.add_argument("--reference", default="L2_GND")
    ap.add_argument("--keep-dielectrics", action="store_true",
                    help="remove only copper layers below the reference, keep every "
                         "dielectric so layer z-positions (and therefore the existing "
                         "ports) stay exactly where they were")
    args = ap.parse_args(argv)

    if args.dst.exists():
        backup = REPO / ".simads" / "superseded" / args.dst.name
        backup.parent.mkdir(parents=True, exist_ok=True)
        if backup.exists():
            shutil.rmtree(backup)
        shutil.copytree(args.dst, backup)
        print(f"previous {args.dst.name} moved to {backup}", flush=True)
        shutil.rmtree(args.dst)
    shutil.copytree(args.src, args.dst)

    edb = pyedb.Edb(str(args.dst))
    report = {"src": str(args.src), "dst": str(args.dst),
              "keep": {"signal": args.signal, "reference": args.reference}}
    try:
        all_layers = list(edb.stackup.all_layers.keys())
        order = [n for n in all_layers if n not in NON_STACKUP]
        if args.reference not in order or args.signal not in order:
            raise SystemExit(f"layer not found: {args.signal}/{args.reference} in {order}")
        ref_idx = order.index(args.reference)
        keep = set(order[: ref_idx + 1])
        drop = [n for n in order[ref_idx + 1:]]
        if args.keep_dielectrics:
            drop = [n for n in drop
                    if str(getattr(edb.stackup.all_layers[n], "type", "")).lower() == "signal"]
        report["kept"] = [n for n in order if n in keep]
        report["dropped"] = drop
        report["vias_before"] = len(list(edb.padstacks.instances))
        report["primitives_before"] = len(list(edb.modeler.primitives))
        report["ports_before"] = list(edb.ports.keys())

        removed, failed = [], []
        for name in reversed(drop):
            try:
                edb.stackup.remove_layer(name)
                removed.append(name)
            except Exception as exc:  # noqa: BLE001
                failed.append(f"{name}: {type(exc).__name__}: {exc}"[:120])
        edb.save()
        report["removed"] = removed
        report["remove_failed"] = failed

        st = edb.stackup
        report["signal_layers_after"] = list(st.signal_layers.keys())
        report["dielectric_layers_after"] = list(st.dielectric_layers.keys())
        report["vias_after"] = len(list(edb.padstacks.instances))
        report["primitives_after"] = len(list(edb.modeler.primitives))
        report["ports_after"] = list(edb.ports.keys())
        report["stackup_after"] = [
            {"name": n, "type": str(getattr(l, "type", "")),
             "material": getattr(l, "material", None),
             "thickness": getattr(l, "thickness", None)}
            for n, l in st.all_layers.items() if n not in NON_STACKUP]
    finally:
        edb.close()

    ok = (len(report["signal_layers_after"]) == 2
          and len(report["dielectric_layers_after"]) >= 1
          and not report["remove_failed"])
    report["verdict"] = "PASS" if ok else "FAIL"
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if ok else 4


if __name__ == "__main__":
    raise SystemExit(main())
