#!/usr/bin/env python3
"""Redraw the core differential lines 1:1 from their parameter JSON.

The parameter file (``layout/lanes_param/*.json``) stores, for every pair
segment, the exact copper outline plus its width/gap/length; filling those
outlines reproduces the original SVG geometry 1:1 without touching the EDB.

Usage:
    python tools/layout/render_lane_params_svg.py \
        --param projects/dsp_cpwg_baseline/layout/lanes_param/dsp_top_lanes_param.json \
        --out-svg .../board_diff_pairs_TOP_params.svg --out-png .../...png
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

P_COLOR = "#1f77b4"
N_COLOR = "#d62728"


def draw(param: dict[str, Any], out_svg: Path, out_png: Path | None, title: str | None) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.patches import Polygon, Rectangle

    pairs = param.get("pairs", [])
    xs: list[float] = []
    ys: list[float] = []
    for rec in pairs:
        for seg in rec["segments"]:
            for p in seg["outline"]:
                xs.append(p[0])
                ys.append(p[1])
    if not xs:
        raise SystemExit("no geometry in the parameter file")
    x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
    pad = 0.05 * max(x1 - x0, y1 - y0)
    fig, ax = plt.subplots(figsize=(9.5, 9.5), dpi=170)
    ax.add_patch(Rectangle((x0 - pad, y0 - pad), (x1 - x0) + 2 * pad, (y1 - y0) + 2 * pad,
                           facecolor="#f6f7f9", edgecolor="#9aa0a6", lw=1.0, ls="--", zorder=0))
    for rec in pairs:
        for seg in rec["segments"]:
            color = N_COLOR if seg["side"] == "N" else P_COLOR
            ax.add_patch(Polygon([(p[0], p[1]) for p in seg["outline"]], closed=True,
                                 facecolor=color, edgecolor=color, lw=0.3,
                                 ls="--" if seg["side"] == "N" else "-",
                                 alpha=0.95, zorder=3))
    refs = ", ".join(param.get("reference_layers") or [])
    ax.set_title((title or f"{param.get('signal_layer')} differential lines redrawn from parameters")
                 + f"\n{len(pairs)} pairs | width {sorted({r['width_mm'] for r in pairs})} mm "
                   f"| reference {refs}", fontsize=10)
    ax.set_xlim(x0 - pad, x1 + pad)
    ax.set_ylim(y0 - pad, y1 + pad)
    ax.set_aspect("equal")
    ax.grid(True, color="#efefef", lw=0.5)
    ax.set_xlabel("x (mm)", fontsize=8)
    ax.set_ylabel("y (mm)", fontsize=8)
    ax.tick_params(labelsize=7)
    handles = [Line2D([0], [0], color=P_COLOR, lw=3, label="P (solid)"),
               Line2D([0], [0], color=N_COLOR, lw=3, ls="--", label="N (dashed)")]
    ax.legend(handles=handles, loc="upper right", frameon=False, fontsize=9)
    fig.tight_layout()
    out_svg.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_svg, format="svg", bbox_inches="tight")
    print("wrote", out_svg)
    if out_png:
        fig.savefig(out_png, bbox_inches="tight")
        print("wrote", out_png)
    plt.close(fig)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--param", type=Path, action="append", required=True)
    ap.add_argument("--out-svg", type=Path, required=True)
    ap.add_argument("--out-png", type=Path, default=None)
    ap.add_argument("--title", default=None)
    args = ap.parse_args(argv)
    if len(args.param) != 1:
        raise SystemExit("one --param per sheet (run it once per layer)")
    param = json.loads(args.param[0].read_text(encoding="utf-8"))
    draw(param, args.out_svg, args.out_png, args.title)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
