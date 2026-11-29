"""Create the 4 GCPW ports on the known polygon edges (deterministic).

Edge numbering follows the polygon point order produced by the layout builder:

  trace polygon  : [start-left, bend-left, via-left, via-right, bend-right, start-right]
                   edge 5 = start cap (x = 0)       -> L1 ports
                   edge 2 = end cap   (x = 60 mm)   -> L6 ports
  ground band    : inner edge is edge 0 (L1 bands) / edge 2 (L6 bands)

The coplanar ground on the same layer is attached as the reference conductor,
which is what a GCPW launch needs.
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

PORTS = [
    # name, trace primitive, trace edge, reference primitive, reference edge
    ("P1a", "trace_top_a", 5, "cpw_gnd_etch_top_dn", 0),
    ("P1b", "trace_top_b", 5, "cpw_gnd_etch_top_up", 0),
    ("P2a", "trace_bottom_a", 2, "cpw_gnd_etch_bottom_dn", 2),
    ("P2b", "trace_bottom_b", 2, "cpw_gnd_etch_bottom_up", 2),
]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--design", default="DiffViaPCB")
    ap.add_argument("--solve", action="store_true")
    ap.add_argument("--max-passes", type=int, default=2)
    ap.add_argument("--delta-s", type=float, default=0.08)
    args = ap.parse_args()

    from ansys.aedt.core import Hfss3dLayout, settings

    settings.use_grpc_apiexec = False
    settings.enable_desktop_logs = True

    report: dict[str, Any] = {"status": "starting", "ports": []}
    app = None
    try:
        app = Hfss3dLayout(project=str(args.project.resolve()), design=args.design,
                           non_graphical=True, new_desktop=True, remove_lock=True,
                           close_on_exit=False)
        for name in list(app.port_list):
            try:
                app.modeler.oeditor.Delete([name])
            except Exception:
                pass

        for name, trace, te, gnd, ge in PORTS:
            entry: dict[str, Any] = {"name": name, "trace": trace, "trace_edge": te,
                                     "reference": gnd, "reference_edge": ge}
            before = set(app.port_list)
            try:
                app.modeler.oeditor.CreateEdgePort([
                    "NAME:Contents",
                    "edge:=", ["et:=", "pe", "prim:=", trace, "edge:=", te],
                    "circuit:=", True, "btype:=", 0,
                ])
            except Exception as exc:
                entry.update({"ok": False, "error": f"{type(exc).__name__}: {str(exc)[:100]}"})
                report["ports"].append(entry)
                continue
            new = sorted(set(app.port_list) - before)
            if not new:
                entry.update({"ok": False, "error": "no port created"})
                report["ports"].append(entry)
                continue
            port = new[0]
            entry["port_object"] = port
            try:
                app.modeler.oeditor.AddRefPort([port], ["NAME:Contents",
                    "edge:=", ["et:=", "pe", "prim:=", gnd, "edge:=", ge]])
                entry["reference_ok"] = True
            except Exception as exc:
                entry["reference_ok"] = False
                entry["reference_error"] = f"{type(exc).__name__}: {str(exc)[:100]}"
            try:
                app.modeler.oeditor.ChangeProperty([
                    "NAME:AllTabs",
                    ["NAME:Geometry3DAttributeTab",
                     ["NAME:PropServers", f"Excitations:{port}"],
                     ["NAME:ChangedProps", ["NAME:Name", "Value:=", name]]],
                ])
                entry["renamed"] = True
            except Exception:
                entry["renamed"] = False
            entry["ok"] = True
            report["ports"].append(entry)

        report["ports_after"] = list(app.port_list)
        report["saved"] = bool(app.save_project())

        if args.solve and len(report["ports_after"]) == 4:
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
            try:
                ts = args.out.with_suffix(".s4p")
                app.export_touchstone("Setup_0to38G", "Sweep_0to38G_401pt", str(ts))
                report["touchstone"] = str(ts)
            except Exception as exc:
                report["touchstone_error"] = str(exc)[:150]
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
                      ("status", "ports_after", "saved", "solve_ok", "solve_seconds",
                       "touchstone", "error")}, ensure_ascii=False, indent=2, default=str))
    for p in report.get("ports", []):
        print(" ", p.get("name"), "ok=", p.get("ok"), "ref=", p.get("reference_ok"),
              p.get("error", ""), p.get("reference_error", ""))
    return 0 if report.get("status") == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
