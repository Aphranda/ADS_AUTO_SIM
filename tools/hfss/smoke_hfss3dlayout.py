#!/usr/bin/env python3
"""Smoke test for the HFSS 3D Layout toolchain (2 minutes, no project rebuild).

This is the interface-contract test for every HFSS script in this repo. It
creates a 10 mm CPWG on the TU-933+ L1/L2 stackup, adds two edge ports, solves
one frequency point and exports a Touchstone. Any API change in pyaedt/AEDT
turns this red before it can waste a modelling session.

Run:
    set PYTHONPATH=<repo>\\.deps
    python tools/hfss/smoke_hfss3dlayout.py

Exit: 0 all steps pass, 3 AEDT/pyaedt unavailable, 4 a step failed.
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


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--length", type=float, default=10.0)
    ap.add_argument("--w-mil", type=float, default=10.0)
    ap.add_argument("--g-mil", type=float, default=10.0)
    ap.add_argument("--fghz", type=float, default=5.0)
    ap.add_argument("--version", default="2026.1")
    ap.add_argument("--out", type=Path, default=REPO / "projects/dsp_cpwg_baseline/runs/smoke.json")
    args = ap.parse_args(argv)

    steps: list[dict] = []

    def step(name: str, ok: bool, detail: str = "") -> bool:
        steps.append({"step": name, "ok": bool(ok), "detail": str(detail)[:200]})
        return bool(ok)

    payload = {"schema_version": "0.1.0", "kind": "smoke_hfss3dlayout", "version": args.version}
    try:
        from ansys.aedt.core import Hfss3dLayout
    except Exception as exc:
        step("import pyaedt", False, f"{type(exc).__name__}: {exc}")
        payload.update({"steps": steps, "verdict": "UNAVAILABLE"})
        _write(args.out, payload)
        return 3

    app = None
    try:
        proj = REPO / "projects/dsp_cpwg_baseline/baseline" / f"smoke_{int(time.time())}.aedt"
        app = Hfss3dLayout(project=str(proj), design="SMOKE", version=args.version,
                           non_graphical=True, new_desktop=True, close_on_exit=False)
        step("start aedt", True, getattr(app, "aedt_version_id", "?"))

        from simads.config.stackups import load_stackup_config
        from simads.hfss.stackup import ensure_stackup_materials, reset_stackup_from_config

        cfg = load_stackup_config(REPO / "config/stackups/TU933P_2L_TOP.json")
        ensure_stackup_materials(app, cfg)
        reset_stackup_from_config(app, cfg)
        step("stackup", True, cfg.stackup_id)

        w, g, L = args.w_mil * MIL, args.g_mil * MIL, args.length
        Y = w / 2 + g + 1.0
        m = app.modeler
        m.create_rectangle("TOP", ["0mm", f"{-Y}mm"], [f"{L}mm", f"{2*Y}mm"], name="gnd", net="GND")
        m.create_rectangle("TOP", ["0mm", f"{-w/2}mm"], [f"{L}mm", f"{w}mm"], name="line", net="SIG")
        step("geometry", len(app.modeler.oeditor.GetTopLevelElementNames()) > 0, "gnd + line")

        before = set(app.port_list)
        for edge in (1, 2, 3, 4):
            if len(app.port_list) - len(before) >= 2:
                break
            try:
                app.create_edge_port(assignment="line", edge_number=edge, is_wave_port=True)
            except Exception:
                continue
        ports = list(app.port_list)
        step("ports", len(ports) >= 2, f"{ports}")

        setup = app.create_setup("SMOKE")
        setup.props["Frequency"] = f"{args.fghz}GHz"
        sweep = app.create_linear_count_sweep(setup="SMOKE", unit="GHz", start_frequency=0.05,
                                              stop_frequency=args.fghz, num_of_freq_points=11,
                                              name="SwSmoke", sweep_type="Interpolating")
        step("setup+sweep", bool(setup) and bool(sweep), "SMOKE / SwSmoke")

        t0 = time.time()
        ok = bool(app.analyze("SMOKE"))
        step("solve", ok, f"{round(time.time() - t0, 1)} s")

        s2p = REPO / "projects/dsp_cpwg_baseline/results" / "smoke.s2p"
        s2p.parent.mkdir(parents=True, exist_ok=True)
        exported = app.export_touchstone(setup="SMOKE", sweep="SwSmoke", output_file=str(s2p))
        step("export touchstone", bool(exported) and s2p.exists(), str(exported))

        app.save_project()
        payload["project"] = str(proj)
    except BaseException as exc:
        import traceback
        step("unhandled", False, f"{type(exc).__name__}: {exc}")
        payload["traceback"] = traceback.format_exc()
    finally:
        if app is not None:
            try:
                app.release_desktop(True, True)
            except Exception:
                pass

    failed = [s for s in steps if not s["ok"]]
    payload.update({"steps": steps, "verdict": "PASS" if not failed else "FAIL",
                    "failed_steps": [s["step"] for s in failed]})
    _write(args.out, payload)
    for s in steps:
        print(f"{'OK ' if s['ok'] else 'FAIL'}  {s['step']:18} {s['detail']}")
    print(f"verdict: {payload['verdict']}  -> {args.out}")
    return 0 if not failed else 4


def _write(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
