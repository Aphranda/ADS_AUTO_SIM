#!/usr/bin/env python3
"""Export structured CPWG layout JSON files to millimeter-coordinate DXF."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from simads.exporters.dxf import write_dxf  # noqa: E402
from simads.geometry import Boundary, Layout, Polygon, Rect, Via  # noqa: E402


def _shape_from_dict(data: dict[str, Any]) -> Boundary | Polygon | Rect | Via:
    kind = str(data.get("kind", ""))
    if kind == "boundary":
        return Boundary(
            name=str(data["name"]),
            layer=str(data.get("layer", "EM_BOUNDARY")),
            x=float(data["x"]),
            y=float(data["y"]),
            w=float(data["w"]),
            h=float(data["h"]),
            kind="boundary",
            metadata=dict(data.get("metadata") or {}),
        )
    if kind in {"rect", "reference_ground_cutout", "reference_ground_plane"}:
        return Rect(
            name=str(data["name"]),
            layer=str(data["layer"]),
            x=float(data["x"]),
            y=float(data["y"]),
            w=float(data["w"]),
            h=float(data["h"]),
            kind=kind,
            metadata=dict(data.get("metadata") or {}),
        )
    if kind == "polygon":
        return Polygon(
            name=str(data["name"]),
            layer=str(data["layer"]),
            points=[(float(point[0]), float(point[1])) for point in data["points"]],
            metadata=dict(data.get("metadata") or {}),
        )
    if kind == "via":
        pad_diameter = data.get("pad_diameter")
        return Via(
            name=str(data["name"]),
            layer="pcvia1",
            x=float(data["x"]),
            y=float(data["y"]),
            diameter=float(data["diameter"]),
            pad_diameter=float(pad_diameter) if pad_diameter is not None else None,
            pad_layer="cond" if pad_diameter is not None else None,
            metadata=dict(data.get("metadata") or {}),
        )
    raise ValueError(f"unsupported layout shape kind for DXF export: {kind!r}")


def load_layout(path: Path) -> Layout:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if data.get("units") != "mm":
        raise ValueError(f"layout units must be mm: {path}")
    shapes = [_shape_from_dict(shape) for shape in data.get("shapes", [])]
    return Layout(
        layout_id=str(data["layout_id"]),
        units="mm",
        shapes=shapes,
        metadata=dict(data.get("metadata") or {}),
    )


def export(path: Path, output: Path | None = None) -> Path:
    layout = load_layout(path)
    target = output or path.with_suffix(".dxf")
    write_dxf(target, layout, coord_scale=1.0, insunits=4)
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("layouts", nargs="+", type=Path, help="Structured *_layout.json files")
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=None,
        help="Optional output directory; defaults to the source JSON directory",
    )
    args = parser.parse_args()

    for layout_path in args.layouts:
        output = None if args.out_dir is None else args.out_dir / layout_path.with_suffix(".dxf").name
        print(export(layout_path.resolve(), output.resolve() if output else None))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
