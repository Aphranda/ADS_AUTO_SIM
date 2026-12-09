#!/usr/bin/env python3
"""Run an HFSS 3D Layout verdict simulation from a SIM layout JSON."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import os
import time
from pathlib import Path
from typing import Any, Callable

from simads.config import StackupConfig, get_hfss_profile, hfss_profile_names, load_project_data
from simads.runtime import (
    SimulationRunContext,
)
from simads.hfss.artifacts import (
    HFSS_PROJECT_ACTION_ADD,
    HFSS_PROJECT_ACTION_NEW,
    HFSS_PROJECT_ACTIONS,
    HFSS_PROJECT_MODEL_PER_DESIGN,
    HFSS_PROJECT_MODELS,
    expected_hfss_outputs,
)
from simads.hfss.build import build_hfss_layout_project
from simads.hfss.connector_contract import connector_fixture_metadata
from simads.hfss.aedt_startup import (
    OperationLifecycle,
    apply_grpc_startup_compat,
    prepare_aedt_project_lock,
    start_aedt_reaper,
)
from simads.hfss.layout_io import collect_layout_summary, configured_layout_id, load_layout
from simads.hfss.manifest import (
    build_hfss_manifest_payload,
    completed_hfss_stage,
    default_candidate_id,
    infer_round_id,
    stackup_config_from_args,
    write_hfss_manifests,
)
from simads.hfss.plans import RELIABLE_HFSS_ROUTE, apply_hfss_route_defaults
from simads.hfss.project import resolve_hfss_project_plan
from simads.hfss.ports import (
    create_gap_edge_ports_in_edb,
    infer_pin_ports,
    patch_gap_ports_in_edb,
    port_reference_name,
    project_edb_path,
    resolve_gnd_boundary,
    resolve_layout_port_plan,
    resolve_port_edges,
)
from simads.hfss.solve import solve_and_export_hfss
from simads.hfss.session import Hfss3dLayoutSessionConfig, open_hfss3dlayout_session


REPO_ROOT = Path(__file__).resolve().parents[3]
AEDT_VERSION = "2026.1"

apply_grpc_startup_compat()


@dataclass(frozen=True)
class HfssWorkflowRuntime:
    app_factory: Callable[..., Any]
    settings: Any
    session_opener: Callable[..., Any] = open_hfss3dlayout_session


def _default_workflow_runtime() -> HfssWorkflowRuntime:
    from ansys.aedt.core import Hfss3dLayout, settings

    return HfssWorkflowRuntime(app_factory=Hfss3dLayout, settings=settings)


def hfss_dry_run_payload(
    args: argparse.Namespace,
    layout: dict[str, Any],
    *,
    summary: dict[str, Any],
    stackup_config: StackupConfig | None,
    manifest_context: SimulationRunContext,
    run_id: str,
    run_dir: Path,
) -> dict[str, Any]:
    if args.skip_ports:
        port_edges, pin_ports = {}, {}
    elif args.port_type == "layout":
        port_edges = resolve_layout_port_plan(layout, args)
        pin_ports = [port for port in port_edges["ports"] if port["type"] == "pin-gap"]
    else:
        port_edges = resolve_port_edges(layout, args.p1_edge, args.p2_edge, args.p1_ref_edge, args.p2_ref_edge)
        pin_ports = infer_pin_ports(layout)
    connector = connector_fixture_metadata(args, layout)
    project_plan = resolve_hfss_project_plan(args, layout)
    payload: dict[str, Any] = {
        "mode": "dry_run",
        "summary": summary,
        "port_type": args.port_type,
        "route": args.route,
        "gnd_boundary": resolve_gnd_boundary(layout, args),
        "reference_ground_ports": args.reference_ground_ports,
        "port_edges": port_edges,
        "pin_ports": pin_ports,
        "gap_port_template": {
            "reference_name": port_reference_name(args),
            "resolved_reference_name": port_reference_name(args),
            "pec_launch_width": args.port_pec_launch_width,
            "horizontal_extent_factor": args.port_horizontal_extent_factor,
            "vertical_extent_factor": args.port_vertical_extent_factor,
            "radial_extent_factor": args.port_radial_extent_factor,
            "type": "Single Strip Gap Source",
            "hfss_type": "Gap",
        },
        "stackup_config": stackup_config.to_dict() if stackup_config is not None else None,
        "extents": {
            "configure": args.configure_extents,
            "diel_extent_type": args.diel_extent_type,
            "diel_horizontal_padding": args.diel_horizontal_padding,
            "diel_honor_primitives": args.diel_honor_primitives,
            "include_3d_subdesigns": args.include_3d_subdesigns,
            "airbox_extent_type": args.airbox_extent_type,
            "truncate_airbox_at_ground": args.truncate_airbox_at_ground,
            "airbox_horizontal_padding": args.airbox_horizontal_padding,
            "airbox_vertical_positive_padding": args.airbox_vertical_positive_padding,
            "airbox_vertical_negative_padding": args.airbox_vertical_negative_padding,
            "airbox_vertical_sync": args.airbox_vertical_sync,
            "open_region_type": args.open_region_type,
            "use_radiation_boundary": args.use_radiation_boundary,
            "open_region_frequency_ghz": args.open_region_frequency_ghz,
            "radiation_factor": args.radiation_factor,
        },
        "design_options": {
            "enable_design_intersection_check": args.enable_design_intersection_check,
        },
        "sweep": {
            "start_ghz": args.start_ghz,
            "stop_ghz": args.stop_ghz,
            "points": args.points,
            "adaptive_frequency_ghz": args.adaptive_frequency_ghz,
            "setup": args.setup,
            "sweep": args.sweep,
            "sweep_type": args.sweep_type,
        },
        "manifest": {
            "write_manifest": args.write_manifest,
            "run_id": run_id,
            "run_dir": str(run_dir),
            "project_id": args.project_id,
            "round_id": manifest_context.round_id,
            "candidate_id": manifest_context.candidate_id,
            "profile_id": args.profile_id,
        },
        "project_contract": project_plan.to_contract(),
    }
    if connector:
        payload["connector"] = connector
    return payload


def run_hfss(args: argparse.Namespace) -> dict[str, Any]:
    return _run_hfss_with_runtime(args, _default_workflow_runtime())


def _run_hfss_with_runtime(args: argparse.Namespace, runtime: HfssWorkflowRuntime) -> dict[str, Any]:
    apply_hfss_route_defaults(args)
    layout = load_layout(args.layout)
    stackup_config = stackup_config_from_args(args)
    if args.port_type == "layout" and not args.skip_ports:
        resolve_layout_port_plan(layout, args)
    project_plan = resolve_hfss_project_plan(args, layout)
    project = project_plan.project_path
    project_plan.ensure_directories(args.out_dir)

    lifecycle = OperationLifecycle(
        "simads.hfss.workflow.run_hfss",
        output=getattr(args, "_lifecycle_event_log", None),
    )
    wait_ready = bool(project_plan.init_project and project_plan.project_action != HFSS_PROJECT_ACTION_ADD)
    session_config = Hfss3dLayoutSessionConfig(
        label="simads.hfss.workflow.run_hfss",
        project=project_plan.init_project,
        design=project_plan.design,
        version=args.version,
        non_graphical=args.non_graphical,
        new_desktop=getattr(args, "new_desktop", True),
        close_on_exit=not args.keep_open,
        keep_open=args.keep_open,
        close_projects=True,
        close_desktop=True,
        # Fresh projects do not have a setup/sweep until build_hfss_layout_project()
        # creates them, so defer ready checks unless we are reusing an existing AEDT file.
        wait_ready=wait_ready,
        ready_setup=args.setup,
        ready_sweep=args.sweep,
    )
    with runtime.session_opener(
        session_config,
        lifecycle,
        app_factory=runtime.app_factory,
        settings_obj=runtime.settings,
    ) as session:
        app = session.app
        aedt_reapers = [session.aedt_reaper]
        reopened_app: Any | None = None
        try:
            result = build_hfss_layout_project(
                app,
                layout,
                args,
                project_path=project,
                stackup_config=stackup_config,
            ).to_dict()
            result["layout"] = str(args.layout)
            result["aedt_startup"] = session.startup
            result["aedt_lock"] = session.aedt_lock
            result["project_lock"] = session.project_lock
            result["aedt_reapers"] = aedt_reapers
            result["aedt_ready"] = session.aedt_ready
            if args.patch_edb_port_properties and args.port_type in {"edge-gap", "pin-gap"} and not args.skip_ports:
                if args.keep_open:
                    result["edb_port_patch"] = {"skipped": True, "reason": "keep_open"}
                else:
                    app.release_desktop(close_projects=True, close_desktop=True)
                    session.mark_desktop_released()
                    if args.port_type == "edge-gap":
                        result["edb_port_patch"] = create_gap_edge_ports_in_edb(project_edb_path(project), layout, args)
                        result["ports"] = ["Port1", "Port2"]
                        result["saved_after_edb_patch"] = False
                        continue_after_patch = not args.build_only
                        if args.build_only:
                            result["post_patch_reopen_skipped"] = "preserve_pyedb_edge_ports"
                    else:
                        result["edb_port_patch"] = patch_gap_ports_in_edb(project_edb_path(project), args)
                        continue_after_patch = True
                    if continue_after_patch:
                        result["post_patch_project_lock"] = prepare_aedt_project_lock(project)
                        reopened_app = runtime.app_factory(
                            project=str(project),
                            design=project_plan.design,
                            version=args.version,
                            non_graphical=args.non_graphical,
                            new_desktop=getattr(args, "new_desktop", True),
                            close_on_exit=True,
                            remove_lock=bool(result["post_patch_project_lock"].get("removed")),
                        )
                        app = reopened_app
                        aedt_reapers.append(
                            start_aedt_reaper(
                                app,
                                label="simads_hfss_workflow_run_hfss_reopen",
                                execute=not args.keep_open,
                                script_started=bool(args.non_graphical),
                            )
                        )
                        app.modeler.model_units = "mm"
                        if args.port_type == "edge-gap":
                            result["post_patch_reopened_for_solve"] = True
                        else:
                            result["saved_after_edb_patch"] = bool(app.save_project(str(project), overwrite=True))
            if not args.build_only and (result.get("validation") or {}).get("passed", True):
                result.update(solve_and_export_hfss(app, layout, args).to_dict())
            return result
        finally:
            if reopened_app is not None and not args.keep_open:
                reopened_app.release_desktop(close_projects=True, close_desktop=True)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build/run an HFSS 3D Layout verdict case from SIM layout JSON.")
    parser.add_argument("--profile", default="auto", choices=hfss_profile_names(include_auto=True), help="HFSS/AEDT path profile to use.")
    parser.add_argument("--layout", type=Path, required=True, help="SIM *_layout.json file.")
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--workspace-dir", type=Path, default=None)
    parser.add_argument("--project", type=Path, default=None)
    parser.add_argument("--project-name", default=None)
    parser.add_argument(
        "--project-model",
        choices=HFSS_PROJECT_MODELS,
        default=HFSS_PROJECT_MODEL_PER_DESIGN,
        help=(
            "HFSS AEDT organization model. per_design_project keeps the historical one-project-per-case flow; "
            "single_aedt_project_multiple_designs stores multiple designs in one AEDT project."
        ),
    )
    parser.add_argument(
        "--project-action",
        choices=HFSS_PROJECT_ACTIONS,
        default=HFSS_PROJECT_ACTION_NEW,
        help="new creates a fresh project path; add opens the named project and appends the requested design.",
    )
    parser.add_argument("--reuse-project", action="store_true")
    parser.add_argument("--design", default="I7_FR4_HFSS_VERDICT")
    parser.add_argument("--version", default=None)
    parser.add_argument("--non-graphical", action="store_true", default=None)
    parser.add_argument("--graphical", action="store_false", dest="non_graphical")
    parser.add_argument("--new-desktop", action="store_true", dest="new_desktop", default=True)
    parser.add_argument(
        "--attach-existing",
        action="store_false",
        dest="new_desktop",
        help="Attach to an existing AEDT Desktop session instead of starting a new one.",
    )
    parser.add_argument(
        "--hidden-graphical",
        action="store_true",
        help="Use graphical AEDT backend while setting ANSYS_DISABLE_DISPLAY=1 before PyAEDT starts AEDT.",
    )
    parser.add_argument("--keep-open", action="store_true")
    parser.add_argument("--build-only", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--validate-design", action="store_true", help="Run AEDT design validation without solving.")
    parser.add_argument(
        "--route",
        choices=["custom", "reliable", RELIABLE_HFSS_ROUTE],
        default=None,
        help="HFSS route preset. reliable expands to AEDT edge gap ports with port-edge GND.",
    )
    parser.add_argument("--substrate-height-mm", type=float, default=None)
    parser.add_argument("--copper-thickness-mm", type=float, default=None)
    parser.add_argument("--stackup-config", type=Path, default=None, help="PCB stackup JSON config. Overrides the legacy 2-layer stackup model.")
    parser.add_argument("--er", type=float, default=None)
    parser.add_argument("--loss-tangent", type=float, default=None)
    parser.add_argument(
        "--gnd-boundary-mode",
        choices=["em-boundary", "port-edges"],
        default=None,
        help="HFSS GND plane extent. port-edges aligns left/right GND edges to P1/P2 port cross sections.",
    )
    parser.add_argument("--start-ghz", type=float, default=None)
    parser.add_argument("--stop-ghz", type=float, default=None)
    parser.add_argument("--points", type=int, default=None)
    parser.add_argument("--adaptive-frequency-ghz", type=float, default=None)
    parser.add_argument("--setup", default=None)
    parser.add_argument("--sweep", default=None)
    parser.add_argument("--sweep-type", choices=["Interpolating", "Discrete", "Fast"], default=None)
    parser.add_argument("--interpolation-tol-percent", type=float, default=None)
    parser.add_argument("--interpolation-max-solutions", type=int, default=None)
    parser.add_argument("--mesh-size-factor", type=float, default=None)
    parser.add_argument(
        "--enable-design-intersection-check",
        action=argparse.BooleanOptionalAction,
        default=None,
        help=(
            "Set HFSS Design Settings > HFSS Meshing Method > Enable Design-level intersection checks. "
            "Use --no-enable-design-intersection-check for connector fixtures with intentional 3D component contact."
        ),
    )
    parser.add_argument("--port-type", choices=["layout", "aedt-edge", "edge-gap", "pin-gap", "circuit", "wave"], default=None)
    parser.add_argument("--port-reference-name", default=None)
    parser.add_argument("--port-pec-launch-width", default="0.04mm")
    parser.add_argument("--port-horizontal-extent-factor", type=float, default=5.0)
    parser.add_argument("--port-vertical-extent-factor", type=float, default=3.0)
    parser.add_argument("--port-radial-extent-factor", type=float, default=0.0)
    parser.add_argument("--patch-edb-port-properties", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--skip-ports", action="store_true", help="Build layout, stackup, GND plane, and vias without creating ports.")
    parser.add_argument("--skip-port-number", type=int, action="append", default=[], help="Skip a layout port by its declared number.")
    parser.add_argument("--reference-ground-ports", dest="reference_ground_ports", action="store_true")
    parser.add_argument("--no-reference-ground-ports", dest="reference_ground_ports", action="store_false")
    parser.set_defaults(reference_ground_ports=False)
    parser.add_argument("--p1-edge", type=int, default=None, help="Override P1 signal edge. Default: infer from layout port coordinate.")
    parser.add_argument("--p2-edge", type=int, default=None, help="Override P2 signal edge. Default: infer from layout port coordinate.")
    parser.add_argument("--p1-ref-edge", type=int, default=None, help="Override P1 GND reference edge. Default: infer nearest boundary side.")
    parser.add_argument("--p2-ref-edge", type=int, default=None, help="Override P2 GND reference edge. Default: infer nearest boundary side.")
    parser.add_argument("--configure-extents", dest="configure_extents", action="store_true")
    parser.add_argument("--no-configure-extents", dest="configure_extents", action="store_false")
    parser.set_defaults(configure_extents=True)
    parser.add_argument("--diel-extent-type", default="BboxExtent")
    parser.add_argument("--diel-horizontal-padding", default="0.005")
    parser.add_argument("--diel-honor-primitives", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--include-3d-subdesigns", action=argparse.BooleanOptionalAction, default=False)
    parser.add_argument("--airbox-extent-type", default="BboxExtent")
    parser.add_argument("--truncate-airbox-at-ground", action=argparse.BooleanOptionalAction, default=False)
    parser.add_argument("--airbox-horizontal-padding", default="0.15")
    parser.add_argument("--airbox-vertical-positive-padding", default="2")
    parser.add_argument("--airbox-vertical-negative-padding", default="2")
    parser.add_argument("--airbox-vertical-sync", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--open-region-type", default="Radiation")
    parser.add_argument("--use-radiation-boundary", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--pml-visible", action=argparse.BooleanOptionalAction, default=False)
    parser.add_argument("--open-region-frequency-ghz", type=float, default=5.0)
    parser.add_argument("--radiation-factor", type=float, default=0.0)
    parser.add_argument("--s2p", type=Path, default=None)
    parser.add_argument("--skip-postprocess", action="store_true", help="Export Touchstone without device-specific scoring or plotting.")
    parser.add_argument("--score-out", type=Path, default=None)
    parser.add_argument("--connector-params-json", type=Path, default=None, help="Connector launch params JSON for connector fixture manifests.")
    parser.add_argument("--connector-hfss-model-path", type=Path, default=None, help="Optional connector HFSS model path for Route C manifests.")
    parser.add_argument("--connector-hfss-model-version", default=None, help="Optional connector HFSS model version for Route C manifests.")
    parser.add_argument("--connector-hfss-model-hash", default=None, help="Optional connector HFSS model hash for Route C manifests.")
    parser.add_argument("--connector-port-mapping", default=None, help="Optional connector port mapping identifier or JSON string for Route C manifests.")
    parser.add_argument("--write-manifest", action="store_true", help="Write run_manifest.json, artifact_manifest.json, and state.json.")
    parser.add_argument("--project-id", default="bfp_6_8g_i7_fr4", help="Project id for run manifests.")
    parser.add_argument("--pipeline-id", default=None, help="Pipeline id for run manifests.")
    parser.add_argument("--round-id", default=None, help="Round id for run manifests. Default is inferred from paths.")
    parser.add_argument("--candidate-id", default=None, help="Candidate id for run manifests. Default uses layout_id.")
    parser.add_argument("--device-id", default=None, help="Device id for run manifests.")
    parser.add_argument("--profile-id", default="hfss3dlayout", help="Profile/backend id for run manifests.")
    parser.add_argument("--run-id", default=None, help="Explicit run id. Default is timestamped.")
    parser.add_argument("--run-dir", type=Path, default=None, help="Directory for manifest files.")
    parser.add_argument("--stackup-id", default=None, help="Stackup id for manifest. Default uses layout metadata substrate.")
    args = parser.parse_args()
    profile = get_hfss_profile(args.profile)
    args.profile_id = args.profile_id if args.profile_id != "hfss3dlayout" else profile.name
    args.workspace_dir = args.workspace_dir or profile.workspace_dir or Path(r"D:\Work\ADS\SIMADS_EM_PAR\HFSS_VERDICT")
    args.version = args.version or profile.version or AEDT_VERSION
    args.non_graphical = profile.non_graphical if args.non_graphical is None else args.non_graphical
    if args.hidden_graphical:
        os.environ["SIMADS_AEDT_HIDDEN_GRAPHICAL"] = "1"
        os.environ["ANSYS_DISABLE_DISPLAY"] = "1"
    try:
        project = load_project_data(args.project_id, root=REPO_ROOT)
    except FileNotFoundError:
        project = {}
    args.device_id = args.device_id or project.get("primary_device_type") or "filter.interdigital"
    hfss = project.get("hfss", {})
    setup_args = hfss.get("setup_args", {})
    frequency = project.get("frequency", {})
    port_type = args.port_type or hfss.get("port_type") or "aedt-edge"
    args.route = args.route or ("custom" if port_type == "layout" else hfss.get("route") or profile.route or "custom")
    project_stackup = hfss.get("stackup_config") or project.get("stackup_config")
    args.stackup_config = args.stackup_config or (REPO_ROOT / project_stackup if project_stackup else profile.stackup_config)
    defaults = {
        "port_type": port_type,
        "gnd_boundary_mode": hfss.get("gnd_boundary_mode") or "em-boundary",
        "enable_design_intersection_check": hfss.get("enable_design_intersection_check"),
        "setup": hfss.get("setup") or "Setup_4to10G",
        "sweep": hfss.get("sweep") or "Sweep_4to10G_40pt",
        "start_ghz": setup_args.get("start_ghz", frequency.get("start_ghz") or 4.0),
        "stop_ghz": setup_args.get("stop_ghz", frequency.get("stop_ghz") or 10.0),
        "points": setup_args.get("points", 40),
        "adaptive_frequency_ghz": setup_args.get("adaptive_frequency_ghz", 7.0),
        "sweep_type": setup_args.get("sweep_type", "Interpolating"),
        "interpolation_tol_percent": setup_args.get("interpolation_tol_percent", 0.5),
        "interpolation_max_solutions": setup_args.get("interpolation_max_solutions", 120),
        "mesh_size_factor": setup_args.get("mesh_size_factor", 2.0),
    }
    for key, value in defaults.items():
        if getattr(args, key) is None:
            setattr(args, key, value)
    args._hfss_profile = profile
    apply_hfss_route_defaults(args)
    return args


def main() -> None:
    args = parse_args()
    stackup_config = stackup_config_from_args(args)
    layout = load_layout(args.layout)
    summary = collect_layout_summary(layout)
    manifest_context = SimulationRunContext(
        project_id=args.project_id,
        round_id=args.round_id or infer_round_id(args.layout, args.out_dir, args.project_name),
        candidate_id=default_candidate_id(layout, args),
        profile_id=args.profile_id,
        simulator="hfss3dlayout",
        run_id=args.run_id,
        run_dir=args.run_dir,
        device_id=args.device_id,
        pipeline_id=args.pipeline_id,
    )
    run_id = manifest_context.resolved_run_id()
    run_dir = manifest_context.resolved_run_dir(REPO_ROOT, run_id)
    if args.dry_run:
        print(
            json.dumps(
                hfss_dry_run_payload(
                    args,
                    layout,
                    summary=summary,
                    stackup_config=stackup_config,
                    manifest_context=manifest_context,
                    run_id=run_id,
                    run_dir=run_dir,
                ),
                ensure_ascii=False,
                indent=2,
            )
        )
        return
    started = time.monotonic()
    if args.write_manifest:
        args._lifecycle_event_log = run_dir / "hfss_lifecycle_events.jsonl"
        write_hfss_manifests(
            args,
            layout,
            run_id=run_id,
            run_dir=run_dir,
            status="running",
            stage="planned",
            elapsed_s=0.0,
        )
    try:
        result = run_hfss(args)
    except BaseException as exc:
        if args.write_manifest:
            write_hfss_manifests(
                args,
                layout,
                run_id=run_id,
                run_dir=run_dir,
                status="failed",
                stage="failed",
                elapsed_s=time.monotonic() - started,
                error=exc,
            )
        raise
    valid = (result.get("validation") or {}).get("passed", True)
    if args.write_manifest:
        manifest_paths = write_hfss_manifests(
            args,
            layout,
            run_id=run_id,
            run_dir=run_dir,
            status="completed" if valid else "failed",
            stage=completed_hfss_stage(args, result) if valid else "failed",
            elapsed_s=time.monotonic() - started,
            result=result,
        )
        result["run_id"] = run_id
        result["run_dir"] = str(run_dir)
        result["manifest_paths"] = {key: str(path) for key, path in manifest_paths.items()}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if not valid:
        raise SystemExit(1)


if __name__ == "__main__":
    main()


