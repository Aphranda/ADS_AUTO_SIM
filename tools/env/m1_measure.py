#!/usr/bin/env python3
"""M1 measure: import the TLF50-001 simulation model into HFSS and measure it.

Requires pyaedt >= 1.8 (AEDT 2026.1). Run through the project environment:

    set PYTHONPATH=<repo>\\.deps
    python tools\\env\\m1_measure.py --out projects\\diff_cpwg_tlf50\\evidence\\M1\\receipt_m1.json

Exit codes: 0 pass, 3 pyaedt/AEDT unavailable, 4 measurement outside tolerance.
"""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CONNECTOR = REPO / "config/connectors/TLF50-001.json"
EVIDENCE = REPO / "projects/diff_cpwg_tlf50/evidence/M1"
STEP = (REPO.parent / "TLF50-001/TLF50-001/TLF50-001 Simulation Model/"
        "TLF50-001 Simulation Model.stp")
PROJECT = REPO / "projects/diff_cpwg_tlf50/baseline/M1_TLF50.aedt"
TOL = {"body_od": 0.06, "overall_length": 0.12}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(EVIDENCE / "receipt_m1.json"))
    ap.add_argument("--version", default=os.environ.get("HFSS_AEDT_VERSION", "2026.1"))
    ap.add_argument("--rehearse", action="store_true")
    args = ap.parse_args()

    profile = json.loads(CONNECTOR.read_text(encoding="utf-8"))["dimensions_mm"]
    expected = {"body_od": profile["body_od"]["mm"],
                "overall_length": profile["overall_length"]["mm"]}
    print("STEP     :", STEP)
    print("expected :", expected)
    if args.rehearse:
        print("rehearsal only - no AEDT started")
        return 0
    if not STEP.is_file():
        print("missing STEP:", STEP)
        return 3

    os.environ.setdefault("ANSYSEM_ROOT261", r"D:\Hardware\ANSYS\ANSYS Inc\v261\AnsysEM")
    try:
        from ansys.aedt.core import Hfss
    except Exception as exc:
        print(f"pyaedt unavailable: {exc.__class__.__name__}: {exc}")
        return 3

    EVIDENCE.mkdir(parents=True, exist_ok=True)
    PROJECT.parent.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    try:
        hfss = Hfss(project=str(PROJECT), design="M1_IMPORT", solution_type="Terminal",
                    version=args.version, non_graphical=True, new_desktop=True,
                    close_on_exit=False)
    except Exception as exc:
        print(f"AEDT start failed: {exc.__class__.__name__}: {exc}")
        return 3

    hfss.modeler.import_3d_cad(str(STEP))
    solids = {}
    for name in list(hfss.modeler.object_names):
        bb = hfss.modeler[name].bounding_box
        solids[name] = [round(bb[3] - bb[0], 3), round(bb[4] - bb[1], 3), round(bb[5] - bb[2], 3)]

    best, best_err = None, 1e9
    for name, sp in solids.items():
        s = sorted(sp, reverse=True)
        err = abs(s[1] - expected["body_od"]) + abs(s[0] - expected["overall_length"])
        if err < best_err:
            best, best_err = (name, s), err

    checks = []
    if best:
        name, s = best
        checks = [
            {"item": "body_od", "solid": name, "measured": s[1],
             "expected": expected["body_od"], "tol": TOL["body_od"],
             "ok": abs(s[1] - expected["body_od"]) <= TOL["body_od"]},
            {"item": "overall_length", "solid": name, "measured": s[0],
             "expected": expected["overall_length"], "tol": TOL["overall_length"],
             "ok": abs(s[0] - expected["overall_length"]) <= TOL["overall_length"]},
        ]

    png = EVIDENCE / "m1_model.png"
    try:
        hfss.post.export_model_picture(file_name=str(png))
        picture = str(png)
    except Exception as exc:
        picture = f"export failed: {exc.__class__.__name__}"
    hfss.save_project()

    receipt = {
        "schema_version": "0.1.0",
        "gate": "M1",
        "run_id": time.strftime("m1_%Y%m%d_%H%M%S"),
        "tool": {"name": "ansysedt", "version": getattr(hfss, "aedt_version_id", args.version),
                 "driver": "pyaedt"},
        "inputs": {"step": str(STEP)},
        "objects": solids,
        "checks": checks,
        "picture": picture,
        "project": str(PROJECT),
        "wall_s": round(time.time() - t0, 1),
    }
    receipt["verdict"] = "PASS" if checks and all(c["ok"] for c in checks) else "FAIL"
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")

    print("-" * 72)
    for c in checks:
        print(f"{c['item']:16} measured {c['measured']:8.3f} expected {c['expected']:8.3f} "
              f"tol {c['tol']:5.2f} {'OK' if c['ok'] else 'FAIL'}")
    print(f"verdict: {receipt['verdict']}  ({receipt['wall_s']} s)  receipt: {out}")
    return 0 if receipt["verdict"] == "PASS" else 4


if __name__ == "__main__":
    raise SystemExit(main())
