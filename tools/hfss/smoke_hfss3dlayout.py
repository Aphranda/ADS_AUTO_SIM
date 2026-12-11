#!/usr/bin/env python3
"""Smoke test for the HFSS 3D Layout toolchain (interface-contract gate).

Creates a 10 mm CPWG on the TU-933+ L1/L2 stackup, adds two edge ports, solves
and exports a Touchstone. Every step is asserted; a failure stops only that
step so the report still shows how far the toolchain gets.

The AEDT session is opened through ``simads.hfss.session`` (lock + reaper), as
required by docs/TOOL_REGISTRY.md §4 and docs/diff_cpwg/03_M1_ENV_GATE.md F6.

Exit: 0 all required steps pass, 3 pyaedt/AEDT unavailable, 4 a step failed.
Known-fail: the Touchstone export is recorded but does not fail the gate until
the pyaedt 1.10 export path is fixed (see 03_M1 F7).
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
    ap.add_argument("--version", default="2026.1")
    ap.add_argument("--out", type=Path, default=REPO / "projects/dsp_cpwg_baseline/runs/smoke.json")
    args = ap.parse_args(argv)

    steps: list[dict] = []
    payload: dict = {"schema_version": "0.1.0", "kind": "smoke_hfss3dlayout",
                     "started_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}

    def step(name: str, ok: bool, detail: str = "", known_fail: bool = False) -> None:
        steps.append({"step": name, "ok": bool(ok), "detail": str(detail)[:200],
                      "known_fail": bool(known_fail)})

    try:
        from ansys.aedt.core import Hfss3dLayout, __version__ as pyaedt_version
    except Exception as exc:
        step("import pyaedt", False, f"{type(exc).__name__}: {exc}")
        payload.update({"steps": steps, "verdict": "UNAVAILABLE", "tool": {"pyaedt": None}})
        _write(args.out, payload)
        print("FAIL  import pyaedt  (run with PYTHONPATH=<repo>\\.deps)")
        return 3

    payload["tool"] = {"aedt": args.version, "pyaedt": pyaedt_version,
                       "python": sys.version.split()[0]}

    from simads.hfss.aedt_startup import OperationLifecycle
    from simads.hfss.session import Hfss3dLayoutSessionConfig, open_hfss3dlayout_session

    smoke_dir = REPO / ".simads" / "aedt_smoke"
    smoke_dir.mkdir(parents=True, exist_ok=True)
    project = smoke_dir / f"smoke_{int(time.time())}.aedt"
    lifecycle = OperationLifecycle("smoke_hfss3dlayout", output=smoke_dir / "smoke.events.jsonl")

    cfg_session = Hfss3dLayoutSessionConfig(
        label="smoke_hfss3dlayout", project=None, design="SMOKE", version=args.version,
        non_graphical=True, new_desktop=True, close_on_exit=False, wait_ready=False,
    )

    try:
        with open_hfss3dlayout_session(cfg_session, lifecycle) as session:
            app = session.app
            step("start aedt", True, getattr(app, "aedt_version_id", args.version))

            from simads.config.stackups import load_stackup_config
            from simads.hfss.stackup import ensure_stackup_materials, reset_stackup_from_config

            try:
                cfg = load_stackup_config(REPO / "config/stackups/TU933P_2L_TOP.json")
                ensure_stackup_materials(app, cfg)
                reset_stackup_from_config(app, cfg)
                raw = app.modeler.layers.layers
                seq = raw.values() if hasattr(raw, "values") else raw
                names = sorted(getattr(x, "name", str(x)) for x in seq)
                missing = [x for x in REQUIRED_LAYERS if x not in names]
                step("stackup", not missing, f"missing={missing} have={names}")
                signal_layer = cfg.geometry.signal_layer
            except Exception as exc:
                step("stackup", False, f"{type(exc).__name__}: {exc}")
                signal_layer = "TOP"

            try:
                w, g, L = args.w_mil * MIL, args.g_mil * MIL, args.length
                Y = w / 2 + g + 1.0
                m = app.modeler
                rect_gnd = m.create_rectangle(signal_layer, ["0mm", f"{-Y}mm"], [f"{L}mm", f"{2*Y}mm"],
                                              name="gnd", net="GND")
                rect_sig = m.create_rectangle(signal_layer, ["0mm", f"{-w/2}mm"], [f"{L}mm", f"{w}mm"],
                                              name="line", net="SIG")
                step("geometry", bool(rect_gnd) and bool(rect_sig), "gnd + line")
            except Exception as exc:
                step("geometry", False, f"{type(exc).__name__}: {exc}")

            try:
                before = set(app.port_list)
                for edge in (1, 2, 3, 4):
                    if len(app.port_list) - len(before) >= 2:
                        break
                    try:
                        app.create_edge_port(assignment="line", edge_number=edge, is_wave_port=True)
                    except Exception:
                        continue
                ports = list(app.port_list)
                step("ports", len(ports) == 2, f"{ports}")
            except Exception as exc:
                step("ports", False, f"{type(exc).__name__}: {exc}")

            try:
                setup = app.create_setup("SMOKE")
                setup.props["Frequency"] = f"{args.fghz}GHz"
                sweep = app.create_linear_count_sweep(setup="SMOKE", unit="GHz", start_frequency=0.05,
                                                      stop_frequency=args.fghz, num_of_freq_points=11,
                                                      name="SwSmoke", sweep_type="Interpolating")
                step("setup+sweep", bool(setup) and bool(sweep), "SMOKE / SwSmoke")
            except Exception as exc:
                step("setup+sweep", False, f"{type(exc).__name__}: {exc}")

            try:
                t0 = time.time()
                ok = bool(app.analyze("SMOKE"))
                step("solve", ok, f"{round(time.time() - t0, 1)} s")
            except Exception as exc:
                step("solve", False, f"{type(exc).__name__}: {exc}")

            try:
                s2p = REPO / "projects/dsp_cpwg_baseline/results" / "smoke.s2p"
                s2p.parent.mkdir(parents=True, exist_ok=True)
                exported = app.export_touchstone(setup="SMOKE", sweep="SwSmoke", output_file=str(s2p))
                ok = bool(exported) and s2p.exists()
                step("export touchstone", ok, str(exported), known_fail=True)
            except Exception as exc:
                step("export touchstone", False, f"{type(exc).__name__}: {exc}", known_fail=True)

            try:
                app.save_project()
                payload["project"] = str(project)
            except Exception as exc:
                step("save project", False, f"{type(exc).__name__}: {exc}")
    except BaseException as exc:
        import traceback
        step("session", False, f"{type(exc).__name__}: {exc}")
        payload["traceback"] = traceback.format_exc()
    finally:
        try:
            payload["lifecycle"] = lifecycle.finish(status="ok")["status"]
        except Exception:
            pass

    blocking = [s for s in steps if not s["ok"] and not s["known_fail"]]
    payload.update({
        "steps": steps,
        "verdict": "PASS" if not blocking else "FAIL",
        "blocking_failures": [s["step"] for s in blocking],
        "known_failures": [s["step"] for s in steps if not s["ok"] and s["known_fail"]],
        "finished_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    })
    _write(args.out, payload)
    for s in steps:
        flag = "OK  " if s["ok"] else ("KNOWN" if s["known_fail"] else "FAIL ")
        print(f"{flag}  {s['step']:18} {s['detail']}")
    print(f"verdict: {payload['verdict']}  -> {args.out}")
    return 0 if not blocking else 4


def _write(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
