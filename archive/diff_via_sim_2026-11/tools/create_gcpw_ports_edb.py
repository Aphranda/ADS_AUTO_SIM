"""Create the 4 GCPW gap ports and immediately solve in the same AEDT session.

A coplanar port sits between the trace edge and the *same-layer* coplanar
ground, so it is created with ``create_edge_port_on_polygon`` (signal polygon +
reference polygon on the same layer), which is the pattern used by the repo's
filter flow.

Ports
    P1a / P1b : L1 traces at x = 0,      reference = L1 coplanar ground
    P2a / P2b : L6 traces at x = 60 mm,  reference = L6 coplanar ground
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from simads.hfss.aedt_startup import apply_grpc_startup_compat  # noqa: E402

apply_grpc_startup_compat()


def bbox_xy(prim: Any) -> tuple[float, float, float, float] | None:
    try:
        bb = prim.bbox
    except Exception:
        return None
    try:
        xs = [float(bb[0][0]), float(bb[1][0])]
        ys = [float(bb[0][1]), float(bb[1][1])]
        return min(xs), min(ys), max(xs), max(ys)
    except Exception:
        try:
            xs = [float(bb[0]), float(bb[2])]
            ys = [float(bb[1]), float(bb[3])]
            return min(xs), min(ys), max(xs), max(ys)
        except Exception:
            return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project", type=Path, required=True)
    ap.add_argument("--layout", type=Path, required=True)
    ap.add_argument("--design", default="DiffViaPCB")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--solve", action="store_true")
    ap.add_argument("--max-passes", type=int, default=3)
    ap.add_argument("--delta-s", type=float, default=0.05)
    args = ap.parse_args()

    from ansys.aedt.core import Hfss3dLayout, settings

    settings.use_grpc_apiexec = False
    settings.enable_desktop_logs = True

    layout = json.loads(args.layout.read_text(encoding="utf-8"))
    shapes = {s["name"]: s for s in layout["shapes"] if s.get("name")}

    report: dict[str, Any] = {"status": "starting", "ports": []}
    app = None
    try:
        app = Hfss3dLayout(project=str(args.project.resolve()), design=args.design,
                           non_graphical=True, new_desktop=True, remove_lock=True,
                           close_on_exit=False)
        edb = app.modeler.edb
        prims = list(edb.modeler.primitives)
        report["primitive_count"] = len(prims)

        def find(shape_name: str):
            want = shapes[shape_name]
            if want.get("points"):
                xs = [p[0] * 1e-3 for p in want["points"]]
                ys = [p[1] * 1e-3 for p in want["points"]]
            else:
                xs = [want["x"] * 1e-3, (want["x"] + want["w"]) * 1e-3]
                ys = [want["y"] * 1e-3, (want["y"] + want["h"]) * 1e-3]
            target = (min(xs), min(ys), max(xs), max(ys))
            best, best_err = None, 1e9
            for p in prims:
                bb = bbox_xy(p)
                if not bb:
                    continue
                err = max(abs(bb[i] - target[i]) for i in range(4))
                if err < best_err:
                    best, best_err = p, err
            return best, best_err

        trace_w = float(shapes["trace_top_a"]["points"] and 0.22721)
        y_line = 0.22721 / 2 + 0.2 / 2  # half of (w + gap)
        via_x = 30.0

        specs = [
            ("P1a", "trace_top_a", "cpw_gnd_etch_top_dn", 0.0, -y_line, -0.5272),
            ("P1b", "trace_top_b", "cpw_gnd_etch_top_up", 0.0, y_line, 0.5272),
            ("P2a", "trace_bottom_a", "cpw_gnd_etch_bottom_dn", 60.0, -y_line, -0.5272),
            ("P2b", "trace_bottom_b", "cpw_gnd_etch_bottom_up", 60.0, y_line, 0.5272),
        ]
        for name, sig, gnd, x, y_sig, y_gnd in specs:
            sig_prim, sig_err = find(sig)
            try:
                gnd_prim, gnd_err = find(gnd)
            except KeyError:
                gnd_prim, gnd_err = None, None
            if sig_prim is None or gnd_prim is None or sig_err > 1e-5 or (gnd_err or 1e9) > 1e-5:
                report["ports"].append({"name": name, "ok": False,
                                        "sig_err": sig_err, "gnd_err": gnd_err})
                continue
            created = edb.excitation_manager.create_edge_port_on_polygon(
                polygon=sig_prim,
                reference_polygon=gnd_prim,
                terminal_point=[x * 1e-3, y_sig * 1e-3],
                reference_point=[x * 1e-3, y_gnd * 1e-3],
                port_name=name,
                port_impedance=50.0,
            )
            report["ports"].append({"name": name, "ok": bool(created),
                                    "terminal_point_mm": [x, y_sig],
                                    "reference_point_mm": [x, y_gnd]})
        report["edb_ports"] = list(edb.ports)
        report["aedt_ports"] = list(app.port_list)
        report["saved_edb"] = bool(edb.save())

        if args.solve and len(report["edb_ports"]) == 4:
            try:
                setup = app.get_setup("Setup_0to38G")
                setup.props["MaximumPasses"] = args.max_passes
                setup.props["MaxDeltaS"] = args.delta_s
                setup.update()
            except Exception as exc:
                report["setup_error"] = str(exc)
            t0 = time.monotonic()
            report["solve_ok"] = bool(app.analyze_setup("Setup_0to38G"))
            report["solve_seconds"] = round(time.monotonic() - t0, 1)
            ts = args.out.with_suffix(".s4p")
            app.export_touchstone("Setup_0to38G", "Sweep_0to38G_401pt", str(ts))
            report["touchstone"] = str(ts)
        report["status"] = "ok"
    except BaseException as exc:
        import traceback
        report.update({"status": "failed", "error": f"{type(exc).__name__}: {exc}",
                       "traceback": traceback.format_exc()})
    finally:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str),
                            encoding="utf-8")
        try:
            if app is not None:
                app.release_desktop(close_projects=True, close_desktop=True)
        except Exception:
            pass
    print(json.dumps({k: report.get(k) for k in
                      ("status", "primitive_count", "edb_ports", "aedt_ports",
                       "solve_ok", "solve_seconds", "touchstone", "error")},
                     ensure_ascii=False, indent=2, default=str))
    print(json.dumps(report.get("ports"), ensure_ascii=False, indent=2))
    return 0 if report.get("status") == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
