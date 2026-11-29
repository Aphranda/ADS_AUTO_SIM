"""Probe the built via-channel project: port sheets, excitation terminals, contacts."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from simads.hfss.aedt_startup import apply_grpc_startup_compat  # noqa: E402

apply_grpc_startup_compat()

from ansys.aedt.core import Hfss, settings  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--design", default="DiffViaChannel")
    ap.add_argument("--version", default="2026.1")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    settings.use_grpc_apiexec = False
    hfss = Hfss(project=args.project, design=args.design, version=args.version,
                non_graphical=True, new_desktop=True, close_on_exit=False, remove_lock=True)

    info: dict = {}
    info["solution_type"] = hfss.solution_type
    info["object_count"] = len(hfss.modeler.object_list)

    sheets = {}
    for obj in hfss.modeler.object_list:
        if obj.name.endswith("_sheet"):
            bb = obj.bounding_box
            vals = list(bb)
            sheets[obj.name] = {
                "bbox_flat": [round(float(v), 5) for v in vals] if len(vals) == 6 else vals,
                "is_3d": obj.is_3d,
                "faces": len(obj.faces) if obj.faces else 0,
            }
    info["port_sheets"] = sheets

    try:
        info["excitations"] = [str(x) for x in hfss.oboundary.GetExcitations()]
    except Exception as exc:
        info["excitations"] = f"error {exc}"

    try:
        info["terminals"] = [str(x) for x in hfss.oboundary.GetExcitationsOfType("Terminal")]
    except Exception as exc:
        info["terminals"] = f"error {exc}"

    # what objects touch the x=0 / x=60 planes
    touching = {}
    for obj in hfss.modeler.object_list:
        bb = [float(v) for v in obj.bounding_box]
        if len(bb) == 6:
            if abs(bb[0]) < 1e-6 or abs(bb[3] - 60.0) < 1e-6:
                touching[obj.name] = {
                    "x": [round(bb[0], 4), round(bb[3], 4)],
                    "y": [round(bb[1], 4), round(bb[4], 4)],
                    "z": [round(bb[2], 4), round(bb[5], 4)],
                }
    info["objects_at_port_planes"] = touching

    # dump raw port definitions
    ports = {}
    try:
        for pname in hfss.port_list:
            try:
                props = hfss.oboundary.GetBoundaryAssignment(pname)
            except Exception:
                props = None
            ports[pname] = str(props)[:1200]
    except Exception as exc:
        ports = {"error": str(exc)}
    info["port_properties"] = ports

    text = json.dumps(info, ensure_ascii=False, indent=2, default=str)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    print(text)
    hfss.release_desktop(close_projects=True, close_desktop=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
