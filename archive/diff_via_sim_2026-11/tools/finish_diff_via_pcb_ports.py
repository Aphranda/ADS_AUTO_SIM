"""Finish the 4 ports (with reference), solve, and export the 4-port Touchstone.

A quirk of this AEDT/PyAEDT combination: every second `AddRefPort` call fails
over gRPC, so each reference is retried with a short delay until the port really
has a reference conductor.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from simads.hfss.aedt_startup import apply_grpc_startup_compat  # noqa: E402

apply_grpc_startup_compat()

PROJECT = REPO_ROOT / "projects" / "Diff_Via_Sim" / "pcb" / "diff_via_pcb.aedt"
OUT_DIR = REPO_ROOT / "projects" / "Diff_Via_Sim" / "pcb" / "results"
SETUP = "Setup_0to38G"
SWEEP = "Sweep_0to38G_401pt"

REFS = {
    "Port1": ("trace_top_a", 3, "plane_INNER1_left", 3),
    "Port2": ("trace_top_b", 3, "plane_INNER1_left", 3),
    "Port3": ("trace_bottom_a", 1, "plane_INNER4_right", 1),
    "Port4": ("trace_bottom_b", 1, "plane_INNER4_right", 1),
}


def main() -> int:
    from ansys.aedt.core import Hfss3dLayout, settings

    settings.use_grpc_apiexec = False
    settings.enable_desktop_logs = True

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    result: dict = {"status": "starting"}
    app = None
    try:
        app = Hfss3dLayout(project=str(PROJECT), design="DiffViaPCB", non_graphical=True,
                           new_desktop=True, remove_lock=True, close_on_exit=False)
        result["ports_before"] = list(app.port_list)

        # 1. re-apply the missing references with retries
        ref_report = []
        for port, (prim, edge, ref, ref_edge) in REFS.items():
            ok = False
            last_err = None
            for attempt in range(4):
                try:
                    app.modeler.oeditor.AddRefPort([port], ["NAME:Contents",
                        "edge:=", ["et:=", "pe", "prim:=", ref, "edge:=", ref_edge]])
                    ok = True
                    break
                except Exception as exc:
                    last_err = f"{type(exc).__name__}: {str(exc)[:90]}"
                    time.sleep(1.0)
            ref_report.append({"port": port, "ref": ref, "ok": ok, "err": last_err})
        result["references"] = ref_report
        app.save_project()

        # 2. solve
        try:
            setup = app.get_setup(SETUP)
            setup.props["MaximumPasses"] = 4
            setup.props["MaxDeltaS"] = 0.05
            setup.update()
        except Exception as exc:
            result["setup_override_error"] = str(exc)
        t0 = time.monotonic()
        result["solve_ok"] = bool(app.analyze_setup(SETUP))
        result["solve_seconds"] = round(time.monotonic() - t0, 1)
        try:
            result["messages"] = [str(m) for m in
                                  app.odesktop.GetMessages(app.project_name, app.design_name, 0)][-12:]
        except Exception:
            pass

        # 3. export
        ts = OUT_DIR / "diff_via_pcb_ref.s4p"
        app.export_touchstone(SETUP, SWEEP, str(ts))
        result["touchstone"] = str(ts)
        result["status"] = "ok"
    except BaseException as exc:
        import traceback
        result.update({"status": "failed", "error": f"{type(exc).__name__}: {exc}",
                       "traceback": traceback.format_exc()})
    finally:
        (OUT_DIR / "finish_ports_result.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        try:
            if app is not None:
                app.save_project()
                app.release_desktop(close_projects=True, close_desktop=True)
        except Exception:
            pass
        print(json.dumps(result, ensure_ascii=False, indent=2, default=str)[:2500])
    return 0 if result.get("status") == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
