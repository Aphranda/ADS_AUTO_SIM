#!/usr/bin/env python3
"""Build the diff-CPWG sub-project as an HFSS 3D Layout model (pyaedt).

Layout comes from ``tools/layout/generate_diff_cpwg_layout.py``; stackup comes
from ``config/stackups/RO4003C_8MIL_2L.json``. The design is created through the
repository's HFSS 3D Layout pipeline (simads.hfss.build + session lifecycle), so
locking, non-graphical startup and the reaper behave like the other SIM projects.

Usage:
    python tools/hfss/build_diff_cpwg_hfss_layout.py \
        --layout projects/diff_cpwg_tlf50/layout/v001/diff_cpwg_tlf50_v001_layout.json \
        --stackup config/stackups/RO4003C_8MIL_2L.json \
        --project projects/diff_cpwg_tlf50/baseline/DiffCpwgTlf50.aedt \
        --out projects/diff_cpwg_tlf50/runs/build_baseline.json
"""

from __future__ import annotations

import argparse
import json
import sys
import traceback
from argparse import Namespace
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
SRC_ROOT = REPO_ROOT / "src"
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

from simads.config.stackups import load_stackup_config  # noqa: E402
from simads.hfss.aedt_startup import OperationLifecycle, apply_grpc_startup_compat  # noqa: E402
from simads.hfss.build import build_hfss_layout_project  # noqa: E402
from simads.hfss.session import Hfss3dLayoutSessionConfig, open_hfss3dlayout_session  # noqa: E402

apply_grpc_startup_compat()
AEDT_VERSION = "2026.1"


def build_args(design: str, skip_ports: bool, cfg: dict[str, Any]) -> Namespace:
    freq = cfg.get("frequency", {})
    setup = cfg.get("hfss", {}).get("setup_args", {})
    return Namespace(
        design=design,
        setup=cfg.get("hfss", {}).get("setup", "Setup_0p1to40G"),
        sweep=cfg.get("hfss", {}).get("sweep", "Sweep_0p1to40G_400pt"),
        start_ghz=freq.get("start_ghz", 0.1),
        stop_ghz=freq.get("stop_ghz", 40.0),
        points=setup.get("points", 400),
        sweep_type=setup.get("sweep_type", "Interpolating"),
        interpolation_tol_percent=setup.get("interpolation_tol_percent", 0.5),
        interpolation_max_solutions=setup.get("interpolation_max_solutions", 250),
        mesh_size_factor=setup.get("mesh_size_factor", 8),
        adaptive_frequency_ghz=setup.get("adaptive_frequency_ghz", 40.0),
        build_only=False,
        skip_ports=skip_ports,
        gnd_boundary_mode=cfg.get("hfss", {}).get("gnd_boundary_mode", "port-edges"),
        signal_layer=None,
        reference_ground_layer=None,
        via_top_layer=None,
        via_bottom_layer=None,
        ground_plane_name=None,
        enable_design_intersection_check=False,
        # HFSS extents (consumed by simads.hfss.stackup.configure_hfss_extents)
        configure_extents=False,
        diel_extent_type="Absolute",
        diel_horizontal_padding=0.0,
        diel_honor_primitives=True,
        include_3d_subdesigns=False,
        airbox_extent_type="Absolute",
        truncate_airbox_at_ground=True,
        airbox_horizontal_padding=0.0,
        airbox_vertical_positive_padding=0.0,
        airbox_vertical_negative_padding=0.0,
        airbox_vertical_sync=False,
        open_region_type="Radiation",
        use_radiation_boundary=True,
    )


def add_ports(app: Any, ports: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Create one edge port per entry of layout['ports']; never abort the build."""
    report = []
    for p in ports:
        item = {"name": p.get("name"), "x": p.get("x"), "y": p.get("y"),
                "width": p.get("width"), "ok": False}
        before = set(app.port_list)
        try:
            app.modeler.create_edge_port(
                name=p["name"],
                position=[f"{p['x']}mm", f"{p['y']}mm"],
                width=f"{p.get('width', 0.2)}mm",
                height=None,
                orientation=p.get("orientation_deg", 0.0),
                port_type="Wave",
            )
            new = sorted(set(app.port_list) - before)
            item.update({"ok": bool(new), "created": new})
        except Exception as exc:
            item["error"] = f"{type(exc).__name__}: {exc}"
        report.append(item)
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--layout", type=Path, required=True)
    ap.add_argument("--stackup", type=Path, default=REPO_ROOT / "config/stackups/RO4003C_8MIL_2L.json")
    ap.add_argument("--project", type=Path, required=True)
    ap.add_argument("--project-config", type=Path,
                    default=REPO_ROOT / "config/projects/diff_cpwg_tlf50.json")
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--design", default="DIFF_CPWG_TLF50")
    ap.add_argument("--version", default=AEDT_VERSION)
    ap.add_argument("--keep-open", action="store_true")
    ap.add_argument("--skip-ports", action="store_true")
    args = ap.parse_args(argv)

    layout = json.loads(args.layout.read_text(encoding="utf-8"))
    stackup = load_stackup_config(args.stackup)
    cfg = json.loads(args.project_config.read_text(encoding="utf-8"))
    project = args.project.resolve()
    project.parent.mkdir(parents=True, exist_ok=True)

    lifecycle = OperationLifecycle("build_diff_cpwg", output=project.with_suffix(".events.jsonl"))
    payload: dict[str, Any] = {
        "status": "starting", "project": str(project), "layout": str(args.layout),
        "stackup": stackup.stackup_id, "shapes": len(layout.get("shapes", [])),
    }
    try:
        s_cfg = Hfss3dLayoutSessionConfig(
            label="build_diff_cpwg", project=None, design=args.design,
            version=args.version, non_graphical=True, new_desktop=True,
            close_on_exit=False, keep_open=args.keep_open, wait_ready=False,
        )
        with open_hfss3dlayout_session(s_cfg, lifecycle) as session:
            app = session.app
            result = build_hfss_layout_project(
                app, layout, build_args(args.design, True, cfg),
                project_path=project, stackup_config=stackup,
            ).to_dict()
            payload["build"] = result
            if not args.skip_ports:
                payload["ports"] = add_ports(app, layout.get("ports", []))
                app.save_project()
            payload["layers"] = [layer.name for layer in stackup.layers_bottom_to_top]
            payload["stackup_thickness_mm"] = round(
                sum(layer.thickness_mm for layer in stackup.layers_bottom_to_top), 4)
            try:
                payload["validation_check"] = bool(app.validate_full_design())
            except Exception as exc:
                payload["validation_check"] = f"error: {type(exc).__name__}: {exc}"
            payload["status"] = "ok"
    except BaseException as exc:
        payload.update({"status": "failed", "error_type": type(exc).__name__,
                        "error": str(exc), "traceback": traceback.format_exc()})
    finally:
        payload["lifecycle_status"] = lifecycle.finish(status=payload["status"])["status"]
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str),
                                encoding="utf-8")
        print(json.dumps({k: payload.get(k) for k in
                          ("status", "stackup", "shapes", "validation_check", "error")},
                         ensure_ascii=False, indent=2, default=str))
    return 0 if payload["status"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
