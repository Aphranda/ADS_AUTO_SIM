#!/usr/bin/env python3
"""Render a layout JSON to SVG with the repository's own exporter.

This is the renderer the sub-projects already use (`simads.exporters.svg.write_svg`),
so the picture matches the style of the TLF50 layouts (filled metal, coloured
layers, ports, dimensions) instead of the hairline DXF sketch.

Layer mapping (review colours): signal nets -> "signal", metal grounds -> "gnd",
boundary -> "boundary", vias -> "via".

Usage:
    python tools/layout/render_layout_svg.py --layout <layout.json> --out <svg>
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "tools/layout"))

from simads.exporters.svg import write_svg          # noqa: E402
from simads.geometry import Layout, Port            # noqa: E402
from export_layout_dxf import _shape_from_dict      # noqa: E402


def review_layout(data: dict) -> Layout:
    shapes = []
    for shape in data.get("shapes", []):
        kind = str(shape.get("kind", ""))
        item = dict(shape)
        name = str(shape.get("name", "")).lower()
        if kind in ("rect", "polygon"):
            if "trace" in name or "signal" in name or str(shape.get("net", "")).startswith("SIG"):
                item["layer"] = "signal"
            elif "gnd" in name or "ground" in name:
                item["layer"] = "gnd"
        shapes.append(_shape_from_dict(item))
    ports = [Port(**p) for p in data.get("ports", [])]
    meta = dict(data.get("metadata") or {})
    return Layout(layout_id=meta.get("layout_id", "layout"), shapes=shapes,
                  ports=ports, metadata=meta)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--layout", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--width-px", type=int, default=1200)
    ap.add_argument("--title", default=None)
    args = ap.parse_args(argv)

    import json

    data = json.loads(args.layout.read_text(encoding="utf-8"))
    layout = review_layout(data)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    write_svg(args.out, layout, title=args.title or data.get("layout_id"),
              width_px=args.width_px, padding=0.5)
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
