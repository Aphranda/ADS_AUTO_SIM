#!/usr/bin/env python3
"""Draw a multi-layer fabrication sheet from the DSP board EDB.

One SVG contains one panel per layer that has to be built (TOP, inner planes,
L4_ART, BOTTOM...). In each panel:

* the **complete reference plane** of that layer is drawn as a light grey copper
  area (bounding box of every GND/VCC primitive on that layer),
* the **core differential pairs** that run on that layer are drawn on top in
  colour (P solid, N dashed).

pyedb opens the ``.aedb`` read-only; AEDT is never started.

Usage:
    python tools/layout/render_edb_layers_svg.py \
        --aedb "D:/Work/DSP/Data/800G_87803_1291434/800G_87803_1291434-24.1.aedb" \
        --params projects/dsp_cpwg_baseline/evidence/board_param_layout.json \
        --exclude-pairs DIFFPAIR1,DIFFPAIR21,DIFFPAIR24,DIFFPAIR25 \
        --out-svg projects/dsp_cpwg_baseline/evidence/board_layers.svg \
        --out-png projects/dsp_cpwg_baseline/evidence/board_layers.png
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

_HERE = Path(__file__).resolve().parent


def _load_helper():
    spec = importlib.util.spec_from_file_location("rp", _HERE / "render_edb_core_pairs_svg.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


rp = _load_helper()

LAYER_ORDER = ["TOP", "L2_GND", "L3_GND", "L4_ART", "L5_GND", "L6_SIG", "L7_GND", "BOTTOM"]
POWER_PREFIXES = ("VCC", "RGL", "CL_V", "LN_V", "VDD", "P1V", "P0V")


def is_plane_net(net: str) -> bool:
    upper = net.upper()
    return net == "GND" or upper.startswith(POWER_PREFIXES)


def collect_layers(aedb: Path, pair_nets: dict[str, dict[str, str]]):
    from ansys.aedt.core import Edb

    net_to_pair: dict[str, tuple[str, str]] = {}
    for pid, side in pair_nets.items():
        if side.get("positive"):
            net_to_pair[side["positive"]] = (pid, "P")
        if side.get("negative"):
            net_to_pair[side["negative"]] = (pid, "N")

    edb = Edb(str(aedb), version="2026.1", isreadonly=True)
    layers: dict[str, dict[str, Any]] = {}
    frame = None
    try:
        for p in edb.modeler.primitives:
            layer = p.layer.name if getattr(p, "layer", None) else ""
            net = p.net.name if getattr(p, "net", None) else ""
            try:
                bb = p.bbox
            except Exception:  # noqa: BLE001
                bb = None
            if bb:
                frame = bb if frame is None else [min(frame[0], bb[0]), min(frame[1], bb[1]),
                                                  max(frame[2], bb[2]), max(frame[3], bb[3])]
            entry = layers.setdefault(layer, {"planes": [], "pairs": []})
            if net in net_to_pair:
                pid, side = net_to_pair[net]
                outline = rp.path_outline(p)
                if len(outline) >= 3:
                    entry["pairs"].append({"pair": pid, "side": side, "points": outline})
                elif bb:
                    entry["pairs"].append({"pair": pid, "side": side, "bbox": bb})
            elif is_plane_net(net) and bb:
                entry["planes"].append(bb)
    finally:
        edb.close()
    return layers, frame


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--aedb", type=Path, required=True)
    ap.add_argument("--params", type=Path, default=None)
    ap.add_argument("--from-phy", type=Path, default=None)
    ap.add_argument("--exclude-pairs", default="")
    ap.add_argument("--layers", default="", help="comma list; default = every layer with copper")
    ap.add_argument("--out-svg", type=Path, required=True)
    ap.add_argument("--out-png", type=Path, default=None)
    ap.add_argument("--title", default="DSP board - build sheet (one panel per layer; reference planes "
                                       "shown as filled extents, core differential pairs on top)")
    args = ap.parse_args(argv)

    if args.from_phy:
        pair_nets = rp.load_phy_nets(args.from_phy)
    elif args.params:
        pair_nets = rp.load_core_nets(args.params, None)
    else:
        raise SystemExit("either --from-phy or --params is required")
    if args.exclude_pairs:
        for name in (n.strip() for n in args.exclude_pairs.split(",") if n.strip()):
            pair_nets.pop(name, None)
    print(f"pairs: {len(pair_nets)}")

    layers, frame = collect_layers(args.aedb, pair_nets)
    if frame is None:
        raise SystemExit("no geometry found")
    wanted = [s.strip() for s in args.layers.split(",") if s.strip()] or [
        l for l in LAYER_ORDER if l in layers and (layers[l]["planes"] or layers[l]["pairs"])]
    wanted += [l for l in sorted(layers) if l not in wanted and (layers[l]["planes"] or layers[l]["pairs"])]
    print("layers:", wanted)

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.patches import Polygon, Rectangle

    ncols = 2
    nrows = (len(wanted) + ncols - 1) // ncols
    fig, axes = plt.subplots(nrows, ncols, figsize=(7.2 * ncols, 6.4 * nrows), dpi=150)
    axes = axes.ravel() if hasattr(axes, "ravel") else [axes]
    x0, y0, x1, y1 = [v * 1e3 for v in frame]
    pad = 0.03 * max(x1 - x0, y1 - y0)
    for ax in axes[len(wanted):]:
        ax.axis("off")
    for ax, layer in zip(axes, wanted):
        data = layers.get(layer, {"planes": [], "pairs": []})
        ax.add_patch(Rectangle((x0 - pad, y0 - pad), (x1 - x0) + 2 * pad, (y1 - y0) + 2 * pad,
                               facecolor="#f6f7f9", edgecolor="#9aa0a6", lw=1.0, ls="--", zorder=0))
        for bb in data["planes"]:
            b = [v * 1e3 for v in bb]
            ax.add_patch(Rectangle((b[0], b[1]), b[2] - b[0], b[3] - b[1],
                                   facecolor="#dfe3e8", edgecolor="#8a8f96", lw=0.45,
                                   alpha=0.75, zorder=1))
        pairs = sorted({it["pair"] for it in data["pairs"]})
        colors, _ = rp.color_map(data["pairs"], pairs)
        for it in data["pairs"]:
            color = colors.get(it["pair"], "#1f77b4")
            ls = "--" if it["side"] == "N" else "-"
            if it.get("points"):
                ax.add_patch(Polygon([(p[0] * 1e3, p[1] * 1e3) for p in it["points"]],
                                     closed=True, facecolor=color, edgecolor=color,
                                     lw=0.35, ls=ls, alpha=0.95, zorder=3))
            elif it.get("bbox"):
                b = [v * 1e3 for v in it["bbox"]]
                ax.add_patch(Rectangle((b[0], b[1]), b[2] - b[0], b[3] - b[1],
                                       facecolor=color, edgecolor=color, lw=0.35,
                                       ls=ls, alpha=0.95, zorder=3))
        n_plane = len(data["planes"])
        ax.set_title(f"{layer}   ({n_plane} plane shapes, {len(pairs)} diff pairs)", fontsize=11)
        ax.set_xlim(x0 - pad, x1 + pad)
        ax.set_ylim(y0 - pad, y1 + pad)
        ax.set_aspect("equal")
        ax.grid(True, color="#ececec", lw=0.5)
        ax.tick_params(labelsize=7)
        ax.set_xlabel("x (mm)", fontsize=8)
        ax.set_ylabel("y (mm)", fontsize=8)
    handles = [Line2D([0], [0], color="#c9ccd1", lw=8, label="reference plane (GND / power)"),
               Line2D([0], [0], color="#1f77b4", lw=3, label="differential pair, P (solid)"),
               Line2D([0], [0], color="#1f77b4", lw=3, ls="--", label="differential pair, N (dashed)")]
    fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False, fontsize=10)
    fig.suptitle(args.title, fontsize=15)
    fig.tight_layout(rect=(0, 0.03, 1, 0.97))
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
