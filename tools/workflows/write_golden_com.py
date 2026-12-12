#!/usr/bin/env python3
"""Write a golden layout into 3D Layout using the COM writer (polygons first).

gRPC cannot create polygons on this install; COM can:
    create_polygon(layer, point_list, units, name, net)

Usage:
    python tools/workflows/write_golden_com.py --layout <golden_layout.json> [--dry]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

from ansys.aedt.core import settings  # noqa: E402
from ansys.aedt.core import Hfss3dLayout   # noqa: E402
from simads.hfss import layout_ops         # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--layout", type=Path, required=True)
    ap.add_argument("--project", type=Path, default=None)
    ap.add_argument("--dry", action="store_true", help="create the project but skip writes")
    args = ap.parse_args(argv)

    data = json.loads(args.layout.read_text(encoding="utf-8"))
    polys = [s for s in data["shapes"] if s["kind"] == "polygon"]
    vias = [s for s in data["shapes"] if s["kind"] == "via"]
    ports = data.get("ports") or []
    print(f"layout: {len(polys)} polygons, {len(vias)} vias, {len(ports)} ports")

    project = args.project or (REPO / "projects/dsp_cpwg_baseline/golden/run/com_write.aedt")
    project.parent.mkdir(parents=True, exist_ok=True)

    settings.use_grpc_api = False          # COM transport: polygon API is executable there
    app = Hfss3dLayout(project=str(project), design="CW", version="2026.1",
                       non_graphical=True, new_desktop=True, close_on_exit=True)
    made, failed = 0, []
    try:
        sid = layout_ops.apply_stackup(app, REPO / "config/stackups/TU933P_8L.json")
        print("stackup:", sid)
        if not args.dry:
            for s in polys:
                pts = [(float(p[0]), float(p[1])) for p in s["points"]]
                try:
                    app.modeler.create_polygon(layer=str(s["layer"]), point_list=pts,
                                               units="mm", name=str(s["name"])[:40],
                                               net=str(s.get("net", "SIG"))[:40])
                    made += 1
                except Exception as exc:
                    failed.append((s["name"], type(exc).__name__, str(exc)[:120]))
            for s in vias:
                try:
                    app.modeler.create_via(padstack="PlanarEMVia", x=float(s["x"]), y=float(s["y"]),
                                           hole_diam=float(s.get("diameter", 0.15)),
                                           top_layer="TOP", bot_layer="L4_ART",
                                           name=str(s["name"])[:40], net=str(s.get("net", "GND"))[:40])
                    made += 1
                except Exception as exc:
                    failed.append((s["name"], type(exc).__name__, str(exc)[:120]))
            # reference ground planes: a pin port needs a reference conductor
            if polys:
                xs = [pt[0] for s in polys for pt in s["points"]]
                ys = [pt[1] for s in polys for pt in s["points"]]
                x0, x1, y0, y1 = min(xs) - 2.0, max(xs) + 2.0, min(ys) - 3.0, max(ys) + 3.0
                for srclayer, reflayer, nm in (("L4_ART", "L3_GND", "gnd_l3"),
                                               ("TOP", "L2_GND", "gnd_l2")):
                    if not any(str(s.get("layer")) == srclayer for s in polys):
                        continue
                    try:
                        app.modeler.create_rectangle(layer=reflayer, origin=[x0, y0],
                                                     sizes=[x1 - x0, y1 - y0],
                                                     name=nm, net="GND")
                        made += 1
                    except Exception as exc:
                        failed.append((nm, type(exc).__name__, str(exc)[:120]))

            # ports: reuse the repo helper (pin ports between the port layer and its ref)
            by_layer = {}
            for pt in ports:
                by_layer.setdefault(str(pt.get("layer", "TOP")), []).append(
                    (str(pt.get("name", "P"))[:30], float(pt["x"]), float(pt["y"])))
            ref = {"L4_ART": "L3_GND", "TOP": "L2_GND"}
            port_made = 0
            for layer, plist in by_layer.items():
                try:
                    made_ports = layout_ops.add_pin_ports(app, plist, top=layer, bottom=ref.get(layer, "L2_GND"))
                    port_made += len(made_ports or [])
                except Exception as exc:
                    failed.append((f"ports:{layer}", type(exc).__name__, str(exc)[:120]))
            print(f"ports written: {port_made}")
            app.save_project()
    finally:
        try:
            app.release_desktop(True, True)
        except Exception:
            pass

    print(f"written: {made}  failed: {len(failed)}")
    for f in failed[:6]:
        print("  fail", f)
    return 0 if (args.dry or made > 0) else 4


if __name__ == "__main__":
    raise SystemExit(main())
