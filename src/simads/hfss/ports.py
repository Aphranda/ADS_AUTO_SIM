"""HFSS 3D Layout port and GND-reference helpers."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

TOP_LAYER = "TOP"
BOTTOM_LAYER = "GND"
GROUND_PLANE = "hfss_ground_plane"
RECT_EDGE_BY_SIDE = {"top": 0, "left": 1, "bottom": 2, "right": 3}


def signal_layer(args: argparse.Namespace) -> str:
    return str(getattr(args, "signal_layer", None) or TOP_LAYER)


def reference_ground_layer(args: argparse.Namespace) -> str:
    return str(getattr(args, "reference_ground_layer", None) or BOTTOM_LAYER)


def via_top_layer(args: argparse.Namespace) -> str:
    return str(getattr(args, "via_top_layer", None) or signal_layer(args))


def via_bottom_layer(args: argparse.Namespace) -> str:
    return str(getattr(args, "via_bottom_layer", None) or reference_ground_layer(args))


def ground_plane_name(args: argparse.Namespace | None = None) -> str:
    if args is None:
        return GROUND_PLANE
    return str(getattr(args, "ground_plane_name", None) or GROUND_PLANE)


def original_boundary(layout: dict[str, Any]) -> dict[str, Any]:
    boundary = next((s for s in layout.get("shapes", []) if s.get("kind") == "boundary"), None)
    if not boundary:
        raise ValueError("Layout boundary is required")
    return boundary


def resolve_gnd_boundary(layout: dict[str, Any], args: argparse.Namespace) -> dict[str, Any]:
    boundary = dict(original_boundary(layout))
    if args.gnd_boundary_mode == "em-boundary":
        return boundary
    p1 = find_port(layout, 1)
    p2 = find_port(layout, 2)
    left = min(float(p1["x"]), float(p2["x"]))
    right = max(float(p1["x"]), float(p2["x"]))
    if left >= right:
        raise ValueError(f"Invalid port-edge GND boundary: left={left:g}, right={right:g}")
    metadata = layout.get("metadata", {})
    if not isinstance(metadata, dict):
        metadata = {}
    params = metadata.get("parameters", {})
    if not isinstance(params, dict):
        params = {}
    extend_left = max(
        0.0,
        float(metadata.get("reference_ground_extend_left_mm") or params.get("reference_ground_extend_left_mm") or 0.0),
    )
    extend_right = max(
        0.0,
        float(metadata.get("reference_ground_extend_right_mm") or params.get("reference_ground_extend_right_mm") or 0.0),
    )
    source_x0 = float(boundary["x"])
    source_x1 = source_x0 + float(boundary["w"])
    left = max(source_x0, left - extend_left)
    right = min(source_x1, right + extend_right)
    boundary["x"] = left
    boundary["w"] = right - left
    boundary.setdefault("metadata", {})
    boundary["metadata"] = dict(boundary["metadata"])
    boundary["metadata"]["gnd_boundary_mode"] = args.gnd_boundary_mode
    boundary["metadata"]["source_boundary"] = "em_boundary"
    boundary["metadata"]["reference_ground_extend_left_mm"] = extend_left
    boundary["metadata"]["reference_ground_extend_right_mm"] = extend_right
    return boundary


def find_shape(layout: dict[str, Any], name: str) -> dict[str, Any]:
    for shape in layout.get("shapes", []):
        if shape.get("name") == name:
            return shape
    raise ValueError(f"Layout shape not found: {name}")


def find_port(layout: dict[str, Any], number: int) -> dict[str, Any]:
    for port in layout.get("ports", []):
        if int(port.get("number", -1)) == number:
            return port
    raise ValueError(f"Layout port P{number} not found")


def shape_bounds(shape: dict[str, Any]) -> tuple[float, float, float, float]:
    if shape.get("kind") in {"rect", "boundary"}:
        x0 = float(shape["x"])
        y0 = float(shape["y"])
        return x0, y0, x0 + float(shape["w"]), y0 + float(shape["h"])
    points = shape.get("points")
    if points:
        xs = [float(point[0]) for point in points]
        ys = [float(point[1]) for point in points]
        return min(xs), min(ys), max(xs), max(ys)
    raise ValueError(f"Cannot infer bounds for shape: {shape.get('name')}")


def nearest_rect_side(bounds: tuple[float, float, float, float], x: float, y: float) -> str:
    x0, y0, x1, y1 = bounds
    distances = {
        "left": abs(x - x0),
        "bottom": abs(y - y0),
        "right": abs(x - x1),
        "top": abs(y - y1),
    }
    return min(distances, key=distances.get)


def infer_port_edge(layout: dict[str, Any], primitive: str, port_number: int) -> tuple[int, str]:
    port = find_port(layout, port_number)
    shape = find_shape(layout, primitive)
    side = nearest_rect_side(shape_bounds(shape), float(port["x"]), float(port["y"]))
    return RECT_EDGE_BY_SIDE[side], side


def infer_reference_edge(layout: dict[str, Any], port_number: int) -> tuple[int, str]:
    port = find_port(layout, port_number)
    boundary = next((s for s in layout.get("shapes", []) if s.get("kind") == "boundary"), None)
    if not boundary:
        return 0, "left"
    side = nearest_rect_side(shape_bounds(boundary), float(port["x"]), float(port["y"]))
    return RECT_EDGE_BY_SIDE[side], side


def infer_pin_ports(layout: dict[str, Any]) -> dict[str, Any]:
    input_feed = find_shape(layout, "input_feed")
    output_feed = find_shape(layout, "output_feed")
    p1 = {
        "name": "Port1",
        "x": float(input_feed["x"]),
        "y": float(input_feed["y"]),
        "rotation": 0.0,
        "anchor": "input_feed lower-left outside endpoint",
    }
    p2 = {
        "name": "Port2",
        "x": float(output_feed["x"]) + float(output_feed["w"]),
        "y": float(output_feed["y"]),
        "rotation": 180.0,
        "anchor": "output_feed lower-right outside endpoint",
    }
    return {"p1": p1, "p2": p2}


def default_port_reference_name(layer: str = BOTTOM_LAYER, primitive: str = GROUND_PLANE) -> str:
    return f"GND:{layer}:{primitive}"


def port_reference_name(args: argparse.Namespace) -> str:
    return args.port_reference_name or default_port_reference_name(reference_ground_layer(args), ground_plane_name(args))


def set_excitation_property(app: Any, port_name: str, name: str, value: Any) -> bool:
    try:
        properties = set(app.modeler.oeditor.GetProperties("EM Design", f"Excitations:{port_name}"))
    except Exception:
        properties = set()
    if properties and name not in properties:
        return False
    try:
        app.modeler.oeditor.SetPropertyValue("EM Design", f"Excitations:{port_name}", name, value)
        return True
    except Exception:
        try:
            return bool(
                app.modeler.change_property(
                    assignment=f"Excitations:{port_name}",
                    name=name,
                    value=value,
                    aedt_tab="EM Design",
                )
            )
        except Exception:
            return False


def schematic_iport_names(app: Any) -> list[str]:
    try:
        editor = app.odesign.SetActiveEditor("SchematicEditor")
        return [str(item) for item in editor.GetAllPorts()]
    except Exception:
        return []


def select_schematic_iports_by_name(existing_ports: list[str], port_names: list[str]) -> list[str]:
    requested = {str(name) for name in port_names}
    selected: list[str] = []
    for port in existing_ports:
        for name in requested:
            if port == f"IPort@{name}" or port.startswith(f"IPort@{name};"):
                selected.append(port)
    return selected


def delete_schematic_iports_by_name(app: Any, port_names: list[str]) -> dict[str, Any]:
    if not port_names:
        return {"requested": [], "selected": [], "deleted": False}
    requested = {str(name) for name in port_names}
    editor = app.odesign.SetActiveEditor("SchematicEditor")
    before = [str(item) for item in editor.GetAllPorts()]
    selected = select_schematic_iports_by_name(before, list(requested))
    if not selected:
        return {"requested": sorted(requested), "before": before, "selected": [], "deleted": False}
    result = editor.Delete(["NAME:Selections", "Selections:=", selected])
    after = [str(item) for item in editor.GetAllPorts()]
    return {
        "requested": sorted(requested),
        "before": before,
        "selected": selected,
        "delete_result": str(result),
        "after": after,
        "deleted": True,
    }


def hfss_gap_port_template(args: argparse.Namespace) -> dict[str, Any]:
    return {
        "hfss_type": "Gap",
        "orientation": "Vertical",
        "layer_alignment": "Upper",
        "horizontal_extent_factor": float(args.port_horizontal_extent_factor),
        "vertical_extent_factor": float(args.port_vertical_extent_factor),
        "radial_extent_factor": float(args.port_radial_extent_factor),
        "pec_launch_width": args.port_pec_launch_width,
        "reference_name": port_reference_name(args),
    }


def pin_gap_port_template(args: argparse.Namespace) -> dict[str, Any]:
    return hfss_gap_port_template(args)


def apply_pin_gap_port_template(app: Any, port: Any, args: argparse.Namespace) -> dict[str, bool]:
    return {key: False for key in pin_gap_port_template(args)}


def normalize_created_port_name(app: Any, created_port: Any, desired_name: str) -> str:
    port_name = getattr(created_port, "name", str(created_port))
    if port_name == desired_name:
        return desired_name
    if not port_name or port_name == "False":
        return desired_name
    set_excitation_property(app, port_name, "Port", desired_name)
    return desired_name


def apply_gap_edge_port_template(app: Any, port_name: str, args: argparse.Namespace) -> dict[str, bool]:
    return {"created_as_edge_port": bool(port_name), "edb_property_patch_after_save": True}


def apply_aedt_edge_gap_port_template(app: Any, port_name: str, args: argparse.Namespace) -> dict[str, bool]:
    template = hfss_gap_port_template(args)
    updates = {
        "HFSS Type": template["hfss_type"],
        "Orientation": template["orientation"],
        "Layer Alignment": template["layer_alignment"],
        "Horizontal Extent Factor": str(template["horizontal_extent_factor"]),
        "Vertical Extent Factor": str(template["vertical_extent_factor"]),
        "Radial Extent Factor": str(template["radial_extent_factor"]),
        "PEC Launch Width": template["pec_launch_width"],
        "Renormalize": True,
        "Renormalize Impedance": "50ohm",
        "DeembedParasiticPortInductance": False,
    }
    return {name: set_excitation_property(app, port_name, name, value) for name, value in updates.items()}


def apply_port_post_processing(port: Any, edb: Any, *, renormalize: bool = True, deembed: bool = True) -> dict[str, Any]:
    pp = port.core.port_post_processing_prop
    pp.do_renormalize = renormalize
    pp.do_deembed = deembed
    pp.renormalization_impedance = edb.value(50.0)
    pp.voltage_magnitude = edb.value(1.0)
    port.core.port_post_processing_prop = pp
    return read_port_post_processing(port)


def read_port_post_processing(port: Any) -> dict[str, Any]:
    pp = port.core.port_post_processing_prop
    return {
        "do_renormalize": bool(getattr(pp, "do_renormalize", False)),
        "do_deembed": bool(getattr(pp, "do_deembed", False)),
        "renormalization_impedance": edb_float(getattr(pp, "renormalization_impedance", 0.0)),
        "voltage_magnitude": edb_float(getattr(pp, "voltage_magnitude", 0.0)),
    }


def meters(value_mm: float) -> float:
    return value_mm * 1e-3


def edb_float(value: Any) -> float:
    raw = getattr(value, "value", value)
    return float(raw)


def edb_primitive_bbox(primitive: Any) -> tuple[float, float, float, float]:
    bbox_attr = getattr(primitive, "bbox")
    bbox = bbox_attr() if callable(bbox_attr) else bbox_attr
    return edb_float(bbox[0]), edb_float(bbox[1]), edb_float(bbox[2]), edb_float(bbox[3])


def edb_net_name(primitive: Any) -> str:
    return str(getattr(primitive, "net_name", None) or getattr(getattr(primitive, "net", None), "name", "") or "")


def edb_layer_name(primitive: Any) -> str:
    return str(getattr(primitive, "layer_name", "") or getattr(getattr(primitive, "layer", None), "name", "") or "")


def bbox_match_error(actual: tuple[float, float, float, float], expected: tuple[float, float, float, float]) -> float:
    return sum(abs(a - b) for a, b in zip(actual, expected))


def find_edb_primitive_by_shape(edb: Any, shape: dict[str, Any], layer: str, net: str, *, tol_m: float = 2e-6) -> Any:
    x0, y0, x1, y1 = shape_bounds(shape)
    expected = (meters(x0), meters(y0), meters(x1), meters(y1))
    matches: list[tuple[float, Any, tuple[float, float, float, float]]] = []
    for primitive in edb.modeler.primitives:
        if edb_layer_name(primitive) != layer or edb_net_name(primitive) != net:
            continue
        try:
            bbox = edb_primitive_bbox(primitive)
        except Exception:
            continue
        error = bbox_match_error(bbox, expected)
        matches.append((error, primitive, bbox))
    if not matches:
        raise ValueError(f"No EDB primitive found for layer={layer}, net={net}, shape={shape.get('name')}")
    matches.sort(key=lambda item: item[0])
    if matches[0][0] > tol_m:
        raise ValueError(
            f"Best EDB primitive bbox mismatch for {shape.get('name')}: error={matches[0][0]:.6g}m, "
            f"expected={expected}, actual={matches[0][2]}"
        )
    return matches[0][1]


def edge_midpoint_from_side(shape: dict[str, Any], side: str) -> list[float]:
    x0, y0, x1, y1 = shape_bounds(shape)
    if side == "left":
        return [meters(x0), meters((y0 + y1) / 2.0)]
    if side == "right":
        return [meters(x1), meters((y0 + y1) / 2.0)]
    if side == "bottom":
        return [meters((x0 + x1) / 2.0), meters(y0)]
    if side == "top":
        return [meters((x0 + x1) / 2.0), meters(y1)]
    raise ValueError(f"Unsupported edge side: {side}")


def reference_point_on_gnd_boundary(boundary: dict[str, Any], signal_point_m: list[float], ref_side: str) -> list[float]:
    x0, y0, x1, y1 = shape_bounds(boundary)
    sx, sy = signal_point_m
    if ref_side == "left":
        return [meters(x0), sy]
    if ref_side == "right":
        return [meters(x1), sy]
    if ref_side == "bottom":
        return [sx, meters(y0)]
    if ref_side == "top":
        return [sx, meters(y1)]
    raise ValueError(f"Unsupported reference side: {ref_side}")


def create_gap_edge_ports_in_edb(edb_path: Path, layout: dict[str, Any], args: argparse.Namespace) -> dict[str, Any]:
    from ansys.aedt.core import Edb

    template = hfss_gap_port_template(args)
    edges = resolve_port_edges(layout, args.p1_edge, args.p2_edge, args.p1_ref_edge, args.p2_ref_edge)
    input_feed = find_shape(layout, "input_feed")
    output_feed = find_shape(layout, "output_feed")
    boundary = resolve_gnd_boundary(layout, args)

    status: dict[str, Any] = {"edb": str(edb_path), "ports": {}, "port_edges": edges}
    edb = Edb(str(edb_path), version=args.version, isreadonly=False)
    try:
        signal_ref = [
            ("Port1", input_feed, "IN", edges["p1_side"], edges["p1_ref_side"]),
            ("Port2", output_feed, "OUT", edges["p2_side"], edges["p2_ref_side"]),
        ]
        gnd_primitive = find_edb_primitive_by_shape(edb, boundary, reference_ground_layer(args), "GND")
        for port_name, signal_shape, signal_net, signal_side, ref_side in signal_ref:
            if port_name in edb.ports:
                edb.ports[port_name].delete()
            signal_primitive = find_edb_primitive_by_shape(edb, signal_shape, signal_layer(args), signal_net)
            terminal_point = edge_midpoint_from_side(signal_shape, signal_side)
            reference_point = reference_point_on_gnd_boundary(boundary, terminal_point, ref_side)
            created = edb.excitation_manager.create_edge_port_on_polygon(
                polygon=signal_primitive,
                reference_polygon=gnd_primitive,
                terminal_point=terminal_point,
                reference_point=reference_point,
                port_name=port_name,
                port_impedance=50.0,
                force_circuit_port=False,
            )
            port = edb.ports.get(port_name)
            if not port:
                status["ports"][port_name] = {"created": bool(created), "patched": False, "reason": "missing_after_create"}
                continue
            props = port._hfss_port_property
            props.hfss_type = template["hfss_type"]
            props.orientation = template["orientation"]
            props.layer_alignment = template["layer_alignment"]
            props.horizontal_extent_factor = template["horizontal_extent_factor"]
            props.vertical_extent_factor = template["vertical_extent_factor"]
            props.radial_extent_factor = template["radial_extent_factor"]
            props.pec_launch_width = template["pec_launch_width"]
            props.reference_name = template["reference_name"]
            port._hfss_port_property = props
            port.is_circuit_port = False
            post_processing = apply_port_post_processing(port, edb)
            status["ports"][port_name] = {
                "created": bool(created),
                "patched": True,
                "type": type(port).__name__,
                "terminal_type": str(getattr(port, "terminal_type", "")),
                "boundary_type": str(getattr(port, "boundary_type", "")),
                "is_circuit_port": bool(getattr(port, "is_circuit_port", False)),
                "terminal_point_m": terminal_point,
                "reference_point_m": reference_point,
                "reference_mode": "same_axis_projection_to_gnd_boundary",
                "post_processing": post_processing,
                "hfss": props.to_hfss_string(),
            }
        status["saved"] = bool(edb.save())
    finally:
        edb.close()
    return status


def patch_gap_ports_in_edb(edb_path: Path, args: argparse.Namespace) -> dict[str, Any]:
    from ansys.aedt.core import Edb

    template = hfss_gap_port_template(args)
    status: dict[str, Any] = {"edb": str(edb_path), "ports": {}}
    edb = Edb(str(edb_path), version=args.version, isreadonly=False)
    try:
        for port_name in ("Port1", "Port2"):
            port = edb.ports.get(port_name)
            if not port:
                status["ports"][port_name] = {"patched": False, "reason": "missing"}
                continue
            props = port._hfss_port_property
            before = {
                "type": type(port).__name__,
                "terminal_type": str(getattr(port, "terminal_type", "")),
                "boundary_type": str(getattr(port, "boundary_type", "")),
                "is_circuit_port": bool(getattr(port, "is_circuit_port", False)),
                "pec_launch_width": props.pec_launch_width,
                "reference_name": props.reference_name,
            }
            port.is_circuit_port = False
            props.hfss_type = template["hfss_type"]
            props.orientation = template["orientation"]
            props.layer_alignment = template["layer_alignment"]
            props.horizontal_extent_factor = template["horizontal_extent_factor"]
            props.vertical_extent_factor = template["vertical_extent_factor"]
            props.radial_extent_factor = template["radial_extent_factor"]
            props.pec_launch_width = template["pec_launch_width"]
            props.reference_name = template["reference_name"]
            port._hfss_port_property = props
            post_processing = apply_port_post_processing(port, edb)
            status["ports"][port_name] = {
                "patched": True,
                "before": before,
                "after": {
                    "type": type(port).__name__,
                    "terminal_type": str(getattr(port, "terminal_type", "")),
                    "boundary_type": str(getattr(port, "boundary_type", "")),
                    "is_circuit_port": bool(getattr(port, "is_circuit_port", False)),
                    "pec_launch_width": props.pec_launch_width,
                    "reference_name": props.reference_name,
                    "post_processing": post_processing,
                },
            }
        status["saved"] = bool(edb.save())
    finally:
        edb.close()
    return status


def patch_pin_gap_ports_in_edb(edb_path: Path, args: argparse.Namespace) -> dict[str, Any]:
    return patch_gap_ports_in_edb(edb_path, args)


def project_edb_path(project: Path) -> Path:
    return project.with_suffix(".aedb")


def net_for_shape(name: str | None) -> str:
    if not name:
        return "SIG"
    if name.startswith("input_"):
        return "IN"
    if name.startswith("output_"):
        return "OUT"
    if name.startswith("resonator_") or name.startswith("ground_via_"):
        return "GND"
    return "SIG"


def resolve_port_edges(
    layout: dict[str, Any],
    p1_edge: int | None,
    p2_edge: int | None,
    p1_ref_edge: int | None,
    p2_ref_edge: int | None,
) -> dict[str, Any]:
    inferred_p1_edge, p1_side = infer_port_edge(layout, "input_feed", 1)
    inferred_p2_edge, p2_side = infer_port_edge(layout, "output_feed", 2)
    inferred_p1_ref_edge, p1_ref_side = infer_reference_edge(layout, 1)
    inferred_p2_ref_edge, p2_ref_side = infer_reference_edge(layout, 2)
    return {
        "p1_edge": inferred_p1_edge if p1_edge is None else p1_edge,
        "p2_edge": inferred_p2_edge if p2_edge is None else p2_edge,
        "p1_ref_edge": inferred_p1_ref_edge if p1_ref_edge is None else p1_ref_edge,
        "p2_ref_edge": inferred_p2_ref_edge if p2_ref_edge is None else p2_ref_edge,
        "p1_side": p1_side,
        "p2_side": p2_side,
        "p1_ref_side": p1_ref_side,
        "p2_ref_side": p2_ref_side,
    }


def resolve_layout_port_plan(layout: dict[str, Any], args: argparse.Namespace) -> dict[str, Any]:
    """Resolve solver attachments explicitly declared by the layout producer."""
    if layout.get("units", "mm") != "mm":
        raise ValueError("HFSS layout coordinates must be in mm")
    ports = layout.get("ports", [])
    if not ports:
        raise ValueError("Layout-driven ports require a nonempty ports list")
    names: set[str] = set()
    numbers: set[int] = set()
    plan = []
    skipped = set(getattr(args, "skip_port_number", []))
    for port in ports:
        name = str(port["name"])
        number = int(port["number"])
        if name in names or number in numbers:
            raise ValueError(f"Duplicate layout port name or number: {name}, {number}")
        names.add(name)
        numbers.add(number)
        attachment = dict(port.get("metadata", {}).get("hfss", {}))
        kind = attachment.get("type")
        if kind not in {"edge-gap", "pin-gap", "wave"}:
            raise ValueError(f"Port {name} requires metadata.hfss.type (edge-gap, pin-gap or wave)")
        if kind != "pin-gap":
            shape = find_shape(layout, attachment["primitive"])
            points = shape.get("points")
            edge = int(attachment["edge"])
            count = len(points) if shape.get("kind") == "polygon" and points else 0
            if shape.get("kind") == "rect":
                count = 4
            if not 0 <= edge < count:
                raise ValueError(f"Invalid edge {edge} on {shape['name']} for {name}")
            attachment["edge"] = edge
        plan.append({
            **attachment,
            "name": name,
            "number": number,
            "x": float(port["x"]),
            "y": float(port["y"]),
            "rotation": float(port.get("orientation_deg", 0.0)),
            "reference_layer": str(attachment.get("reference_layer") or reference_ground_layer(args)),
            "signal_layer": str(attachment.get("signal_layer") or signal_layer(args)),
            "skipped": number in skipped,
        })
    pairs = layout.get("metadata", {}).get("hfss", {}).get("differential_pairs", [])
    for pair in pairs:
        if pair["positive"] not in names or pair["negative"] not in names or pair["positive"] == pair["negative"]:
            raise ValueError(f"Invalid differential pair: {pair}")
    return {"ports": plan, "differential_pairs": pairs}


def create_layout_ports(app: Any, layout: dict[str, Any], args: argparse.Namespace) -> tuple[list[str], dict[str, Any]]:
    plan = resolve_layout_port_plan(layout, args)
    created = []
    for port in plan["ports"]:
        if port.get("reference_primitive") and port.get("ref_edge") is not None:
            # wave port between two conductors: this is the binding that works in
            # AEDT 3D Layout (proven by tools/hfss/build_diff_via_pcb.py)
            before = set(app.port_list)
            try:
                app.create_wave_port_from_two_conductors(
                    assignment=[port["primitive"], port["reference_primitive"]],
                    edge_numbers=[int(port["edge"]), int(port["ref_edge"])],
                )
            except Exception as exc:  # noqa: BLE001
                raise RuntimeError(f"Port {port['name']}: two-conductor wave port failed: "
                                   f"{type(exc).__name__}: {exc}")
            new = sorted(set(app.port_list) - before)
            if not new:
                raise RuntimeError(f"Port {port['name']}: no excitation created")
            if new[0] != port["name"]:
                try:
                    app.modeler.oeditor.ChangeProperty([
                        "NAME:AllTabs",
                        ["NAME:Geometry3DAttributeTab",
                         ["NAME:PropServers", f"Excitations:{new[0]}"],
                         ["NAME:ChangedProps", ["NAME:Name", "Value:=", port["name"]]]],
                    ])
                except Exception:  # noqa: BLE001
                    pass
            created.append(port["name"])
            continue
        if port.get("reference_primitive"):
            # bind the port to the trace polygon AND the reference plane polygon
            # (an app-level edge port leaves the port on its own net -> open)
            created.append(_create_bound_gap_port(app, port, args))
            continue
        if port["skipped"]:
            continue
        if port["type"] == "pin-gap":
            boundary = app.create_pin_port(
                name=port["name"], x=port["x"], y=port["y"], rotation=port["rotation"],
                top_layer=port["signal_layer"], bottom_layer=port["reference_layer"],
            )
        else:
            boundary = app.create_edge_port(
                port["primitive"], port["edge"],
                is_circuit_port=False, is_wave_port=port["type"] == "wave",
            )
        if not boundary:
            raise RuntimeError(f"Failed to create layout port {port['name']}")
        actual_name = getattr(boundary, "name", port["name"])
        if actual_name != port["name"]:
            boundary.name = port["name"]
        if port["type"] == "edge-gap":
            apply_aedt_edge_gap_port_template(app, port["name"], args)
        editor = app.modeler.oeditor
        server = f"Excitations:{port['name']}"
        available = set(editor.GetProperties("EM Design", server))
        port["readback"] = {
            key: editor.GetPropertyValue("EM Design", server, key)
            for key in ("HFSS Type", "Reference", "Orientation", "Pad Port Layer", "Port")
            if key in available
        }
        expected_type = "Wave" if port["type"] == "wave" else "Gap"
        if port["readback"].get("HFSS Type") != expected_type:
            raise RuntimeError(f"Port {port['name']} did not read back as {expected_type}: {port['readback']}")
        if expected_type == "Gap":
            reference = str(port["readback"].get("Reference", ""))
            if not reference.startswith(f"{port['reference_layer']}:"):
                raise RuntimeError(f"Port {port['name']} reference mismatch: {port['readback']}")
        created.append(port["name"])
    actual_ports = set(app.port_list)
    if not set(created).issubset(actual_ports):
        raise RuntimeError(f"Port readback mismatch: expected {created}, got {sorted(actual_ports)}")
    for pair in plan["differential_pairs"]:
        if pair["positive"] in created and pair["negative"] in created:
            if not app.set_differential_pair(
                pair["positive"], pair["negative"],
                differential_mode=pair.get("name"),
                common_mode=pair.get("common_name"),
                differential_reference=float(pair.get("differential_reference_ohm", 100.0)),
                common_reference=float(pair.get("common_reference_ohm", 25.0)),
            ):
                raise RuntimeError(f"Failed to set differential pair {pair}")
    plan["created_port_numbers"] = [port["number"] for port in plan["ports"] if not port["skipped"]]
    return created, plan


def _create_bound_gap_port(app: Any, port: dict[str, Any], args: argparse.Namespace) -> str:
    """Create one gap port bound to a signal polygon and a reference polygon."""
    edb = app.modeler.edb
    name = port["name"]
    if name in edb.ports:
        edb.ports[name].delete()
    sig = next((p for p in edb.modeler.primitives if p.name == port["primitive"]), None)
    ref = next((p for p in edb.modeler.primitives if p.name == port["reference_primitive"]), None)
    if sig is None or ref is None:
        raise RuntimeError(f"Port {name}: primitive/reference not found in EDB "
                           f"({port['primitive']} / {port['reference_primitive']})")
    # terminal point = midpoint of the declared edge; reference point = centre of
    # the reference polygon
    bbox = sig.bbox()
    x0, y0, x1, y1 = (bbox[0], bbox[1], bbox[2], bbox[3])
    edge = int(port["edge"])
    if edge == 1:       # left
        terminal = ((x0 + x1) / 2.0 if False else x0, (y0 + y1) / 2.0)
    elif edge == 3:     # right
        terminal = (x1, (y0 + y1) / 2.0)
    elif edge == 0:     # bottom
        terminal = ((x0 + x1) / 2.0, y0)
    else:               # top
        terminal = ((x0 + x1) / 2.0, y1)
    rb = ref.bbox()
    reference = ((rb[0] + rb[2]) / 2.0, (rb[1] + rb[3]) / 2.0)
    created = edb.excitation_manager.create_edge_port_on_polygon(
        polygon=sig,
        reference_polygon=ref,
        terminal_point=[terminal[0], terminal[1]],
        reference_point=[reference[0], reference[1]],
        port_name=name,
        port_impedance=50.0,
        force_circuit_port=False,
    )
    if not created or name not in edb.ports:
        raise RuntimeError(f"Port {name}: create_edge_port_on_polygon failed")
    template = hfss_gap_port_template(args)
    props = edb.ports[name]._hfss_port_property
    props.hfss_type = template["hfss_type"]
    props.orientation = template["orientation"]
    props.layer_alignment = template["layer_alignment"]
    props.horizontal_extent_factor = template["horizontal_extent_factor"]
    props.vertical_extent_factor = template["vertical_extent_factor"]
    props.radial_extent_factor = template["radial_extent_factor"]
    edb.ports[name]._hfss_port_property = props
    return name


def create_ports(app: Any, layout: dict[str, Any], args: argparse.Namespace) -> tuple[list[str], dict[str, Any]]:
    if args.port_type == "layout":
        return create_layout_ports(app, layout, args)
    created: list[str] = []
    edges = resolve_port_edges(layout, args.p1_edge, args.p2_edge, args.p1_ref_edge, args.p2_ref_edge)
    skip_port_numbers = {int(item) for item in getattr(args, "skip_port_number", [])}
    create_p1 = 1 not in skip_port_numbers
    create_p2 = 2 not in skip_port_numbers
    if args.port_type == "edge-gap":
        p1 = None
        p2 = None
        edges["edge_gap_template"] = {
            "p1": {"created_after_save_by_pyedb": True},
            "p2": {"created_after_save_by_pyedb": True},
            "reference_name": port_reference_name(args),
            "pec_launch_width": args.port_pec_launch_width,
            "reference_primitive": ground_plane_name(args),
        }
    elif args.port_type == "pin-gap":
        pin_ports = infer_pin_ports(layout)
        p1 = (
            app.create_pin_port(
                name=pin_ports["p1"]["name"],
                x=pin_ports["p1"]["x"],
                y=pin_ports["p1"]["y"],
                rotation=pin_ports["p1"]["rotation"],
                top_layer=signal_layer(args),
                bottom_layer=reference_ground_layer(args),
            )
            if create_p1
            else None
        )
        p2 = (
            app.create_pin_port(
                name=pin_ports["p2"]["name"],
                x=pin_ports["p2"]["x"],
                y=pin_ports["p2"]["y"],
                rotation=pin_ports["p2"]["rotation"],
                top_layer=signal_layer(args),
                bottom_layer=reference_ground_layer(args),
            )
            if create_p2
            else None
        )
        edges["pin_ports"] = pin_ports
        edges["pin_gap_template"] = {
            "p1": apply_pin_gap_port_template(app, p1, args) if p1 else {},
            "p2": apply_pin_gap_port_template(app, p2, args) if p2 else {},
            "reference_name": port_reference_name(args),
            "pec_launch_width": args.port_pec_launch_width,
        }
    elif args.port_type == "aedt-edge":
        p1 = app.create_edge_port("input_feed", edges["p1_edge"], is_circuit_port=False) if create_p1 else None
        p2 = app.create_edge_port("output_feed", edges["p2_edge"], is_circuit_port=False) if create_p2 else None
        edge_ports = {
            "reference_primitive": None,
            "reference_name": port_reference_name(args),
            "is_circuit_port": False,
            "p1": {},
            "p2": {},
        }
        if p1:
            edge_ports["p1"] = apply_aedt_edge_gap_port_template(app, getattr(p1, "name", str(p1)), args)
        if p2:
            edge_ports["p2"] = apply_aedt_edge_gap_port_template(app, getattr(p2, "name", str(p2)), args)
        edges["aedt_edge_template"] = edge_ports
    elif args.port_type == "wave":
        p1 = app.create_wave_port("input_feed", edges["p1_edge"]) if create_p1 else None
        p2 = app.create_wave_port("output_feed", edges["p2_edge"]) if create_p2 else None
    else:
        reference = ground_plane_name(args) if args.reference_ground_ports else None
        p1 = (
            app.create_edge_port(
                "input_feed",
                edges["p1_edge"],
                is_circuit_port=True,
                reference_primitive=reference,
                reference_edge_number=edges["p1_ref_edge"],
            )
            if create_p1
            else None
        )
        p2 = (
            app.create_edge_port(
                "output_feed",
                edges["p2_edge"],
                is_circuit_port=True,
                reference_primitive=reference,
                reference_edge_number=edges["p2_ref_edge"],
            )
            if create_p2
            else None
        )
    edges["created_port_numbers"] = [number for number, enabled in ((1, create_p1), (2, create_p2)) if enabled]
    edges["skipped_port_numbers"] = sorted(skip_port_numbers)
    for port in (p1, p2):
        if port:
            created.append(getattr(port, "name", str(port)))
    return created, edges


__all__ = [
    "BOTTOM_LAYER",
    "GROUND_PLANE",
    "TOP_LAYER",
    "create_gap_edge_ports_in_edb",
    "create_ports",
    "default_port_reference_name",
    "delete_schematic_iports_by_name",
    "edge_midpoint_from_side",
    "find_port",
    "find_shape",
    "ground_plane_name",
    "net_for_shape",
    "patch_gap_ports_in_edb",
    "patch_pin_gap_ports_in_edb",
    "port_reference_name",
    "project_edb_path",
    "reference_ground_layer",
    "reference_point_on_gnd_boundary",
    "resolve_gnd_boundary",
    "resolve_layout_port_plan",
    "resolve_port_edges",
    "schematic_iport_names",
    "shape_bounds",
    "signal_layer",
    "select_schematic_iports_by_name",
    "via_bottom_layer",
    "via_top_layer",
]
