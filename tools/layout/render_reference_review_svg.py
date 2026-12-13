#!/usr/bin/env python3
"""Review sheet for the reference planes of the parametric DSP lanes.

One panel per (signal layer, reference layer) pair: the plane is drawn as a filled
extent with its layer name and size, the lane copper on top, so the plane rule can
be inspected visually.

Usage:
    python tools/layout/render_reference_review_svg.py \
        --layout projects/dsp_cpwg_baseline/baseline_param/dsp_top_with_refs_layout.json \
        --layout projects/dsp_cpwg_baseline/baseline_param/dsp_l4_art_with_refs_layout.json \
        --out-svg .../reference_review.svg --out-png .../reference_review.png
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np


def panels(layout: dict) -> list[dict]:
    signal = (layout.get("metadata") or {}).get("signal_layer") or "?"
    refs = (layout.get("metadata") or {}).get("reference_layers") or []
    shapes = layout.get("shapes", [])
    copper = [s for s in shapes if "points" in s]
    planes = [s for s in shapes if s.get("kind") == "reference_ground_plane"]
    return [{"signal": signal, "ref": s["layer"], "plane": s,
             "copper": copper, "all": len(planes)} for s in planes]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--layout", type=Path, action="append", required=True)
    ap.add_argument("--out-svg", type=Path, required=True)
    ap.add_argument("--out-png", type=Path, default=None)
    args = ap.parse_args(argv)

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon, Rectangle

    data = [json.loads(p.read_text(encoding="utf-8")) for p in args.layout]
    panes = [p for d in data for p in panels(d)]
    n = len(panes)
    ncols = 2
    nrows = (n + ncols - 1) // ncols
    fig, axes = plt.subplots(nrows, ncols, figsize=(7.2 * ncols, 6.6 * nrows), dpi=150,
                             squeeze=False)
    flat = axes.ravel()
    for ax in flat[n:]:
        ax.axis("off")
    for ax, pane in zip(flat, panes):
        pl = pane["plane"]
        ax.add_patch(Rectangle((pl["x"], pl["y"]), pl["w"], pl["h"],
                               facecolor="#dfe3e8", edgecolor="#5b6168", lw=1.4,
                               alpha=0.85, zorder=0))
        for sh in pane["copper"]:
            side = str(sh["name"]).rsplit("_", 1)[-1]
            color = "#d62728" if side == "N" else "#1f77b4"
            ax.add_patch(Polygon([(p[0], p[1]) for p in sh["points"]], closed=True,
                                 facecolor=color, edgecolor=color, lw=0.2,
                                 ls="--" if side == "N" else "-", alpha=0.95, zorder=2))
        ax.text(pl["x"] + pl["w"] / 2, pl["y"] + pl["h"] - 1.2,
                f"{pl['layer']}  ({pl['w']:.1f} x {pl['h']:.1f} mm)",
                ha="center", va="top", fontsize=11, color="#2b2f33", zorder=3)
        ax.set_title(f"signal layer {pane['signal']}  →  reference {pane['ref']}"
                     f"   [{pane['all']} plane(s) for this signal layer]", fontsize=10)
        ax.set_xlim(pl["x"] - 1.5, pl["x"] + pl["w"] + 1.5)
        ax.set_ylim(pl["y"] - 1.5, pl["y"] + pl["h"] + 1.5)
        ax.set_aspect("equal")
        ax.grid(True, color="#f0f0f0", lw=0.5)
        ax.tick_params(labelsize=7)
        ax.set_xlabel("x (mm)", fontsize=8)
        ax.set_ylabel("y (mm)", fontsize=8)
    fig.suptitle("Reference planes for the parametric DSP lanes "
                 "(plane extent = lane copper bbox + 1.5 mm)", fontsize=14)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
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
