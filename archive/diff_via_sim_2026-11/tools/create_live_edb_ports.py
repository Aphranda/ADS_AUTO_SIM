"""Create the 4 microstrip ports through the LIVE EDB of the open 3D Layout design.

Editing the ``.aedb`` on disk while the project is closed does not survive the
next AEDT open (the design reloads its cached layout), so the ports are created
through ``app.modeler.edb`` while the design is open and then the *project* is
saved.

Vertical ports: trace polygon + reference layer (INNER1 / INNER4), which is the
microstrip launch used by the repo's filter flow.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from simads.hfss.aedt_startup import apply_grpc_startup_compat  # noqa: E402
from simads.hfss.ports import find_edb_primitive_by_shape  # noqa: E402

apply_grpc_startup_compat()

PROJECT = REPO_ROOT / "projects" / "Diff_Via_Sim" / "pcb" / "diff_via_pcb.aedt"
OUT = REPO_ROOT / "projects" / "Diff_Via_Sim" / "pcb" / "results" / "live_edb_ports.json"

PITCH = 0.7569e-3
W = 0.25619e-3

PORTS = [
    ("P1a", "trace_top_a", 0.0, -PITCH / 2, "INNER1"),
    ("P1b", "trace_top_b", 0.0, PITCH / 2, "INNER1"),
    ("P2a", "trace_bottom_a", 60.0e-3, -PITCH / 2, "INNER4"),
    ("P2b", "trace_bottom_b", 60.0e-3, PITCH / 2, "INNER4"),
]


def main() -> int:
    from ansys.aedt.core import Hfss3dLayout, settings

    settings.use_grpc_apiexec = False
    settings.enable_desktop_logs = True

    result: dict = {"status": "starting"}
    app = None
    try:
        app = Hfss3dLayout(project=str(PROJECT), design="DiffViaPCB", non_graphical=True,
                           new_desktop=True, remove_lock=True, close_on_exit=False)
        result["ports_before"] = list(app.port_list)

        # drop the legacy edge ports
        for name in list(app.port_list):
            try:
                app.modeler.oeditor.Delete([name])
            except Exception:
                pass
        result["ports_after_delete"] = list(app.port_list)

        edb = app.modeler.edb
        result["edb_ports_before"] = list(edb.ports)

        LEN, VIA = 60.0, 30.0
        WMM = 0.25619
        PMM = 0.7569
        SHAPES = {
            "trace_top_a": ("ETCH_TOP", 0.0, -PMM / 2 - WMM / 2, VIA, WMM, "SIG_a"),
            "trace_top_b": ("ETCH_TOP", 0.0, PMM / 2 - WMM / 2, VIA, WMM, "SIG_b"),
            "trace_bottom_a": ("ETCH_BOTTOM", VIA, -PMM / 2 - WMM / 2, LEN - VIA, WMM, "SIG_a"),
            "trace_bottom_b": ("ETCH_BOTTOM", VIA, PMM / 2 - WMM / 2, LEN - VIA, WMM, "SIG_b"),
        }
        created = []
        for name, prim_name, x_m, y_m, ref_layer in PORTS:
            layer, sx, sy, sw, sh, net = SHAPES[prim_name]
            shape = {"kind": "rect", "layer": layer, "name": prim_name,
                     "x": sx, "y": sy, "w": sw, "h": sh, "metadata": {"net": net}}
            try:
                poly = find_edb_primitive_by_shape(edb, shape, layer, net)
            except Exception as exc:
                created.append({"name": name, "ok": False, "err": f"find: {str(exc)[:90]}"})
                continue
            if poly is None:
                created.append({"name": name, "ok": False, "err": f"primitive {prim_name} not found by bbox"})
                continue
            try:
                ok = edb.excitation_manager.create_edge_port_on_polygon(
                    polygon=poly,
                    reference_layer=ref_layer,
                    terminal_point=[x_m, y_m],
                    port_name=name,
                    port_impedance=50.0,
                    force_circuit_port=True,
                )
                created.append({"name": name, "ok": bool(ok), "ref": ref_layer})
            except Exception as exc:
                created.append({"name": name, "ok": False, "err": f"{type(exc).__name__}: {str(exc)[:120]}"})
        result["created"] = created
        result["edb_ports_after"] = list(edb.ports)
        result["saved"] = bool(app.save_project())
        result["ports_after"] = list(app.port_list)
        result["status"] = "ok"
    except BaseException as exc:
        import traceback
        result.update({"status": "failed", "error": f"{type(exc).__name__}: {exc}",
                       "traceback": traceback.format_exc()})
    finally:
        try:
            if app is not None:
                app.release_desktop(close_projects=True, close_desktop=True)
        except Exception:
            pass
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        print(json.dumps(result, ensure_ascii=False, indent=2, default=str)[:2500])
    return 0 if result.get("status") == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
