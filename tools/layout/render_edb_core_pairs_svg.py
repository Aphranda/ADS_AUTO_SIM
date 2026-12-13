#!/usr/bin/env python3
"""Render the DSP board from its EDB, keeping only the core differential lines.

The board comes from the original BRD (imported to
``D:\\Work\\DSP\\Data\\800G_87803_1291434``), the core differential pairs are the
ones classified in ``evidence/core_pairs_classified.json`` (8 pairs / 16 nets,
lanes 1..8), and the net names of every pair come from
``evidence/board_param_layout.json`` (the parameterised board description).

The renderer never starts AEDT: it opens the ``.aedb`` read-only with pyedb.

Usage:
    python tools/layout/render_edb_core_pairs_svg.py \\
        --aedb "D:/Work/DSP/Data/800G_87803_1291434/800G_87803_1291434-24.1.aedb" \\
        --params projects/dsp_cpwg_baseline/evidence/board_param_layout.json \\
        --core-pairs projects/dsp_cpwg_baseline/evidence/core_pairs_classified.json \\
        --svg projects/dsp_cpwg_baseline/evidence/board_core_diff_only.svg \\
        --png projects/dsp_cpwg_baseline/evidence/board_core_diff_only.png
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

PAIR_COLORS = ["#1f77b4", "#d62728", "#2ca02c", "#9467bd",
               "#ff7f0e", "#17becf", "#8c564b", "#e377c2"]
LAYER_PALETTE = {"TOP": "#1f77b4", "L4_ART": "#ff7f0e", "L6_SIG": "#2ca02c",
                 "BOTTOM": "#9467bd"}


def color_map(items: list[dict[str, Any]], pairs: list[str]) -> tuple[dict[str, str], bool]:
    """Per-pair palette for a handful of pairs, per-layer palette for a full board."""
    layers = {(it.get("layer") or "") for it in items}
    if len(pairs) <= 12:
        return ({pid: PAIR_COLORS[i % len(PAIR_COLORS)] for i, pid in enumerate(pairs)}, True)
    if len(layers) == 1:
        # single-layer sheet: spread the pairs across a continuous palette so the
        # individual lanes stay distinguishable
        n = max(len(pairs) - 1, 1)
        out = {}
        for i, pid in enumerate(sorted(pairs)):
            t = i / n
            r = int(31 + 200 * t)
            g = int(119 - 60 * t)
            b = int(180 - 120 * t)
            out[pid] = f"#{r:02x}{g:02x}{b:02x}"
        return out, True
    layer_of: dict[str, str] = {}
    for it in items:
        layer_of.setdefault(it["pair"], it.get("layer") or "")
    out = {}
    for pid, layer in layer_of.items():
        out[pid] = LAYER_PALETTE.get(layer, "#7f7f7f")
    return out, False


def drop_detached_pairs(items: list[dict[str, Any]], gap_mm: float = 2.0) -> tuple[list[dict[str, Any]], list[str]]:
    """Keep only the spatially connected cluster (the chip-to-connector run).

    A few nets have an isolated fragment somewhere else on the panel (test
    structures, stubs, coupling caps). They are not part of the chip-to-connector
    differential run, so pairs whose bounding box does not touch the main cluster
    (gap > ``gap_mm``) are dropped and reported.
    """
    boxes: dict[str, list[float]] = {}
    for it in items:
        pts = it.get("points") or []
        if pts:
            xs = [p[0] * 1e3 for p in pts]
            ys = [p[1] * 1e3 for p in pts]
            bb = [min(xs), min(ys), max(xs), max(ys)]
        else:
            b = it.get("bbox") or [0, 0, 0, 0]
            bb = [b[0] * 1e3, b[1] * 1e3, b[2] * 1e3, b[3] * 1e3]
        cur = boxes.get(it["pair"])
        boxes[it["pair"]] = bb if cur is None else [min(cur[0], bb[0]), min(cur[1], bb[1]),
                                                    max(cur[2], bb[2]), max(cur[3], bb[3])]
    pairs = list(boxes)

    def near(a: list[float], b: list[float]) -> bool:
        dx = max(a[0] - b[2], b[0] - a[2], 0.0)
        dy = max(a[1] - b[3], b[1] - a[3], 0.0)
        return max(dx, dy) <= gap_mm

    # union-find-ish chaining from the biggest pair
    biggest = max(pairs, key=lambda p: (boxes[p][2] - boxes[p][0]) * (boxes[p][3] - boxes[p][1]))
    keep = {biggest}
    changed = True
    while changed:
        changed = False
        for p in pairs:
            if p in keep:
                continue
            if any(near(boxes[p], boxes[q]) for q in keep):
                keep.add(p)
                changed = True
    dropped = sorted(set(pairs) - keep)
    return [it for it in items if it["pair"] in keep], dropped


def load_core_nets(params_path: Path, core_path: Path | None) -> dict[str, dict[str, str]]:
    """pair_id -> {positive net, negative net}, from the parameterised board.

    ``core_path=None`` selects *every* differential pair of the board (the whole
    chip-to-connector run), not only the classified core pairs.
    """
    params = json.loads(params_path.read_text(encoding="utf-8"))
    by_name = {o["name"]: o for o in params.get("objects", [])}
    if core_path is None:
        chosen = list(by_name)
    else:
        core = json.loads(core_path.read_text(encoding="utf-8"))
        chosen = [entry.get("pair_id") for entry in core.get("pairs", [])]
    out: dict[str, dict[str, str]] = {}
    for pid in chosen:
        obj = by_name.get(pid)
        if not obj:
            continue
        nets = obj.get("nets") or {}
        out[pid] = {"positive": nets.get("positive", ""), "negative": nets.get("negative", "")}
    return out


def load_phy_nets(phy_path: Path) -> dict[str, dict[str, str]]:
    """pair_id -> {positive, negative} from the PHY (e.g. BCM87803) pin nets.

    Only nets that are a differential pair (``...-`` / ``...+``) are kept; a pin
    that lands on a single-ended net (power, GND, control) is ignored. This is the
    datasheet-driven definition: the core differential lines are the lanes that
    belong to the PHY.
    """
    data = json.loads(phy_path.read_text(encoding="utf-8"))
    nets = {row["net"] for row in data.get("pins", []) if row.get("net")}
    pairs: dict[str, dict[str, str]] = {}
    for net in nets:
        base = None
        if net.endswith("+"):
            base = net[:-1]
        elif net.endswith("-"):
            base = net[:-1]
        if not base:
            continue
        entry = pairs.setdefault(base, {"positive": "", "negative": ""})
        if net.endswith("+"):
            entry["positive"] = net
        else:
            entry["negative"] = net
    return {k: v for k, v in pairs.items() if v["positive"] and v["negative"]}


def primitive_width_m(p) -> float | None:
    for getter in ("width",):
        try:
            v = getattr(p.core, getter)
            if v:
                return float(v)
        except Exception:  # noqa: BLE001
            pass
    try:
        nx = getattr(p.core, "net", None)
        _ = nx
    except Exception:  # noqa: BLE001
        pass
    try:
        bb = p.bbox
        return min(abs(bb[2] - bb[0]), abs(bb[3] - bb[1]))
    except Exception:  # noqa: BLE001
        return None


def path_outline(p) -> list[tuple[float, float]]:
    """Trace outline from a pyedb Path primitive.

    ``Path.points()`` returns two parallel sequences (xs, ys) describing the
    copper outline, so the polygon is their zip. Falls back to the bbox corners.
    """
    pts = getattr(p, "points", None)
    if callable(pts):
        pts = pts()
    if isinstance(pts, (list, tuple)) and len(pts) == 2 and hasattr(pts[0], "__len__"):
        xs, ys = pts
        if len(xs) == len(ys) and len(xs) >= 3:
            return [(float(x), float(y)) for x, y in zip(xs, ys)]
    if isinstance(pts, (list, tuple)) and pts and isinstance(pts[0], (list, tuple)):
        return [(float(q[0]), float(q[1])) for q in pts]
    try:
        bb = p.bbox
        return [(bb[0], bb[1]), (bb[2], bb[1]), (bb[2], bb[3]), (bb[0], bb[3])]
    except Exception:  # noqa: BLE001
        return []


def collect(aedb: Path, pair_nets: dict[str, dict[str, str]]):
    from ansys.aedt.core import Edb

    net_to_pair: dict[str, tuple[str, str]] = {}
    for pid, side in pair_nets.items():
        if side.get("positive"):
            net_to_pair[side["positive"]] = (pid, "P")
        if side.get("negative"):
            net_to_pair[side["negative"]] = (pid, "N")

    edb = Edb(str(aedb), version="2026.1", isreadonly=True)
    items: list[dict[str, Any]] = []
    frame = None
    try:
        for p in edb.modeler.primitives:
            net = p.net.name if getattr(p, "net", None) else None
            try:
                bb = p.bbox
            except Exception:  # noqa: BLE001
                bb = None
            if bb:
                frame = bb if frame is None else [min(frame[0], bb[0]), min(frame[1], bb[1]),
                                                  max(frame[2], bb[2]), max(frame[3], bb[3])]
            if net not in net_to_pair:
                continue
            pid, side = net_to_pair[net]
            layer = p.layer.name if getattr(p, "layer", None) else ""
            outline = path_outline(p)
            if len(outline) >= 3:
                items.append({"kind": "polygon", "pair": pid, "side": side, "layer": layer,
                              "points": outline})
            elif bb:
                items.append({"kind": "rect", "pair": pid, "side": side, "layer": layer,
                              "bbox": bb})
    finally:
        edb.close()
    return items, frame


def write_svg(items: list[dict[str, Any]], frame: list[float], path: Path, title: str,
              pairs: list[str]) -> Path:
    x0, y0, x1, y1 = frame
    pad = max(0.02 * max(x1 - x0, y1 - y0), 0.004)
    x0, y0, x1, y1 = x0 - pad, y0 - pad, x1 + pad, y1 + pad
    width_m, height_m = x1 - x0, y1 - y0
    scale = min(1500.0 / width_m, 900.0 / height_m)
    w_px, h_px = width_m * scale + 140, height_m * scale + 160

    def px(x: float) -> float:
        return 70 + (x - x0) * scale

    def py(y: float) -> float:
        return 80 + (y1 - y) * scale

    color_of, per_pair = color_map(items, pairs)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w_px:.0f}" height="{h_px:.0f}" '
        f'viewBox="0 0 {w_px:.0f} {h_px:.0f}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="{w_px/2:.0f}" y="34" font-family="Segoe UI, Arial" font-size="20" '
        f'text-anchor="middle" fill="#111">{title}</text>',
        f'<text x="{w_px/2:.0f}" y="56" font-family="Segoe UI, Arial" font-size="12" '
        f'text-anchor="middle" fill="#666">board '
        f'{width_m*1000:.1f} x {height_m*1000:.1f} mm | {len(pairs)} core differential pairs '
        f'| all other nets hidden</text>',
        f'<rect x="{px(x0):.2f}" y="{py(y1):.2f}" width="{width_m*scale:.2f}" '
        f'height="{height_m*scale:.2f}" fill="none" stroke="#9aa0a6" stroke-width="1.2" '
        f'stroke-dasharray="6 4"/>',
    ]
    for it in items:
        color = color_of.get(it["pair"], "#555555")
        dash = ' stroke-dasharray="5 3"' if it["side"] == "N" else ""
        if it["kind"] == "polygon" and len(it["points"]) >= 3:
            d = " ".join(f'{px(x):.2f},{py(y):.2f}' for x, y in it["points"])
            parts.append(f'<polygon points="{d}" fill="{color}" fill-opacity="0.92" '
                         f'stroke="{color}" stroke-width="0.6"{dash}/>')
        elif it["kind"] == "rect":
            b = it["bbox"]
            parts.append(f'<rect x="{px(b[0]):.2f}" y="{py(b[3]):.2f}" '
                         f'width="{(b[2]-b[0])*scale:.2f}" height="{(b[3]-b[1])*scale:.2f}" '
                         f'fill="{color}" fill-opacity="0.85" stroke="{color}" stroke-width="0.6"{dash}/>')
    # legend
    ly = h_px - 44
    lx = 80.0
    for pid in pairs:
        color = color_of[pid]
        parts.append(f'<line x1="{lx:.0f}" y1="{ly}" x2="{lx+30:.0f}" y2="{ly}" '
                     f'stroke="{color}" stroke-width="4"/>')
        parts.append(f'<text x="{lx+36:.0f}" y="{ly+4}" font-family="Segoe UI, Arial" '
                     f'font-size="11" fill="#333">{pid}</text>')
        lx += 30 + 30 + 7 * len(pid)
        if lx > w_px - 200:
            lx = 80.0
            ly += 20
    parts.append("</svg>")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(parts) + "\n", encoding="utf-8")
    return path


def write_png(items: list[dict[str, Any]], frame: list[float], path: Path, title: str,
              pairs: list[str]) -> Path | None:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.patches import Polygon, Rectangle
    except Exception:  # noqa: BLE001
        return None
    x0, y0, x1, y1 = frame
    pad = max(0.02 * max(x1 - x0, y1 - y0), 0.004)
    x0, y0, x1, y1 = x0 - pad, y0 - pad, x1 + pad, y1 + pad
    # main axes: whole board; inset axes: zoom on the core differential lines
    fig, ax = plt.subplots(figsize=(13, 6.2), dpi=170)
    pts_all = [(x * 1e3, y * 1e3) for it in items for (x, y) in it.get("points", [])]
    if pts_all:
        cxs = [p[0] for p in pts_all]
        cys = [p[1] for p in pts_all]
        cx0, cx1 = min(cxs) - 3.0, max(cxs) + 3.0
        cy0, cy1 = min(cys) - 3.0, max(cys) + 3.0
    else:
        cx0, cx1, cy0, cy1 = x0 * 1e3, x1 * 1e3, y0 * 1e3, y1 * 1e3
    board = [v * 1e3 for v in frame]
    ax.add_patch(Rectangle((board[0], board[1]), board[2] - board[0], board[3] - board[1],
                           facecolor="#f6f7f9", edgecolor="#9aa0a6", lw=1.3, ls="--", zorder=0))
    use_inset = len(pairs) <= 20
    if use_inset:
        ax.add_patch(Rectangle((cx0, cy0), cx1 - cx0, cy1 - cy0, fill=False, ec="#d62728",
                               lw=1.0, ls=":"))
        ax.text(cx1 + 2, cy1 + 2, "zoom", color="#d62728", fontsize=8)
        inset = fig.add_axes([0.62, 0.42, 0.34, 0.42])
        inset.set_facecolor("#fafafa")
    color_of, per_pair = color_map(items, pairs)
    for it in items:
        color = color_of.get(it["pair"], "#555555")
        ls = "--" if it["side"] == "N" else "-"
        if it["kind"] == "polygon" and len(it["points"]) >= 3:
            ax.add_patch(Polygon([(p[0] * 1e3, p[1] * 1e3) for p in it["points"]],
                                 closed=True, facecolor=color, edgecolor=color,
                                 lw=0.4, ls=ls, alpha=0.92))
            if use_inset:
                inset.add_patch(Polygon([(p[0] * 1e3, p[1] * 1e3) for p in it["points"]],
                                        closed=True, facecolor=color, edgecolor=color,
                                        lw=0.3, ls=ls, alpha=0.95))
        elif it["kind"] == "rect":
            b = [v * 1e3 for v in it["bbox"]]
            ax.add_patch(Rectangle((b[0], b[1]), b[2] - b[0], b[3] - b[1],
                                   facecolor=color, edgecolor=color, lw=0.5, ls=ls, alpha=0.85))
            if use_inset:
                inset.add_patch(Rectangle((b[0], b[1]), b[2] - b[0], b[3] - b[1],
                                          facecolor=color, edgecolor=color, lw=0.3, ls=ls, alpha=0.9))
    if use_inset:
        inset.set_xlim(cx0, cx1)
        inset.set_ylim(cy0, cy1)
        inset.set_aspect("equal")
        inset.set_title("core differential lines (zoom)", fontsize=9)
        inset.tick_params(labelsize=7)
        inset.grid(True, color="#f0f0f0", lw=0.5)
    ax.set_xlim(x0 * 1e3, x1 * 1e3)
    ax.set_ylim(y0 * 1e3, y1 * 1e3)
    ax.set_aspect("equal")
    ax.set_xlabel("x (mm)")
    ax.set_ylabel("y (mm)")
    ax.set_title(title, fontsize=12)
    ax.grid(True, color="#eeeeee", lw=0.6)
    from matplotlib.lines import Line2D
    layer_of: dict[str, str] = {}
    for it in items:
        layer_of.setdefault(it["pair"], it.get("layer") or "")
    if per_pair:
        handles = [Line2D([0], [0], color=color_of[pid], lw=3,
                          label=f"{pid}" + (f" ({layer_of[pid]})" if layer_of.get(pid) else ""))
                   for pid in pairs]
    else:
        layers = sorted({layer_of.get(pid, "") for pid in pairs} - {""})
        handles = [Line2D([0], [0], color=LAYER_PALETTE.get(layer, "#7f7f7f"), lw=3,
                          label=f"{layer} ({sum(1 for pid in pairs if layer_of.get(pid) == layer)} pairs)")
                   for layer in layers]
        handles += [Line2D([0], [0], color="#333333", lw=2, ls="-", label="P (solid)"),
                    Line2D([0], [0], color="#333333", lw=2, ls="--", label="N (dashed)")]
    many = len(handles) > 20
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.10),
              ncol=min(6 if many else 4, max(1, len(handles))), frameon=False,
              fontsize=6.5 if many else 9, handlelength=1.6, columnspacing=0.9)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--aedb", type=Path, required=True)
    ap.add_argument("--params", type=Path, default=None,
                    help="parameterised board description (board_param_layout.json)")
    ap.add_argument("--from-phy", type=Path, default=None,
                    help="phy_lanes.json: core pairs = the diff nets on a PHY (e.g. BCM87803) "
                         "pin list; overrides --params")
    ap.add_argument("--core-pairs", type=Path, default=None,
                    help="classified core pairs; omit to render every differential pair "
                         "of the board (chip-to-connector)")
    ap.add_argument("--svg", type=Path, required=True)
    ap.add_argument("--png", type=Path, default=None)
    ap.add_argument("--title", default=None)
    ap.add_argument("--drop-detached", action="store_true",
                    help="opt in to dropping pairs whose copper sits away from the main run")
    ap.add_argument("--cluster-gap-mm", type=float, default=2.0,
                    help="max gap (mm) for a pair to count as connected to the main run")
    ap.add_argument("--exclude-pairs", default="",
                    help="comma separated pair ids to leave out, e.g. 'DIFFPAIR1,DIFFPAIR24'")
    ap.add_argument("--only-layer", default="",
                    help="comma separated layers to keep, e.g. 'TOP' or 'L4_ART'")
    args = ap.parse_args(argv)

    if args.from_phy:
        pair_nets = load_phy_nets(args.from_phy)
        print(f"PHY lanes: {len(pair_nets)} differential pairs")
    elif args.params is not None:
        pair_nets = load_core_nets(args.params, args.core_pairs)
    else:
        raise SystemExit("either --from-phy or --params is required")
    items, frame = collect(args.aedb, pair_nets)
    if args.only_layer:
        want = {s.strip() for s in args.only_layer.split(",") if s.strip()}
        before = len(items)
        items = [it for it in items if (it.get("layer") or "") in want]
        print(f"layer filter {sorted(want)}: kept {len(items)}/{before} primitives")
    if args.exclude_pairs:
        excluded = {n.strip() for n in args.exclude_pairs.split(",") if n.strip()}
        before = len(items)
        items = [it for it in items if it["pair"] not in excluded]
        print(f"excluded {before - len(items)} primitives from {sorted(excluded)}")
    if args.drop_detached:
        items, dropped = drop_detached_pairs(items, gap_mm=args.cluster_gap_mm)
        if dropped:
            print(f"dropped {len(dropped)} detached pairs (not on the chip-to-connector run): "
                  f"{', '.join(dropped)}")
    if frame is None:
        raise SystemExit("no geometry found in the EDB")
    pairs = [pid for pid in pair_nets if any(it["pair"] == pid for it in items)]
    title = args.title or "DSP board - whole board, core differential lines only"
    svg = write_svg(items, frame, args.svg, title, pairs)
    print(f"wrote {svg}  ({len(items)} primitives, {len(pairs)} pairs)")
    if args.png:
        png = write_png(items, frame, args.png, title, pairs)
        print(f"wrote {png}" if png else "png skipped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
