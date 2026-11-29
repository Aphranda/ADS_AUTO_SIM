"""Create the 4 GCPW ports through the AEDT layout editor (they persist).

For every trace end the correct edge index is found by trial: a port is created
on edge k, its bounding box is read back, and it is kept only when the box sits
on the wanted board edge (x = 0 for L1, x = 60 mm for L6).  The coplanar ground
polygon on the same layer is attached as the reference conductor.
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


def port_box(app: Any, name: str):
    for key in (f"Excitations:{name}", name):
        try:
            bb = app.modeler.obounding_box(key)
            if bb:
                xs = [float(p[0]) for p in bb]
                ys = [float(p[1]) for p in bb]
                return min(xs), min(ys), max(xs), max(ys)
        except Exception:
            continue
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--design", default="DiffViaPCB")
    ap.add_argument("--solve", action="store_true")
    args = ap.parse_args()

    from ansys.aedt.core import Hfss3dLayout, settings

    settings.use_grpc_apiexec = False
    settings.enable_desktop_logs = True

    specs = [
        ("P1a", "trace_top_a", "cpw_gnd_etch_top_dn", 0.0),
        ("P1b", "trace_top_b", "cpw_gnd_etch_top_up", 0.0),
        ("P2a", "trace_bottom_a", "cpw_gnd_etch_bottom_dn", 60.0),
        ("P2b", "trace_bottom_b", "cpw_gnd_etch_bottom_up", 60.0),
    ]

    report: dict[str, Any] = {"status": "starting", "attempts": []}
    app = None
    try:
        app = Hfss3dLayout(project=str(args.project.resolve()), design=args.design,
                           non_graphical=True, new_desktop=True, remove_lock=True,
                           close_on_exit=False)
        report["ports_before"] = list(app.port_list)
        for name in list(app.port_list):
            try:
                app.modeler.oeditor.Delete([name])
            except Exception:
                pass

        for name, trace, gnd, x_target in specs:
            found = False
            for k in range(8):
                before = set(app.port_list)
                try:
                    app.modeler.oeditor.CreateEdgePort([
                        "NAME:Contents",
                        "edge:=", ["et:=", "pe", "prim:=", trace, "edge:=", k],
                        "circuit:=", True, "btype:=", 0,
                    ])
                except Exception as exc:
                    report["attempts"].append({"port": name, "edge": k,
                                               "error": f"{type(exc).__name__}: {str(exc)[:80]}"})
                    continue
                new = sorted(set(app.port_list) - before)
                if not new:
                    continue
                port = new[0]
                bb = port_box(app, port)
                ok = bb is not None and abs(bb[0] - x_target) < 0.05 and abs(bb[2] - x_target) < 0.05
                report["attempts"].append({"port": name, "edge": k, "bbox_mm": bb, "keep": ok})
                if ok:
                    try:
                        app.modeler.oeditor.AddRefPort([port], ["NAME:Contents",
                            "edge:=", ["et:=", "pe", "prim:=", gnd, "edge:=", 0]])
                        report["attempts"].append({"port": name, "ref": gnd, "ok": True})
                    except Exception as exc:
                        report["attempts"].append({"port": name, "ref": gnd,
                                                   "ref_error": str(exc)[:100]})
                    # rename to the friendly name
                    try:
                        app.modeler.oeditor.ChangeProperty([
                            "NAME:AllTabs",
                            ["NAME:Geometry3DAttributeTab",
                             ["NAME:PropServers", f"Excitations:{port}"],
                             ["NAME:ChangedProps", ["NAME:Name", "Value:=", name]]],
                        ])
                    except Exception:
                        pass
                    found = True
                    break
                try:
                    app.modeler.oeditor.Delete([port])
                except Exception:
                    pass
            report.setdefault("created", []).append({"name": name, "found": found})
        report["ports_after"] = list(app.port_list)
        report["saved"] = bool(app.save_project())

        if args.solve and len(report["ports_after"]) == 4:
            try:
                setup = app.get_setup("Setup_0to38G")
                setup.props["MaximumPasses"] = 2
                setup.props["MaxDeltaS"] = 0.08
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
                      ("status", "ports_before", "ports_after", "saved", "solve_ok",
                       "solve_seconds", "touchstone", "error")},
                     ensure_ascii=False, indent=2, default=str))
    for a in report.get("attempts", [])[:20]:
        print(" ", a)
    return 0 if report.get("status") == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
