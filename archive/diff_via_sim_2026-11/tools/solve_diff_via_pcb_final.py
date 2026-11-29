"""Reopen the PCB design, verify the EDB-created ports, solve and export s4p."""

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
TARGET_PORTS = {"P1a", "P1b", "P2a", "P2b"}


def main() -> int:
    from ansys.aedt.core import Hfss3dLayout, settings

    settings.use_grpc_apiexec = False
    settings.enable_desktop_logs = True

    result: dict = {"status": "starting"}
    app = None
    try:
        app = Hfss3dLayout(project=str(PROJECT), design="DiffViaPCB", non_graphical=True,
                           new_desktop=True, remove_lock=True, close_on_exit=False)
        ports = list(app.port_list)
        result["ports"] = ports
        if set(ports) != TARGET_PORTS:
            result.update({"status": "ports_missing", "expected": sorted(TARGET_PORTS)})
            return 1

        try:
            setup = app.get_setup(SETUP)
            setup.props["MaximumPasses"] = 3
            setup.props["MaxDeltaS"] = 0.05
            setup.update()
        except Exception as exc:
            result["setup_error"] = str(exc)

        t0 = time.monotonic()
        result["solve_ok"] = bool(app.analyze_setup(SETUP))
        result["solve_seconds"] = round(time.monotonic() - t0, 1)

        ts = OUT_DIR / "diff_via_pcb_final.s4p"
        app.export_touchstone(SETUP, SWEEP, str(ts))
        result["touchstone"] = str(ts)
        result["status"] = "ok"
    except BaseException as exc:
        import traceback
        result.update({"status": "failed", "error": f"{type(exc).__name__}: {exc}",
                       "traceback": traceback.format_exc()})
    finally:
        (OUT_DIR / "solve_final_result.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        try:
            if app is not None:
                app.save_project()
                app.release_desktop(close_projects=True, close_desktop=True)
        except Exception:
            pass
        print(json.dumps(result, ensure_ascii=False, indent=2, default=str)[:2000])
    return 0 if result.get("status") == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
