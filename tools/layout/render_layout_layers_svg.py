#!/usr/bin/env python3
"""Render generated layout JSON files (rebuilt geometry) to a multi-panel SVG.

Unlike the EDB renderers this one reads the *generated* layout JSON, i.e. the
geometry the code will hand to HFSS: traces, their coplanar ground and the
reference planes that were rebuilt for them.

One panel per input file. Shape names drive the styling:

* ``board_outline``             -> dashed board frame
* ``reference_ground_plane_*``  -> filled reference plane (label = its layer)
* ``gnd_coplanar_*``            -> signal-layer coplanar ground
* ``trace_p`` / ``trace_n``     -> the differential pair (P solid, N dashed)

Usage:
    python tools/layout/render_layout_layers_svg.py \\
        --layout a.json --layout b.json --out-svg x.svg --out-png x.png
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

PLANE_FILL = "#d7dbe1"
PLANE_EDGE = "#8f959c"
COPLANAR_FILL = "#e8ebef"
TRACE_P = "#1f77b4"
TRACE_N = "#d62728"


def bounds(shapes: list[dict[str, Any]]):
    for s in shapes:
        if s.get("name") == "board_outline":
            return (float(s["x"]), float(s["y"]), float(s["x"]) + float(s["w"]),
                    float(s["y"]) + float(s["h"]))
    xs, ys = [], []
    for s in shapes:
        if "points" in s:
            for p in s["points"]:
                xs.append(float(p[0]))
                ys.append(float(p[1]))
        elif "x" in s:
            xs += [float(s["x"]), float(s["x"]) + float(s.get("w", 0))]
            ys += [float(s["y"]), float(s["y"]) + float(s.get("h", 0))]
    return (min(xs), min(ys), max(xs), max(ys))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--layout", type=Path, action="append", required=True)
    ap.add_argument("--out-svg", type=Path, required=True)
    ap.add_argument("--out-png", type=Path, default=None)
    ap.add_argument("--title", default="Rebuilt reference planes for the core differential lines")
    args = ap.parse_args(argv)

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.patches import Rectangle

    n = len(args.layout)
    fig, axes = plt.subplots(1, n, figsize=(6.4 * n, 6.0), dpi=160, squeeze=False)
    for ax, path in zip(axes[0], args.layout):
        layout = json.loads(path.read_text(encoding="utf-8"))
        shapes = layout.get("shapes", [])
        x0, y0, x1, y1 = bounds(shapes)
        pad = 2.0
        labels = []
        for s in shapes:
            name = str(s.get("name", ""))
            layer = str(s.get("layer", ""))
            if "points" in s or s.get("kind") == "polygon":
                continue
            x, y, w, h = float(s["x"]), float(s["y"]), float(s.get("w", 0)), float(s.get("h", 0))
            if name == "board_outline" or s.get("kind") == "boundary":
                ax.add_patch(Rectangle((x, y), w, h, fill=False, ec="#9aa0a6", lw=1.2, ls="--", zorder=0))
            elif s.get("kind") == "reference_ground_plane":
                ax.add_patch(Rectangle((x, y), w, h, fc=PLANE_FILL, ec=PLANE_EDGE, lw=0.9,
                                       alpha=0.75, zorder=1))
                labels.append((layer, x + w / 2, y + h / 2))
            elif name.startswith("gnd_coplanar"):
                ax.add_patch(Rectangle((x, y), w, h, fc=COPLANAR_FILL, ec=PLANE_EDGE, lw=0.5,
                                       alpha=0.95, zorder=2))
            elif name.startswith("trace"):
                color = TRACE_N if name.endswith("_n") else TRACE_P
                ls = "--" if name.endswith("_n") else "-"
                ax.add_patch(Rectangle((x, y), w, h, fc=color, ec=color, lw=0.5, ls=ls,
                                       alpha=0.98, zorder=3))
        for layer, cx, cy in labels:
            ax.text(cx, cy, layer, ha="center", va="center", fontsize=8, color="#4a4f55", zorder=4)
        meta = layout.get("metadata") or {}
        params = meta.get("params") or {}
        sig = params.get("layer") or (shapes[2].get("layer") if len(shapes) > 2 else "")
        refs = [l for l, _, _ in labels]
        ax.set_title(f"{layout.get('layout_id', path.stem)}\n"
                     f"signal {sig}  |  rebuilt references: {', '.join(refs) or '-'}", fontsize=10)
        ax.set_xlim(x0 - pad, x1 + pad)
        ax.set_ylim(y0 - pad, y1 + pad)
        ax.set_aspect("equal")
        ax.grid(True, color="#f2f2f2", lw=0.5)
        ax.tick_params(labelsize=7)
        ax.set_xlabel("x (mm)", fontsize=8)
        ax.set_ylabel("y (mm)", fontsize=8)
    handles = [Line2D([0], [0], color=PLANE_FILL, lw=8, label="rebuilt reference plane"),
               Line2D([0], [0], color=COPLANAR_FILL, lw=8, label="coplanar ground (signal layer)"),
               Line2D([0], [0], color=TRACE_P, lw=3, label="trace P (solid)"),
               Line2D([0], [0], color=TRACE_N, lw=3, ls="--", label="trace N (dashed)")]
    fig.legend(handles=handles, loc="lower center", ncol=4, frameon=False, fontsize=10)
    fig.suptitle(args.title, fontsize=14)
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
