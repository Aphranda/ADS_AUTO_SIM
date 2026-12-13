#!/usr/bin/env python3
"""Reference-context sheet: the extracted core differential pairs plus their planes.

The previous sheets already isolated the individual differential lines. This one
puts each line back into the copper it is referenced to, using the rule:

* a **TOP**-layer line is referenced by the TOP copper itself (coplanar ground)
  and by the L2_GND plane,
* an **inner** signal layer line (e.g. L4_ART) is referenced by its own layer
  copper and by the two neighbouring planes (L3_GND and L5_GND).

So the sheet answers "which layers must exist for these lines", not "what does
the whole board look like".

pyedb opens the ``.aedb`` read-only; AEDT is never started.
"""
from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

_HERE = Path(__file__).resolve().parent

# signal layer -> (coplanar reference layer, list of neighbouring plane layers)
REFERENCE_MAP = {
    "TOP": ("TOP", ["L2_GND"]),
    "BOTTOM": ("BOTTOM", ["L7_GND"]),
    "L4_ART": ("L4_ART", ["L3_GND", "L5_GND"]),
    "L6_SIG": ("L6_SIG", ["L5_GND", "L7_GND"]),
}
POWER_PREFIXES = ("VCC", "RGL", "CL_V", "LN_V", "VDD", "P1V", "P0V")


def _load_helper():
    spec = importlib.util.spec_from_file_location("rp", _HERE / "render_edb_core_pairs_svg.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


rp = _load_helper()


def is_plane_net(net: str) -> bool:
    upper = net.upper()
    return net == "GND" or upper.startswith(POWER_PREFIXES)


def collect(aedb: Path, pair_nets: dict[str, dict[str, str]]):
    from ansys.aedt.core import Edb

    net_to_pair: dict[str, tuple[str, str]] = {}
    for pid, side in pair_nets.items():
        if side.get("positive"):
            net_to_pair[side["positive"]] = (pid, "P")
        if side.get("negative"):
            net_to_pair[side["negative"]] = (pid, "N")

    edb = Edb(str(aedb), version="2026.1", isreadonly=True)
    data: dict[str, dict[str, list[Any]]] = {}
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
            entry = data.setdefault(layer, {"planes": [], "pairs": []})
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
    return data, frame


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--aedb", type=Path, required=True)
    ap.add_argument("--params", type=Path, default=None)
    ap.add_argument("--from-phy", type=Path, default=None)
    ap.add_argument("--exclude-pairs", default="")
    ap.add_argument("--signal-layers", default="", help="comma list, default = layers that carry pairs")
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

    data, frame = collect(args.aedb, pair_nets)
    signal_layers = [s.strip() for s in args.signal_layers.split(",") if s.strip()] or [
        layer for layer in REFERENCE_MAP if data.get(layer, {}).get("pairs")]
    print(f"pairs={len(pair_nets)}  signal layers with lines: {signal_layers}")

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.patches import Polygon, Rectangle

    n = len(signal_layers)
    fig, axes = plt.subplots(1, n, figsize=(7.0 * n, 8.2), dpi=160, squeeze=False)
    x0, y0, x1, y1 = [v * 1e3 for v in frame]
    pad = 0.03 * max(x1 - x0, y1 - y0)
    for ax, layer in zip(axes[0], signal_layers):
        coplanar, refs = REFERENCE_MAP.get(layer, (layer, []))
        ax.add_patch(Rectangle((x0 - pad, y0 - pad), (x1 - x0) + 2 * pad, (y1 - y0) + 2 * pad,
                               facecolor="#ffffff", edgecolor="#b6bcc4", lw=1.0, ls="--", zorder=0))
        # 1) neighbouring reference planes, behind everything
        for ref in refs:
            for bb in data.get(ref, {}).get("planes", []):
                b = [v * 1e3 for v in bb]
                ax.add_patch(Rectangle((b[0], b[1]), b[2] - b[0], b[3] - b[1],
                                       facecolor="#d7dbe1", edgecolor="#9aa0a6", lw=0.4,
                                       alpha=0.55, zorder=1))
        # 2) the signal layer's own copper (coplanar ground / pour)
        for bb in data.get(coplanar, {}).get("planes", []):
            b = [v * 1e3 for v in bb]
            ax.add_patch(Rectangle((b[0], b[1]), b[2] - b[0], b[3] - b[1],
                                   facecolor="#eef1f4", edgecolor="#b9c0c7", lw=0.45,
                                   alpha=0.9, zorder=2))
        # 3) the differential lines themselves
        pairs = sorted({it["pair"] for it in data.get(layer, {}).get("pairs", [])})
        colors, _ = rp.color_map(data.get(layer, {}).get("pairs", []), pairs)
        for it in data.get(layer, {}).get("pairs", []):
            color = colors.get(it["pair"], "#1f77b4")
            ls = "--" if it["side"] == "N" else "-"
            if it.get("points"):
                ax.add_patch(Polygon([(p[0] * 1e3, p[1] * 1e3) for p in it["points"]],
                                     closed=True, facecolor=color, edgecolor=color,
                                     lw=0.35, ls=ls, alpha=0.98, zorder=4))
            elif it.get("bbox"):
                b = [v * 1e3 for v in it["bbox"]]
                ax.add_patch(Rectangle((b[0], b[1]), b[2] - b[0], b[3] - b[1],
                                       facecolor=color, edgecolor=color, lw=0.35,
                                       ls=ls, alpha=0.98, zorder=4))
        ref_text = " + ".join([f"{coplanar} (同层共面地)"] + [f"{r} (参考平面)" for r in refs])
        ax.set_title(f"{layer}: {len(pairs)} differential pairs\nreference: {ref_text}", fontsize=10)
        ax.set_xlim(x0 - pad, x1 + pad)
        ax.set_ylim(y0 - pad, y1 + pad)
        ax.set_aspect("equal")
        ax.grid(True, color="#f0f0f0", lw=0.5)
        ax.tick_params(labelsize=7)
        ax.set_xlabel("x (mm)", fontsize=8)
        ax.set_ylabel("y (mm)", fontsize=8)
    handles = [Line2D([0], [0], color="#c9ccd1", lw=8, alpha=0.7, label="reference plane (adjacent layer)"),
               Line2D([0], [0], color="#eef1f4", lw=8, label="signal-layer coplanar copper"),
               Line2D([0], [0], color="#1f77b4", lw=3, label="differential pair P (solid)"),
               Line2D([0], [0], color="#1f77b4", lw=3, ls="--", label="differential pair N (dashed)")]
    fig.legend(handles=handles, loc="lower center", ncol=4, frameon=False, fontsize=10)
    fig.suptitle("Core differential lines with their reference planes "
                 "(TOP: TOP+L2 | inner: own layer + upper/lower)", fontsize=14)
    fig.tight_layout(rect=(0, 0.04, 1, 0.95))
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
