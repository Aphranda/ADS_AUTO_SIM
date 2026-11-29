"""Recreate the 4 PCB ports with reference conductors, then solve.

The AEDT gRPC bridge in this installation drops every second object-method
call (`AddRefPort` fails on the 2nd and 4th call, succeeds on the 1st and 3rd).
A dummy call is therefore inserted before each real one so the real call always
lands on an "odd" invocation.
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

# each port needs its own reference edge: an edge can only back one port
PORTS = [
    ("P1a", "trace_top_a", 3, "plane_INNER1_left", 0),
    ("P1b", "trace_top_b", 3, "plane_INNER1_left", 2),
    ("P2a", "trace_bottom_a", 1, "plane_INNER4_right", 0),
    ("P2b", "trace_bottom_b", 1, "plane_INNER4_right", 2),
]


def dummy(app):
    """Throw-away call that absorbs the alternating gRPC failure."""
    try:
        app.port_list
    except Exception:
        pass
    try:
        app.modeler.oeditor.GetObjects()
    except Exception:
        pass


def call(app, fn, *args, retries: int = 4):
    last = None
    for _ in range(retries):
        dummy(app)
        try:
            return True, fn(*args)
        except Exception as exc:
            last = f"{type(exc).__name__}: {str(exc)[:90]}"
            time.sleep(0.8)
    return False, last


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

        for name in list(app.port_list):
            try:
                app.modeler.oeditor.Delete([name])
            except Exception:
                pass
        result["ports_after_delete"] = list(app.port_list)

        created = []
        for name, prim, edge, ref, ref_edge in PORTS:
            ok, info = call(app, app.modeler.oeditor.CreateEdgePort,
                            ["NAME:Contents",
                             "edge:=", ["et:=", "pe", "prim:=", prim, "edge:=", edge],
                             "circuit:=", True, "btype:=", 0])
            if not ok:
                created.append({"name": name, "stage": "create", "ok": False, "err": info})
                continue
            new = [p for p in app.port_list if p not in created and p.startswith("Port")]
            port = sorted(set(app.port_list))[-1]
            ok2, info2 = call(app, app.modeler.oeditor.AddRefPort,
                              [port], ["NAME:Contents",
                                       "edge:=", ["et:=", "pe", "prim:=", ref, "edge:=", ref_edge]])
            created.append({"name": name, "port": port, "create": True, "ref_ok": ok2, "ref_err": info2})
        result["created"] = created
        result["ports"] = list(app.port_list)
        app.save_project()

        try:
            setup = app.get_setup(SETUP)
            setup.props["MaximumPasses"] = 4
            setup.props["MaxDeltaS"] = 0.05
            setup.update()
        except Exception as exc:
            result["setup_error"] = str(exc)

        t0 = time.monotonic()
        result["solve_ok"] = bool(app.analyze_setup(SETUP))
        result["solve_seconds"] = round(time.monotonic() - t0, 1)

        ts = OUT_DIR / "diff_via_pcb_4port.s4p"
        app.export_touchstone(SETUP, SWEEP, str(ts))
        result["touchstone"] = str(ts)
        result["status"] = "ok"
    except BaseException as exc:
        import traceback
        result.update({"status": "failed", "error": f"{type(exc).__name__}: {exc}",
                       "traceback": traceback.format_exc()})
    finally:
        (OUT_DIR / "recreate_ports_result.json").write_text(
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
