"""Create the 4 GCPW ports exactly like the repo's filter gap-port flow.

Sequence copied from ``simads.hfss.ports.create_gap_edge_ports_in_edb``:

  1. AEDT is closed first (the EDB must not be locked open).
  2. ``Edb(path)`` edits the database offline.
  3. ``create_edge_port_on_polygon`` makes the coplanar (signal + GND) port.
  4. ``port._hfss_port_property`` is patched with the HFSS Gap-port template and
     ``is_circuit_port`` is cleared, then post-processing (50 ohm) is applied.
  5. ``edb.save()``.
  6. The project is reopened and the ports are verified, then solved.

Skipping step 4 is what made the earlier attempts lose the ports on reopen.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from simads.hfss.ports import (  # noqa: E402
    apply_port_post_processing,
    find_edb_primitive_by_shape,
    hfss_gap_port_template,
)

PITCH = 0.7569
W = 0.22721
GAP = 0.2
X_VIA = 30.0
LEN = 60.0
Y_LINE = W / 2 + GAP / 2          # 0.2136
Y_GND = Y_LINE + W / 2 + GAP      # 0.5272

# name, layer, net, signal bbox (x, y, w, h), ref bbox, terminal point, reference point
PORTS = [
    # name, layer, net, signal primitive, reference primitive, terminal, reference, alignment
    ("P1a", "ETCH_TOP", "SIG_a", "trace_top_a", "cpw_gnd_etch_top_dn",
     (0.0, -Y_LINE), (0.0, -Y_GND), "Upper"),
    ("P1b", "ETCH_TOP", "SIG_b", "trace_top_b", "cpw_gnd_etch_top_up",
     (0.0, Y_LINE), (0.0, Y_GND), "Upper"),
    ("P2a", "ETCH_BOTTOM", "SIG_a", "trace_bottom_a", "cpw_gnd_etch_bottom_dn",
     (LEN, -Y_LINE), (LEN, -Y_GND), "Lower"),
    ("P2b", "ETCH_BOTTOM", "SIG_b", "trace_bottom_b", "cpw_gnd_etch_bottom_up",
     (LEN, Y_LINE), (LEN, Y_GND), "Lower"),
]


def port_template() -> dict[str, Any]:
    args = SimpleNamespace(
        port_horizontal_extent_factor=5.0,
        port_vertical_extent_factor=3.0,
        port_radial_extent_factor=0.0,
        port_pec_launch_width="0.04mm",
        port_reference_name=None,
        ground_plane_name="hfss_ground_plane",
        reference_ground_layer="INNER1",
    )
    return hfss_gap_port_template(args)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--design", default="DiffViaPCB")
    ap.add_argument("--layout", type=Path, required=True)
    ap.add_argument("--solve", action="store_true")
    ap.add_argument("--max-passes", type=int, default=2)
    ap.add_argument("--delta-s", type=float, default=0.08)
    args = ap.parse_args()

    from ansys.aedt.core import Edb, Hfss3dLayout, settings

    settings.use_grpc_apiexec = False
    settings.enable_desktop_logs = True

    layout = json.loads(args.layout.read_text(encoding="utf-8"))
    lay = {s["name"]: s for s in layout["shapes"] if s.get("name")}

    def shape_box(name: str) -> tuple[float, float, float, float]:
        sh = lay[name]
        if sh.get("points"):
            xs = [p[0] for p in sh["points"]]
            ys = [p[1] for p in sh["points"]]
            return min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)
        return sh["x"], sh["y"], sh["w"], sh["h"]

    project = args.project.resolve()
    aedb = project.with_suffix(".aedb")
    template = port_template()
    report: dict[str, Any] = {"status": "starting", "aedb": str(aedb), "ports": []}

    # ---- 1/2. offline EDB edit (AEDT must be closed) ----------------------
    edb = None
    try:
        edb = Edb(str(aedb), version="2026.1", isreadonly=False)
        for name in list(edb.ports):
            try:
                edb.ports[name].delete()
            except Exception:
                pass
        for name, layer, net, msg, mrg, tpt, rpt, align in PORTS:
            sbox = shape_box(msg)
            rbox = shape_box(mrg)
            shape_sig = {"kind": "rect", "layer": layer, "name": name,
                         "x": sbox[0], "y": sbox[1], "w": sbox[2], "h": sbox[3],
                         "metadata": {"net": net}}
            shape_gnd = {"kind": "rect", "layer": layer, "name": name + "_gnd",
                         "x": rbox[0], "y": rbox[1], "w": rbox[2], "h": rbox[3],
                         "metadata": {"net": "GND"}}
            try:
                sig = find_edb_primitive_by_shape(edb, shape_sig, layer, net)
                gnd = find_edb_primitive_by_shape(edb, shape_gnd, layer, "GND")
            except Exception as exc:
                report["ports"].append({"name": name, "ok": False,
                                        "error": f"find: {type(exc).__name__}: {str(exc)[:90]}"})
                continue
            if sig is None or gnd is None:
                report["ports"].append({"name": name, "ok": False,
                                        "error": f"primitive missing sig={sig is not None} gnd={gnd is not None}"})
                continue
            try:
                created = edb.excitation_manager.create_edge_port_on_polygon(
                    polygon=sig,
                    reference_polygon=gnd,
                    terminal_point=[tpt[0] * 1e-3, tpt[1] * 1e-3],
                    reference_point=[rpt[0] * 1e-3, rpt[1] * 1e-3],
                    port_name=name,
                    port_impedance=50.0,
                    force_circuit_port=False,
                )
            except Exception as exc:
                report["ports"].append({"name": name, "ok": False,
                                        "error": f"create: {type(exc).__name__}: {str(exc)[:90]}"})
                continue
            port = edb.ports.get(name)
            if not port:
                report["ports"].append({"name": name, "created": bool(created),
                                        "ok": False, "error": "missing after create"})
                continue
            entry: dict[str, Any] = {"name": name, "created": bool(created), "ok": True}
            try:
                props = port._hfss_port_property
                props.hfss_type = template["hfss_type"]
                props.orientation = template["orientation"]
                props.layer_alignment = align
                props.horizontal_extent_factor = template["horizontal_extent_factor"]
                props.vertical_extent_factor = template["vertical_extent_factor"]
                props.radial_extent_factor = template["radial_extent_factor"]
                props.pec_launch_width = template["pec_launch_width"]
                port._hfss_port_property = props
                port.is_circuit_port = False
                entry["patched"] = True
                entry["hfss"] = props.to_hfss_string()
            except Exception as exc:
                entry["patched"] = False
                entry["patch_error"] = f"{type(exc).__name__}: {str(exc)[:90]}"
            try:
                entry["post_processing"] = apply_port_post_processing(port, edb)
            except Exception as exc:
                entry["post_processing_error"] = str(exc)[:90]
            report["ports"].append(entry)
        report["edb_ports"] = list(edb.ports)
        report["saved"] = bool(edb.save())
    except BaseException as exc:
        import traceback
        report.update({"status": "failed", "stage": "edb", "error": f"{type(exc).__name__}: {exc}",
                       "traceback": traceback.format_exc()})
    finally:
        if edb is not None:
            try:
                edb.close()
            except Exception:
                pass

    # ---- 3. reopen and verify / solve ------------------------------------
    app = None
    if report.get("saved"):
        try:
            app = Hfss3dLayout(project=str(project), design=args.design, non_graphical=True,
                               new_desktop=True, remove_lock=True, close_on_exit=False)
            report["ports_after"] = list(app.port_list)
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
            report.update({"status": "failed", "stage": "reopen",
                           "error": f"{type(exc).__name__}: {exc}"})
        finally:
            try:
                if app is not None:
                    app.release_desktop(close_projects=True, close_desktop=True)
            except Exception:
                pass

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(json.dumps({k: report.get(k) for k in
                      ("status", "edb_ports", "ports_after", "saved", "solve_ok",
                       "solve_seconds", "touchstone", "error")},
                     ensure_ascii=False, indent=2, default=str))
    for p in report.get("ports", []):
        print(" ", p.get("name"), "ok=", p.get("ok"), "patched=", p.get("patched"),
              p.get("error", ""))
    return 0 if report.get("status") == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
