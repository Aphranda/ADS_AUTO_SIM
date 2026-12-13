"""HFSS 3D Layout geometry builders."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from typing import Any

from simads.hfss.ports import (
    BOTTOM_LAYER,
    GROUND_PLANE,
    TOP_LAYER,
    net_for_shape,
    resolve_gnd_boundary,
)


@dataclass(frozen=True)
class GeometryBuildOptions:
    gnd_boundary_mode: str = "em-boundary"
    signal_layer: str = TOP_LAYER
    reference_ground_layer: str = BOTTOM_LAYER
    via_top_layer: str = TOP_LAYER
    via_bottom_layer: str = BOTTOM_LAYER
    ground_plane_name: str = GROUND_PLANE

    @classmethod
    def from_args(cls, args: argparse.Namespace) -> "GeometryBuildOptions":
        signal = str(getattr(args, "signal_layer", None) or TOP_LAYER)
        reference = str(getattr(args, "reference_ground_layer", None) or BOTTOM_LAYER)
        return cls(
            gnd_boundary_mode=str(getattr(args, "gnd_boundary_mode", "em-boundary")),
            signal_layer=signal,
            reference_ground_layer=reference,
            via_top_layer=str(getattr(args, "via_top_layer", None) or signal),
            via_bottom_layer=str(getattr(args, "via_bottom_layer", None) or reference),
            ground_plane_name=str(getattr(args, "ground_plane_name", None) or GROUND_PLANE),
        )


def _geometry_options(options: GeometryBuildOptions | argparse.Namespace) -> GeometryBuildOptions:
    if isinstance(options, GeometryBuildOptions):
        return options
    return GeometryBuildOptions.from_args(options)


def _shape_net(shape: dict[str, Any], name: str | None) -> str:
    metadata = shape.get("metadata")
    if isinstance(metadata, dict) and metadata.get("net"):
        return str(metadata["net"])
    return net_for_shape(name)


def _target_ground_layer(shape: dict[str, Any], geometry: GeometryBuildOptions) -> str:
    metadata = shape.get("metadata")
    if isinstance(metadata, dict):
        target = metadata.get("target_layer")
        if target and target != "reference_ground_layer":
            return str(target)
    return geometry.reference_ground_layer


def _mm(value: Any) -> str:
    return f"{float(value):.12g}mm"


def _resolve_layer(layer: Any, geometry: GeometryBuildOptions) -> str:
    """Map the layout JSON layer onto a stackup layer name.

    ``cond`` and the configured signal layer both mean "the signal layer";
    any other explicit layer name is used verbatim so multi-layer boards
    (top and bottom signal layers, inner planes) can be drawn from one JSON.
    """
    name = str(layer or "")
    if name in ("", "cond", geometry.signal_layer):
        return geometry.signal_layer
    return name


def _shape_layer(shape: dict[str, Any], geometry: GeometryBuildOptions) -> str:
    """Layer for one shape, honouring an explicit per-shape copper layer.

    Multi-signal-layer boards (e.g. a channel whose trace runs on L1 and L6 with
    vias through the whole stack) cannot express their layer in the generic
    ``cond`` layer. The layout generator therefore records the physical layer in
    ``metadata.copper_layer``; when present and not generic it wins over the
    single ``signal_layer`` fallback.
    """
    metadata = shape.get("metadata")
    explicit = ""
    if isinstance(metadata, dict):
        explicit = str(metadata.get("copper_layer") or "").strip()
    if explicit and explicit.lower() not in ("", "cond", "none"):
        return explicit
    return _resolve_layer(shape.get("layer"), geometry)


def _create_reference_ground_plane(app: Any, shape: dict[str, Any], geometry: GeometryBuildOptions) -> Any:
    layer = _target_ground_layer(shape, geometry)
    name = shape.get("name")
    if "points" in shape:
        return app.modeler.create_polygon(
            layer,
            [[float(x), float(y)] for x, y in shape["points"]],
            units="mm",
            name=name,
            net="GND",
        )
    return app.modeler.create_rectangle(
        layer,
        [_mm(shape["x"]), _mm(shape["y"])],
        [_mm(shape["w"]), _mm(shape["h"])],
        name=name,
        net="GND",
    )


def _has_explicit_reference_ground_plane(layout: dict[str, Any], geometry: GeometryBuildOptions) -> bool:
    for shape in layout.get("shapes", []):
        if not isinstance(shape, dict) or shape.get("kind") != "reference_ground_plane":
            continue
        if _target_ground_layer(shape, geometry) == geometry.reference_ground_layer:
            return True
    return False


def create_geometry(app: Any, layout: dict[str, Any], options: GeometryBuildOptions | argparse.Namespace) -> list[str]:
    geometry = _geometry_options(options)
    signal_layers = {"cond", geometry.signal_layer}
    names: list[str] = []
    metadata = layout.get("metadata", {})
    suppress_default_ground = bool(isinstance(metadata, dict) and metadata.get("suppress_default_reference_ground_plane"))
    boundary = None if suppress_default_ground else resolve_gnd_boundary(layout, geometry)
    failed: list[str] = []
    gnd = None
    ground_by_layer: dict[str, Any] = {}
    if boundary and not _has_explicit_reference_ground_plane(layout, geometry):
        gnd = app.modeler.create_rectangle(
            geometry.reference_ground_layer,
            [_mm(boundary["x"]), _mm(boundary["y"])],
            [_mm(boundary["w"]), _mm(boundary["h"])],
            name=geometry.ground_plane_name,
            net="GND",
        )
        if gnd:
            names.append(gnd.name)
            ground_by_layer[geometry.reference_ground_layer] = gnd
        else:
            failed.append(f"{geometry.ground_plane_name}@{geometry.reference_ground_layer}")
    for shape in layout.get("shapes", []):
        kind = shape.get("kind")
        layer = shape.get("layer")
        if layer == "EM_BOUNDARY" or kind == "boundary":
            continue
        if kind == "reference_ground_cutout":
            # Cutouts must be materialized by the layout generator as actual
            # ground-plane geometry. HFSS replacement only reloads layout
            # primitives and never applies candidate-level boolean edits.
            continue
        if kind == "reference_ground_plane":
            obj = _create_reference_ground_plane(app, shape, geometry)
            if obj:
                names.append(obj.name)
                ground_by_layer[_target_ground_layer(shape, geometry)] = obj
            else:
                failed.append(f"{shape.get('name')}@{_target_ground_layer(shape, geometry)}")
            continue
        name = shape.get("name")
        if kind == "rect" and layer:
            obj = app.modeler.create_rectangle(
                _shape_layer(shape, geometry),
                [_mm(shape["x"]), _mm(shape["y"])],
                [_mm(shape["w"]), _mm(shape["h"])],
                name=name,
                net=_shape_net(shape, name),
            )
            if obj:
                names.append(obj.name)
            else:
                failed.append(f"{name}@{_shape_layer(shape, geometry)}")
        elif kind == "polygon" and layer:
            obj = app.modeler.create_polygon(
                _shape_layer(shape, geometry),
                [[float(x), float(y)] for x, y in shape["points"]],
                units="mm",
                name=name,
                net=_shape_net(shape, name),
            )
            if obj:
                names.append(obj.name)
            else:
                failed.append(f"{name}@{_shape_layer(shape, geometry)}")
        elif kind == "via":
            pad_d = float(shape.get("pad_diameter") or shape.get("diameter"))
            via_d = float(shape.get("diameter") or pad_d)
            via_meta = shape.get("metadata") if isinstance(shape.get("metadata"), dict) else {}
            pad_layer = str(via_meta.get("copper_layer") or geometry.signal_layer)
            top_layer = str(via_meta.get("via_top_layer") or geometry.via_top_layer)
            bot_layer = str(via_meta.get("via_bottom_layer") or geometry.via_bottom_layer)
            pad = app.modeler.create_circle(
                pad_layer,
                _mm(shape["x"]),
                _mm(shape["y"]),
                _mm(pad_d / 2.0),
                name=f"{name}_pad",
                net=_shape_net(shape, name),
            )
            via = app.modeler.create_via(
                x=_mm(shape["x"]),
                y=_mm(shape["y"]),
                hole_diam=_mm(via_d),
                top_layer=top_layer,
                bot_layer=bot_layer,
                name=name,
                net=_shape_net(shape, name),
            )
            if pad:
                names.append(pad.name)
            else:
                failed.append(f"{name}_pad@{pad_layer}")
            if via:
                names.append(via.name)
            else:
                failed.append(f"{name}@{top_layer}:{bot_layer}")
    if isinstance(layout, dict):
        layout["_create_geometry_failures"] = failed
    return names


__all__ = ["GeometryBuildOptions", "create_geometry"]
