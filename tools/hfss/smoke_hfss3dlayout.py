#!/usr/bin/env python3
"""Smoke gate for the HFSS 3D Layout toolchain (interface-contract test).

A 10 mm CPWG is built, ported, solved and exported through
``simads.hfss.layout_ops``; every step is asserted and reported separately, so a
broken API shows up here in ~2 minutes instead of inside a modelling session.

Exit: 0 all steps pass, 3 pyaedt/AEDT unavailable, 4 a step failed.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
MIL = 0.0254
REQUIRED_LAYERS = ["L2_GND", "PP_L1_L2", "TOP"]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--length", type=float, default=10.0)
    ap.add_argument("--w-mil", type=float, default=10.0)
    ap.add_argument("--g-mil", type=float, default=10.0)
    ap.add_argument("--fghz", type=float, default=5.0)
    ap.add_argument("--points", type=int, default=11)
    ap.add_argument("--version", default="2026.1")
    ap.add_argument("--out", type=Path, default=REPO / "projects/dsp_cpwg_baseline/runs/smoke.json")
    args = ap.parse_args(argv)

    steps: list[dict] = []
    payload: dict = {"schema_version": "0.3.0", "kind": "smoke_hfss3dlayout",
                     "started_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}

    def step(name: str, ok: bool, detail: str = "") -> None:
        steps.append({"step": name, "ok": bool(ok), "detail": str(detail)[:300]})

    try:
        from ansys.aedt.core import __version__ as pyaedt_version
        from simads.hfss import layout_ops
    except Exception as exc:
        step("import pyaedt", False, f"{type(exc).__name__}: {exc}")
        payload.update({"steps": steps, "verdict": "UNAVAILABLE", "tool": {"pyaedt": None}})
        _write(args.out, payload)
        print("FAIL  import pyaedt  (run with PYTHONPATH=<repo>\\.deps;<repo>\\src)")
        return 3

    payload["tool"] = {"aedt": args.version, "pyaedt": pyaedt_version,
                       "python": sys.version.split()[0]}

    w, g, L = args.w_mil * MIL, args.g_mil * MIL, args.length
    y_half = w / 2 + g + 1.0
    smoke_dir = REPO / ".simads" / "aedt_smoke"
    smoke_dir.mkdir(parents=True, exist_ok=True)
    project = smoke_dir / f"smoke_{int(time.time())}.aedt"

    try:
        with layout_ops.open_layout(project, "SMOKE", version=args.version) as app:
            step("start aedt", True, args.version)

            try:
                sid = layout_ops.apply_stackup(app, REPO / "config/stackups/TU933P_2L_TOP.json")
                names = layout_ops.layer_names(app)
                missing = [x for x in REQUIRED_LAYERS if x not in names]
                step("stackup", not missing, f"id={sid} missing={missing}")
            except Exception as exc:
                step("stackup", False, f"{type(exc).__name__}: {exc}")

            try:
                layout_ops.draw_ground(app, "gnd", "GND", "L2_GND", -y_half, y_half, L)
                layout_ops.draw_trace(app, "line", "SIG", "TOP", 0.0, w, L)
                step("geometry", True, "gnd(L2) + line(TOP)")
            except Exception as exc:
                step("geometry", False, f"{type(exc).__name__}: {exc}")

            try:
                made = layout_ops.add_pin_ports(app, [("P0", 0.0, 0.0), ("P1", L, 0.0)],
                                                top="TOP", bottom="L2_GND")
                ports = list(app.port_list)
                step("ports", len([m for m in made if m["ok"]]) == 2 and len(ports) == 2, f"{ports}")
            except Exception as exc:
                step("ports", False, f"{type(exc).__name__}: {exc}")

            try:
                layout_ops.add_setup_sweep(app, "SMOKE", args.fghz, args.points)
                step("setup+sweep", True, "SMOKE / SwSMOKE")
            except Exception as exc:
                step("setup+sweep", False, f"{type(exc).__name__}: {exc}")

            try:
                result = layout_ops.solve(app, "SMOKE")
                step("solve", result["analyze"] and not result["suspect_short"],
                     f"{result['solve_s']} s")
            except Exception as exc:
                step("solve", False, f"{type(exc).__name__}: {exc}")

            try:
                s2p = REPO / "projects/dsp_cpwg_baseline/results" / "smoke.s2p"
                exported = layout_ops.export(app, "SMOKE", "SwSMOKE", s2p)
                step("export touchstone", exported["exists"] and exported["size"] > 0,
                     f"{exported['path']} ({exported['size']} B)")
            except Exception as exc:
                step("export touchstone", False, f"{type(exc).__name__}: {exc}")

            try:
                app.save_project()
                payload["project"] = str(project)
            except Exception as exc:
                step("save project", False, f"{type(exc).__name__}: {exc}")
    except BaseException as exc:
        import traceback
        step("session", False, f"{type(exc).__name__}: {exc}")
        payload["traceback"] = traceback.format_exc()

    blocking = [s for s in steps if not s["ok"]]
    payload.update({"steps": steps, "verdict": "PASS" if not blocking else "FAIL",
                    "blocking_failures": [s["step"] for s in blocking],
                    "finished_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")})
    _write(args.out, payload)
    for s in steps:
        print(f"{'OK  ' if s['ok'] else 'FAIL'}  {s['step']:18} {s['detail']}")
    print(f"verdict: {payload['verdict']}  -> {args.out}")
    return 0 if not blocking else 4


def _write(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
