"""Build the parametric differential via-transition channel in AEDT HFSS.

The analytic plan comes from :mod:`simads.hfss.via_channel`; this script only
translates that plan into AEDT objects, using HFSS design variables so the
model stays parametric, then reads the solids back and cross-checks them
against the analytic plan.

Example::

    python tools/hfss/build_diff_via_channel.py \
        --spec projects/Diff_Via_Sim/model/diff_via_channel_spec.json \
        --project projects/Diff_Via_Sim/model/diff_via_channel.aedt \
        --out     projects/Diff_Via_Sim/model/diff_via_channel_build.json
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
SRC_ROOT = REPO_ROOT / "src"
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

from simads.hfss.aedt_startup import OperationLifecycle, apply_grpc_startup_compat  # noqa: E402
from simads.hfss.via_channel import (  # noqa: E402
    MIL_MM,
    Design,
    Spec,
    build_design,
    design_variables,
    summary,
)

apply_grpc_startup_compat()

AEDT_VERSION = "2026.1"
TOL_MM = 1e-4


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


def _ensure_material(hfss: Any, name: str, dk: float, df: float) -> str:
    """Create or refresh a dielectric material and return its name."""
    lib = hfss.materials
    mat = lib.material_keys.get(name)
    if mat is None:
        mat = lib.add_material(name)
    try:
        mat.permittivity = dk
    except Exception:
        pass
    try:
        mat.dielectric_loss_tangent = df
    except Exception:
        pass
    return mat.name


def _create_variables(hfss: Any, variables: dict[str, str]) -> dict[str, Any]:
    created: dict[str, Any] = {}
    for name, expr in variables.items():
        hfss[name] = expr
        created[name] = str(hfss[name])
    return created


def _create_solid(hfss: Any, prim: Any, copper: str, dielectric: str) -> Any:
    """Create one solid from its symbolic expression (fallback: analytic mm)."""
    mat = dielectric if prim.role == "dielectric" else (copper if prim.role in ("copper",) else "air")
    e = prim.expr
    if e and e.get("kind") == "box":
        obj = hfss.modeler.create_box(
            origin=list(e["origin"]),
            sizes=list(e["size"]),
            name=prim.name,
            material=mat,
        )
    elif e and e.get("kind") == "cylinder":
        obj = hfss.modeler.create_cylinder(
            orientation="Z",
            origin=list(e["origin"]),
            radius=e["radius"],
            height=e["height"],
            name=prim.name,
            material=mat,
        )
    else:  # pragma: no cover - only used if an expr is missing
        raise RuntimeError(f"no symbolic expression for {prim.name}")
    if not obj:
        raise RuntimeError(f"failed to create {prim.name}")
    return obj


def _build_ports(hfss: Any, design: Design) -> list[dict[str, Any]]:
    """Create the two wave-port sheets and their ports."""
    out: list[dict[str, Any]] = []
    for spec_port in design.ports:
        name = spec_port["name"]
        sheet_name = f"{name}_sheet"
        sheet = hfss.modeler.create_rectangle(
            orientation="YZ",
            origin=[spec_port["x_expr"], spec_port.get("y0_expr", "-Port_w/2"),
                    spec_port["z_expr"]],
            sizes=[spec_port.get("w_expr", "Port_w"), spec_port["height_expr"]],
            name=sheet_name,
        )
        if not sheet:
            raise RuntimeError(f"failed to create port sheet {sheet_name}")
        port = hfss.wave_port(
            assignment=sheet_name,
            reference=list(spec_port["references"]),
            name=name,
            renormalize=False,
            deembed=0,
        )
        bb = _normalize_bbox(sheet.bounding_box)
        expected = [[spec_port["x_mm"], spec_port["y_mm"][0], spec_port["z_mm"][0]],
                    [spec_port["x_mm"], spec_port["y_mm"][1], spec_port["z_mm"][1]]]
        delta = None
        if bb:
            delta = max(abs(bb[i][j] - expected[i][j]) for i in range(2) for j in range(3))
        out.append({
            "name": name,
            "sheet": sheet_name,
            "created": bool(port),
            "object": str(port),
            "bbox_mm": bb,
            "expected_bbox_mm": expected,
            "sheet_max_delta_mm": round(delta, 6) if delta is not None else None,
            "sheet_match": (delta is not None and delta <= TOL_MM),
        })
    return out


def _normalize_bbox(bb: Any) -> list[list[float]] | None:
    if bb is None:
        return None
    vals = list(bb)
    if len(vals) == 6 and all(isinstance(v, (int, float)) for v in vals):
        return [[float(vals[0]), float(vals[1]), float(vals[2])],
                [float(vals[3]), float(vals[4]), float(vals[5])]]
    if len(vals) >= 2 and hasattr(vals[0], "__len__"):
        return [[float(v) for v in vals[0]], [float(v) for v in vals[1]]]
    return None


def _list_terminals(hfss: Any) -> dict[str, list[str]]:
    """Return port name -> terminal names as reported by AEDT."""
    result: dict[str, list[str]] = {"port1": [], "port2": []}
    names: list[str] = []
    try:
        names = [str(t) for t in (hfss.oboundary.GetExcitationsOfType("Terminal") or [])]
    except Exception:
        names = []
    if not names:
        try:
            exc = hfss.odesign.GetChildObject("Excitations")
            for port in exc.GetChildNames() or []:
                for t in exc.GetChildObject(port).GetChildNames() or []:
                    names.append(str(t))
        except Exception:
            pass
    for n in names:
        if n.startswith("port1"):
            result.setdefault("port1", []).append(n)
        elif n.startswith("port2"):
            result.setdefault("port2", []).append(n)
        else:
            result.setdefault("other", []).append(n)
    return result


def _define_differential_pairs(hfss: Any, terminals: dict[str, list[str]]) -> list[dict[str, Any]]:
    pairs: list[dict[str, Any]] = []
    for port in ("port1", "port2"):
        names = terminals.get(port, [])
        if len(names) < 2:
            pairs.append({"port": port, "status": "skipped", "terminals": names})
            continue
        pos, neg = names[0], names[1]
        ok = hfss.set_differential_pair(
            assignment=pos,
            reference=neg,
            common_mode=f"Comm_{port}",
            differential_mode=f"Diff_{port}",
            common_reference=25,
            differential_reference=100,
        )
        pairs.append({"port": port, "positive": pos, "negative": neg, "ok": bool(ok)})
    return pairs


def _readback(hfss: Any, design: Design) -> list[dict[str, Any]]:
    """Read every solid back from AEDT and compare with the analytic plan."""
    rows: list[dict[str, Any]] = []
    # a united solid keeps only the first name, so its bbox no longer matches a
    # single plan primitive - mark it instead of reporting a false mismatch
    united = {op["objects"][0] for op in design.booleans if op.get("op") == "unite"}
    for obj in hfss.modeler.object_list:
        name = obj.name
        if name.endswith("_sheet"):
            continue
        try:
            bb = _normalize_bbox(obj.bounding_box)
        except Exception:
            bb = None
        row: dict[str, Any] = {
            "name": name,
            "material": obj.material_name,
            "volume_mm3": round(float(obj.volume), 6) if obj.volume is not None else None,
            "bbox_mm": [[round(v, 5) for v in p] for p in bb] if bb else None,
        }
        if name in united:
            row["united"] = True
            rows.append(row)
            continue
        try:
            plan = design.by_name(name)
            row["plan_bbox_mm"] = [
                [round(plan.x_lo, 5), round(plan.y_lo, 5), round(plan.z_lo, 5)],
                [round(plan.x_hi, 5), round(plan.y_hi, 5), round(plan.z_hi, 5)],
            ]
            if bb:
                deltas = [
                    abs(bb[0][i] - row["plan_bbox_mm"][0][i]) for i in range(3)
                ] + [abs(bb[1][i] - row["plan_bbox_mm"][1][i]) for i in range(3)]
                row["max_bbox_delta_mm"] = round(max(deltas), 6)
                row["bbox_match"] = max(deltas) <= TOL_MM
        except KeyError:
            row["plan_bbox_mm"] = None
            row["bbox_match"] = None
        rows.append(row)
    return rows


def _messages(app: Any) -> list[str]:
    try:
        desktop = app.odesktop
        project = app.project_name
        design = app.design_name
        msgs: list[str] = []
        for m in desktop.GetMessages(project, design, 0):
            msgs.append(str(m))
        return list(dict.fromkeys(msgs))[-40:]
    except Exception as exc:
        return [f"messages unavailable: {type(exc).__name__}: {exc}"]


# ---------------------------------------------------------------------------
# main flow
# ---------------------------------------------------------------------------


def build(args: argparse.Namespace) -> dict[str, Any]:
    started = time.monotonic()
    spec = Spec.load(args.spec)
    design = build_design(spec)
    plan = summary(design)
    if args.plan_only:
        # geometry plan without AEDT: the plotter needs the per-solid plan because
        # after the boolean unions the read-back bbox of a united solid spans every
        # layer it touches (a united trace+via showed up as one huge block).
        payload_plan = {
            "status": "plan_only",
            "spec": str(args.spec),
            "stage": design.stage,
            "port_scheme": design.port_scheme,
            "stub_mm": design.stub_mm,
            "bottom_layer": design.bottom_layer,
            "connector": design.connector,
            "plan": plan,
            "variables": design_variables(design),
            "plan_solids": [
                {"name": p.name, "kind": p.kind, "role": p.role,
                 "bbox_mm": [[round(p.x_lo, 5), round(p.y_lo, 5), round(p.z_lo, 5)],
                             [round(p.x_hi, 5), round(p.y_hi, 5), round(p.z_hi, 5)]]}
                for p in design.primitives
            ],
            "ports": [{"name": p["name"], "bbox_mm": [
                [p["x_mm"], p["y_mm"][0], p["z_mm"][0]],
                [p["x_mm"], p["y_mm"][1], p["z_mm"][1]]]} for p in design.ports],
        }
        if args.out is not None:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(json.dumps(payload_plan, ensure_ascii=False, indent=2,
                                           default=str), encoding="utf-8")
        return payload_plan

    project = args.project.resolve()
    project.parent.mkdir(parents=True, exist_ok=True)
    if args.fresh:
        # rebuild from scratch: AEDT otherwise reopens the previous design and
        # every object name collides, which breaks the boolean tool lookups
        for path in (project, project.with_suffix(".aedtresults")):
            if path.is_dir():
                for child in sorted(path.rglob("*"), reverse=True):
                    try:
                        child.unlink() if child.is_file() else child.rmdir()
                    except OSError:
                        pass
                try:
                    path.rmdir()
                except OSError:
                    pass
            elif path.exists():
                try:
                    path.unlink()
                except OSError:
                    pass
    lifecycle = OperationLifecycle("build_diff_via_channel", output=project.with_suffix(".events.jsonl"))

    payload: dict[str, Any] = {
        "status": "starting",
        "spec": str(args.spec),
        "project": str(project),
        "design": args.design,
        "version": args.version,
        "non_graphical": args.non_graphical,
        "plan": plan,
        "audit_status": "pass" if not plan["failed_checks"] else "fail",
    }

    from ansys.aedt.core import Hfss, settings  # imported late on purpose

    settings.use_grpc_apiexec = False
    settings.desktop_launch_timeout = max(getattr(settings, "desktop_launch_timeout", 0) or 0, 300)

    hfss = None
    try:
        with lifecycle.timed("launch_hfss"):
            hfss = Hfss(
                project=str(project),
                design=args.design,
                solution_type="Terminal",
                version=args.version,
                non_graphical=args.non_graphical,
                new_desktop=True,
                close_on_exit=False,
                remove_lock=True,
            )
        hfss.modeler.model_units = "mm"
        payload["solution_type"] = hfss.solution_type
        # normative semantics travel with every build record
        payload["stage"] = design.stage
        payload["port_scheme"] = design.port_scheme
        payload["connector"] = design.connector
        payload["stub_mm"] = design.stub_mm
        payload["bottom_layer"] = design.bottom_layer

        with lifecycle.timed("materials"):
            copper = "copper"
            dielectric = _ensure_material(
                hfss,
                str(spec.stackup["dielectric_material"]),
                float(spec.stackup["dielectric_dk"]),
                float(spec.stackup["dielectric_df"]),
            )
            payload["materials"] = {"copper": copper, "dielectric": dielectric}

        with lifecycle.timed("variables"):
            payload["variables"] = _create_variables(hfss, design_variables(design))

        with lifecycle.timed("geometry"):
            for prim in design.primitives:
                _create_solid(hfss, prim, copper, dielectric)
            payload["solid_count"] = len(design.primitives)

        with lifecycle.timed("booleans"):
            done: list[dict[str, Any]] = []
            for op in design.booleans:
                if op["op"] == "subtract":
                    ok = hfss.modeler.subtract(
                        op["target"], op["tools"], keep_originals=True
                    )
                    done.append({"op": "subtract", "target": op["target"], "ok": bool(ok)})
                elif op["op"] == "unite":
                    # copper that shares volume must be one solid, otherwise
                    # AEDT reports "Parts ... intersect" and the sweep/export fails
                    ok = hfss.modeler.unite(op["objects"])
                    done.append({"op": "unite", "objects": op["objects"], "ok": bool(ok)})
            # the drill/anti-pad tool solids must not survive into the solved model
            tool_names = [p.name for p in design.primitives if p.role in ("drill", "antipad")]
            removed = hfss.modeler.delete(tool_names)
            done.append({"op": "delete_tools", "count": len(tool_names), "ok": bool(removed)})
            payload["booleans"] = done

        if not args.skip_boundary:
            with lifecycle.timed("radiation_boundary"):
                rad = hfss.assign_radiation_boundary_to_objects("air_box")
                payload["radiation"] = str(rad)

        if not args.skip_ports:
            with lifecycle.timed("ports"):
                payload["ports"] = _build_ports(hfss, design)
            with lifecycle.timed("differential_pairs"):
                terminals = _list_terminals(hfss)
                payload["terminals"] = terminals
                payload["differential_pairs"] = _define_differential_pairs(hfss, terminals)

        with lifecycle.timed("setup_and_sweep"):
            setup = hfss.create_setup(
                name=args.setup,
                MaximumPasses=int(spec.raw["solve"]["max_passes"]),
                MinimumPasses=int(spec.raw["solve"]["min_passes"]),
                MinimumConvergedPasses=int(spec.raw["solve"]["min_iterations"]),
                MaxDeltaS=float(spec.raw["solve"]["max_delta_s"]),
                Frequency=f"{float(spec.raw['solve']['adaptive_frequency_ghz'])}GHz",
            )
            sweep_cfg = spec.raw["solve"]["sweep"]
            sweep = hfss.create_linear_count_sweep(
                setup=args.setup,
                unit="GHz",
                start_frequency=float(sweep_cfg["start_ghz"]),
                stop_frequency=float(sweep_cfg["stop_ghz"]),
                num_of_freq_points=int(sweep_cfg["points"]),
                name=args.sweep,
                save_fields=False,
                sweep_type="Interpolating",
                interpolation_tol=0.5,
                interpolation_max_solutions=80,
            )
            payload["setup"] = {"name": getattr(setup, "name", args.setup)}
            payload["sweep"] = {"name": getattr(sweep, "name", args.sweep)}

        with lifecycle.timed("validation_check"):
            try:
                payload["validation_check"] = bool(hfss.validate_full_design())
            except Exception as exc:
                payload["validation_check"] = f"error: {type(exc).__name__}: {exc}"

        with lifecycle.timed("readback"):
            rows = _readback(hfss, design)
            payload["solids"] = rows
            payload["readback"] = {
                "count": len(rows),
                "bbox_mismatch": [r["name"] for r in rows if r.get("bbox_match") is False],
                "missing_plan": [r["name"] for r in rows if r.get("plan_bbox_mm") is None],
            }

        with lifecycle.timed("save_project"):
            payload["saved"] = bool(hfss.save_project())

        payload["messages"] = _messages(hfss)
        payload["status"] = "ok"
        return payload
    except BaseException as exc:
        payload.update(
            {
                "status": "failed",
                "error_type": type(exc).__name__,
                "error": str(exc),
                "traceback": traceback.format_exc(),
                "messages": _messages(hfss) if hfss is not None else [],
            }
        )
        return payload
    finally:
        payload["elapsed_s"] = round(time.monotonic() - started, 1)
        payload["lifecycle"] = lifecycle.finish(status=payload.get("status", "failed"))
        if hfss is not None and not args.keep_open:
            try:
                hfss.release_desktop(close_projects=True, close_desktop=True)
                payload["desktop_released"] = True
            except Exception as exc:  # pragma: no cover
                payload["desktop_released"] = f"error: {exc}"
        if args.out is not None:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--spec", type=Path, required=True)
    ap.add_argument("--project", type=Path, required=True)
    ap.add_argument("--design", default="DiffViaChannel")
    ap.add_argument("--version", default=AEDT_VERSION)
    ap.add_argument("--setup", default="Setup_0to38G")
    ap.add_argument("--sweep", default="Sweep_0to38G_401pt")
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--non-graphical", action="store_true", default=True)
    ap.add_argument("--graphical", action="store_false", dest="non_graphical")
    ap.add_argument("--skip-ports", action="store_true")
    ap.add_argument("--skip-boundary", action="store_true")
    ap.add_argument("--plan-only", action="store_true",
                    help="write the geometry plan (per-solid bbox) without launching AEDT")
    ap.add_argument("--keep-open", action="store_true")
    ap.add_argument("--no-fresh", action="store_false", dest="fresh", default=True, help="reuse an already built project instead of deleting it")
    return ap.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    payload = build(args)
    print(json.dumps({k: payload.get(k) for k in (
        "status", "solution_type", "solid_count", "validation_check", "readback",
        "ports", "terminals", "differential_pairs", "error", "error_type", "elapsed_s",
    )}, ensure_ascii=False, indent=2, default=str))
    return 0 if payload.get("status") == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
