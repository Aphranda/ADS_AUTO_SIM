#!/usr/bin/env python3
"""Rebuild reference planes around the *real* extracted differential lines.

The extracted per-pair geometry lives in the board EDB (real routed polygons).
This tool keeps that geometry and rebuilds, in code, the copper each line is
referenced to:

* TOP layer line      -> TOP coplanar copper + L2_GND plane
* inner layer line    -> own layer coplanar copper + upper + lower plane
                         (L4_ART -> L3_GND and L5_GND, L6_SIG -> L5_GND and L7_GND)

Output: one layout JSON per signal layer (real trace polygons + rebuilt reference
planes) plus a single SVG sheet.

pyedb opens the ``.aedb`` read-only; AEDT is never started.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
_HERE = Path(__file__).resolve().parent

REFERENCE_MAP = {
    "TOP": ["L2_GND"],
    "BOTTOM": ["L7_GND"],
    "L4_ART": ["L3_GND", "L5_GND"],
    "L6_SIG": ["L5_GND", "L7_GND"],
}


def _helper(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


rp = _helper("rp", _HERE / "render_edb_core_pairs_svg.py")


def build_layer_layout(layer: str, items: list[dict[str, Any]], margin_mm: float,
                       stackup_id: str | None = None,
                       aedb_source: str | None = None) -> dict[str, Any]:
    """Layout JSON: the real trace polygons of one layer + rebuilt reference planes."""
    shapes: list[dict[str, Any]] = []
    xs: list[float] = []
    ys: list[float] = []
    for it in items:
        if it.get("points"):
            pts = [[round(p[0] * 1e3, 6), round(p[1] * 1e3, 6)] for p in it["points"]]
            xs += [p[0] for p in pts]
            ys += [p[1] for p in pts]
            shapes.append({
                "kind": "polygon", "layer": "cond", "name": f"trace_{it['pair']}_{it['side']}",
                "points": pts,
                "metadata": {"net": f"{it['pair']}_{it['side']}", "role": "trace",
                             "copper_layer": layer, "source": "extracted_from_aedb"},
            })
        elif it.get("bbox"):
            b = [v * 1e3 for v in it["bbox"]]
            xs += [b[0], b[2]]
            ys += [b[1], b[3]]
            shapes.append({
                "kind": "rect", "layer": "cond", "name": f"trace_{it['pair']}_{it['side']}",
                "x": round(b[0], 6), "y": round(b[1], 6),
                "w": round(b[2] - b[0], 6), "h": round(b[3] - b[1], 6),
                "metadata": {"net": f"{it['pair']}_{it['side']}", "role": "trace",
                             "copper_layer": layer, "source": "extracted_from_aedb"},
            })
    if not xs:
        return {}
    x0, y0, x1, y1 = min(xs) - margin_mm, min(ys) - margin_mm, max(xs) + margin_mm, max(ys) + margin_mm
    shapes.insert(0, {
        "kind": "boundary", "layer": "EM_BOUNDARY", "name": "board_outline",
        "x": round(x0 - 1.0, 6), "y": round(y0 - 1.0, 6),
        "w": round((x1 - x0) + 2.0, 6), "h": round((y1 - y0) + 2.0, 6),
    })
    for ref in REFERENCE_MAP.get(layer, []):
        shapes.append({
            "kind": "reference_ground_plane", "layer": ref,
            "name": f"reference_ground_plane_{ref.lower()}",
            "x": round(x0, 6), "y": round(y0, 6),
            "w": round(x1 - x0, 6), "h": round(y1 - y0, 6),
            "metadata": {"net": "GND", "role": "reference_plane",
                         "copper_layer": ref, "rebuilt": True},
        })
    return {
        "units": "mm",
        "kind": "baseline",
        "source": str(aedb_source) if aedb_source else None,
        "extracted_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "layout_id": f"dsp_{layer.lower()}_lanes_rebuilt",
        "layers": [{"name": "cond", "purpose": "metal"},
                   {"name": "EM_BOUNDARY", "purpose": "drawing"}],
        "shapes": shapes,
        "ports": [],
        "metadata": {
            "kind": "baseline",
            "stackup_id": stackup_id,
            "generator": "tools/layout/rebuild_lane_reference_layout.py",
            "signal_layer": layer,
            "reference_layers": REFERENCE_MAP.get(layer, []),
            "note": "trace polygons are the real extracted geometry; reference planes are rebuilt",
        },
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--aedb", type=Path, required=True)
    ap.add_argument("--params", type=Path, default=None)
    ap.add_argument("--from-phy", type=Path, default=None)
    ap.add_argument("--exclude-pairs", default="")
    ap.add_argument("--margin-mm", type=float, default=1.0)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--out-svg", type=Path, required=True)
    ap.add_argument("--out-png", type=Path, default=None)
    args = ap.parse_args(argv)

    if args.from_phy:
        pair_nets = rp.load_phy_nets(args.from_phy)
    elif args.params:
        pair_nets = rp.load_core_nets(args.params, None)
    else:
        raise SystemExit("either --from-phy or --params is required")
    for name in (n.strip() for n in args.exclude_pairs.split(",") if n.strip()):
        pair_nets.pop(name, None)

    items, frame = rp.collect(args.aedb, pair_nets)
    by_layer: dict[str, list[dict[str, Any]]] = {}
    for it in items:
        by_layer.setdefault(it.get("layer") or "", []).append(it)
    print("layers with lines:", {k: len(v) for k, v in by_layer.items()})

    args.out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for layer, layer_items in sorted(by_layer.items()):
        if layer not in REFERENCE_MAP:
            print(f"skip {layer}: not a signal layer in REFERENCE_MAP")
            continue
        layout = build_layer_layout(layer, layer_items, args.margin_mm,
                                    aedb_source=str(args.aedb))
        if not layout:
            continue
        path = args.out_dir / f"{layout['layout_id']}.json"
        path.write_text(json.dumps(layout, ensure_ascii=False, indent=2), encoding="utf-8")
        written.append(path)
        print(f"wrote {path}  ({len(layout['shapes'])} shapes, "
              f"refs={layout['metadata']['reference_layers']})")

    # sheet
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.patches import Polygon, Rectangle

    layouts = [json.loads(p.read_text(encoding="utf-8")) for p in written]
    n = len(layouts)
    fig, axes = plt.subplots(1, max(n, 1), figsize=(6.6 * max(n, 1), 6.4), dpi=160, squeeze=False)
    for ax, layout in zip(axes[0], layouts):
        shapes = layout["shapes"]
        for s in shapes:
            if s.get("kind") == "boundary":
                ax.add_patch(Rectangle((float(s["x"]), float(s["y"])), float(s["w"]), float(s["h"]),
                                       fill=False, ec="#9aa0a6", lw=1.2, ls="--", zorder=0))
            elif s.get("kind") == "reference_ground_plane":
                ax.add_patch(Rectangle((float(s["x"]), float(s["y"])), float(s["w"]), float(s["h"]),
                                       fc="#d7dbe1", ec="#8f959c", lw=0.9, alpha=0.7, zorder=1))
                ax.text(float(s["x"]) + float(s["w"]) / 2, float(s["y"]) + float(s["h"]) / 2,
                        s["layer"], ha="center", va="center", fontsize=8, color="#4a4f55", zorder=2)
            elif s.get("kind") == "polygon":
                side = str(s["name"]).rsplit("_", 1)[-1]
                color = "#d62728" if side == "N" else "#1f77b4"
                ax.add_patch(Polygon([[p[0], p[1]] for p in s["points"]], closed=True,
                                     fc=color, ec=color, lw=0.35,
                                     ls="--" if side == "N" else "-", zorder=3))
        meta = layout["metadata"]
        pairs = sorted({str(s["name"]).split("_")[1] + "_" + str(s["name"]).rsplit("_", 1)[-1]
                        for s in shapes if s.get("kind") in ("polygon", "rect")
                        and str(s.get("name", "")).startswith("trace_")})
        ax.set_title(f"{meta['signal_layer']}: real extracted trace polygons\n"
                     f"rebuilt reference: {', '.join(meta['reference_layers']) or '-'}", fontsize=10)
        ax.set_aspect("equal")
        ax.grid(True, color="#f2f2f2", lw=0.5)
        ax.tick_params(labelsize=7)
        ax.set_xlabel("x (mm)", fontsize=8)
        ax.set_ylabel("y (mm)", fontsize=8)
        ax.autoscale_view()
    handles = [Line2D([0], [0], color="#d7dbe1", lw=8, label="rebuilt reference plane"),
               Line2D([0], [0], color="#1f77b4", lw=3, label="extracted trace P (solid)"),
               Line2D([0], [0], color="#d62728", lw=3, ls="--", label="extracted trace N (dashed)")]
    fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False, fontsize=10)
    fig.suptitle("DSP core differential lines (real extracted geometry) with rebuilt reference planes",
                 fontsize=14)
    fig.tight_layout(rect=(0, 0.05, 1, 0.94))
    args.out_svg.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.out_svg, format="svg", bbox_inches="tight")
    print("wrote", args.out_svg)
    if args.out_png:
        fig.savefig(args.out_png, bbox_inches="tight")
        print("wrote", args.out_png)
    plt.close(fig)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
