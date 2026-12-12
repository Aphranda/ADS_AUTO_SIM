#!/usr/bin/env python3
"""W11: golden lane solve pipeline (cutout EDB -> ports -> validate -> solve -> s4p).

This encapsulates the path proven in the solve goal:
  * EDB ports created with an explicit reference polygon (AEDT-side ports had no
    reference and failed mesh collection),
  * a small cutout EDB so the solve is tractable,
  * ValidateCircuit() == 1 and zero [error] as the gate,
  * Touchstone export + evidence JSON.

Usage:
    python tools/workflows/golden_solve.py --lane TX1 \
        --nets "D1_TX1_IN-,D1_TX1_IN+" --ref-net GND --fmax 5 --points 3
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
AEDB_SRC = Path(r"D:\Work\DSP\Data\800G_87803_1291434\800G_87803_1291434-24.1.aedb")
RUN = REPO / "projects/dsp_cpwg_baseline/runs/golden_solve.json"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--lane", default="TX1")
    ap.add_argument("--nets", default="D1_TX1_IN-,D1_TX1_IN+")
    ap.add_argument("--ref-net", default="GND")
    ap.add_argument("--ref-layer", default="L3_GND")
    ap.add_argument("--fmax", type=float, default=5.0)
    ap.add_argument("--points", type=int, default=3)
    ap.add_argument("--delta-s", type=float, default=0.01)
    ap.add_argument("--extent-type", default="BoundingBox")
    ap.add_argument("--expansion", type=float, default=0.002)
    ap.add_argument("--out", type=Path, default=RUN)
    args = ap.parse_args(argv)

    from ansys.aedt.core import Edb, Hfss3dLayout, settings
    from simads.hfss import layout_ops

    settings.use_grpc_api = False
    nets = [n.strip() for n in args.nets.split(",") if n.strip()]
    work = REPO / f"projects/dsp_cpwg_baseline/golden/solve/{args.lane}"
    s4p = REPO / f"projects/dsp_cpwg_baseline/results/golden_{args.lane}.s4p"
    steps: list[dict] = []
    t0 = time.time()
    work.mkdir(parents=True, exist_ok=True)

    # 1. cutout straight from the read-only board EDB
    cut = work / f"{args.lane}.aedb"
    if cut.exists():
        shutil.rmtree(cut, ignore_errors=True)
    e = Edb(str(AEDB_SRC), version="2026.1", isreadonly=True)
    try:
        e.cutout(signal_nets=nets, reference_nets=[args.ref_net], extent_type=args.extent_type,
                 expansion_size=args.expansion, output_aedb_path=cut, open_cutout_at_end=False)
        steps.append({"stage": "cutout", "ok": cut.exists()})
    finally:
        e.close()

    # 2. ports with explicit reference polygon
    e = Edb(str(cut), version="2026.1", isreadonly=False)
    made = []
    try:
        prims = list(e.modeler.primitives)
        by_net: dict[str, list] = {}
        for p in prims:
            by_net.setdefault(str(getattr(p, "net_name", "")), []).append(p)
        gnds = [p for p in prims
                if str(getattr(p, "layer_name", "")) == args.ref_layer
                and str(getattr(p, "net_name", "")) == args.ref_net]
        steps.append({"stage": "cutout_inventory", "primitives": len(prims), "ref_polys": len(gnds)})
        for net in nets:
            items = by_net.get(net) or []
            if not items or not gnds:
                continue
            sig = items[0]
            pts = [(float(q[0]), float(q[1])) for q in sig.polygon_data.points
                   if math.isfinite(float(q[0])) and abs(float(q[1])) < 1e6]
            gpts = [(float(q[0]), float(q[1])) for q in gnds[0].polygon_data.points
                    if math.isfinite(float(q[0])) and abs(float(q[1])) < 1e6]
            name = "P_plus" if net.endswith("+") else "P_minus"
            ok = e.excitation_manager.create_edge_port_on_polygon(
                polygon=sig, reference_polygon=gnds[0],
                terminal_point=list(pts[0]), reference_point=list(gpts[0]),
                port_name=name, port_impedance=50.0, force_circuit_port=False)
            made.append({"net": net, "port": name, "created": bool(ok)})
        e.save()
        steps.append({"stage": "ports", "ports": list(e.ports), "detail": made})
    finally:
        e.close()

    # 3. validate + solve + export in AEDT
    app = Hfss3dLayout(project=str(cut), version="2026.1", non_graphical=True,
                       new_desktop=True, close_on_exit=True)
    try:
        for extra in ("P_+", "P_-"):
            if extra in app.port_list:
                app.delete_port(extra)
        app.save_project()
        vc = app.odesign.ValidateCircuit()
        msgs = app.odesktop.GetMessages(app.project_name, app.design_name, 0)
        errs = [m for m in msgs if "[error]" in m.lower()]
        steps.append({"stage": "validate", "ValidateCircuit": vc, "errors": len(errs),
                      "messages": [m[:160] for m in errs[:5]]})
        if vc == 1 and not errs:
            layout_ops.add_setup_sweep(app, "GOLD", fmax_ghz=args.fmax,
                                       points=args.points, delta_s=args.delta_s)
            ok = app.analyze_setup("GOLD")
            steps.append({"stage": "solve", "analyze": bool(ok)})
            try:
                layout_ops.export(app, "GOLD", "SwGOLD", str(s4p))
                steps.append({"stage": "export", "s4p": str(s4p), "exists": s4p.exists(),
                              "bytes": s4p.stat().st_size if s4p.exists() else 0})
            except Exception as exc:
                steps.append({"stage": "export", "error": f"{type(exc).__name__}: {exc}"[:200]})
    finally:
        try:
            app.release_desktop(True, True)
        except Exception:
            pass

    verdict = "PASS" if s4p.exists() and s4p.stat().st_size > 0 else "FAIL"
    payload = {"schema_version": "0.1.0", "kind": "golden_solve", "lane": args.lane,
               "verdict": verdict, "wall_s": round(time.time() - t0, 1),
               "s4p": str(s4p), "steps": steps}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"verdict: {verdict}  -> {args.out}")
    return 0 if verdict == "PASS" else 4


if __name__ == "__main__":
    sys.exit(main())
