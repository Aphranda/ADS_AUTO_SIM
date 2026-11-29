"""Create the 4 microstrip ports directly in the EDB (repo-proven path).

The repo's filter flow (`simads.hfss.ports.create_gap_edge_ports_in_edb`) creates
ports with ``edb.excitation_manager.create_edge_port_on_polygon`` instead of the
AEDT edge-port API.  That API supports *vertical* ports: signal polygon + a
reference *layer*, which is exactly what a microstrip launch needs (trace on L1
referenced to INNER1, trace on L6 referenced to INNER4).

Ports:
    P1a / P1b -> trace_top_a/b at x = 0,  reference layer INNER1
    P2a / P2b -> trace_bottom_a/b at x = 60, reference layer INNER4
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from simads.hfss.ports import find_edb_primitive_by_shape  # noqa: E402

PROJECT = REPO_ROOT / "projects" / "Diff_Via_Sim" / "pcb" / "diff_via_pcb.aedt"
AEDB = PROJECT.with_suffix(".aedb")
OUT = REPO_ROOT / "projects" / "Diff_Via_Sim" / "pcb" / "results" / "edb_ports.json"
VERSION = "2026.1"

# geometry copied from the layout JSON (mm -> m for the EDB API)
PITCH_MM = 0.7569
W_MM = 0.25619
LEN_MM = 60.0
X_VIA_MM = 30.0

PORTS = [
    # name, layer, x_mm, y_mm (port point), reference layer, shape bbox (x, y, w, h)
    ("P1a", "ETCH_TOP", 0.0, -PITCH_MM / 2, "INNER1",
     (0.0, -PITCH_MM / 2 - W_MM / 2, X_VIA_MM, W_MM)),
    ("P1b", "ETCH_TOP", 0.0, PITCH_MM / 2, "INNER1",
     (0.0, PITCH_MM / 2 - W_MM / 2, X_VIA_MM, W_MM)),
    ("P2a", "ETCH_BOTTOM", LEN_MM, -PITCH_MM / 2, "INNER4",
     (X_VIA_MM, -PITCH_MM / 2 - W_MM / 2, LEN_MM - X_VIA_MM, W_MM)),
    ("P2b", "ETCH_BOTTOM", LEN_MM, PITCH_MM / 2, "INNER4",
     (X_VIA_MM, PITCH_MM / 2 - W_MM / 2, LEN_MM - X_VIA_MM, W_MM)),
]


def main() -> int:
    from ansys.aedt.core import Edb

    result: dict = {"status": "starting", "aedb": str(AEDB)}
    edb = None
    try:
        edb = Edb(str(AEDB), version=VERSION, isreadonly=False)
        result["ports_before"] = list(edb.ports)

        # clear anything previously created through the AEDT edge-port API
        for name in list(edb.ports):
            try:
                edb.ports[name].delete()
            except Exception:
                pass
        result["ports_after_delete"] = list(edb.ports)

        created = []
        for name, layer, x_mm, y_mm, ref_layer, bbox in PORTS:
            shape = {"kind": "rect", "layer": layer, "name": name,
                     "x": bbox[0], "y": bbox[1], "w": bbox[2], "h": bbox[3],
                     "metadata": {"net": f"SIG_{'a' if name.endswith('a') else 'b'}"}}
            try:
                poly = find_edb_primitive_by_shape(edb, shape, layer, shape["metadata"]["net"])
            except Exception as exc:
                created.append({"name": name, "stage": "find", "ok": False,
                                "err": f"{type(exc).__name__}: {str(exc)[:90]}"})
                continue
            if poly is None:
                created.append({"name": name, "stage": "find", "ok": False, "err": "primitive not found"})
                continue
            point = [x_mm * 1e-3, y_mm * 1e-3]
            try:
                ok = edb.excitation_manager.create_edge_port_on_polygon(
                    polygon=poly,
                    reference_layer=ref_layer,
                    terminal_point=point,
                    port_name=name,
                    port_impedance=50.0,
                    force_circuit_port=True,
                )
                created.append({"name": name, "ok": bool(ok), "reference_layer": ref_layer,
                                "point_m": point, "ports_now": list(edb.ports)})
            except Exception as exc:
                created.append({"name": name, "stage": "create", "ok": False,
                                "err": f"{type(exc).__name__}: {str(exc)[:120]}"})
        result["created"] = created
        result["ports_after"] = list(edb.ports)
        result["saved"] = bool(edb.save())
        result["status"] = "ok"
    except BaseException as exc:
        import traceback
        result.update({"status": "failed", "error": f"{type(exc).__name__}: {exc}",
                       "traceback": traceback.format_exc()})
    finally:
        try:
            if edb is not None:
                edb.close()
        except Exception:
            pass
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        print(json.dumps(result, ensure_ascii=False, indent=2, default=str)[:2500])
    return 0 if result.get("status") == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
