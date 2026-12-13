#!/usr/bin/env python3
"""Render the differential-via channel board as SVG, core differential nets only.

Reads the SIM layout JSON (no AEDT, no EDB) and draws:

* the board outline (thin dashed frame),
* only the nets of the core differential lines (``SIG_A`` / ``SIG_B``): traces,
  via pads and via barrels,
* the four port markers.

Everything else (GND planes, ground vias, port reference pads) is intentionally
left out so the picture answers "where do the two differential lines run".

Usage:
    python tools/layout/render_board_diff_svg.py \
        --layout projects/Diff_Via_Sim/layout/quick/layout.json \
        --svg    projects/Diff_Via_Sim/layout/quick/board_diff_only.svg \
        --png    projects/Diff_Via_Sim/layout/quick/board_diff_only.png
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

CORE_NETS = ("SIG_A", "SIG_B")
NET_COLORS = {"SIG_A": "#1f77b4", "SIG_B": "#d62728", "RF": "#2ca02c", "GND": "#b0b0b0"}
LAYER_STYLE = {"L1": {"opacity": 1.0, "dash": None}, "L6": {"opacity": 0.85, "dash": "4 2"}}
LAYER_COLORS = {"L1": {"SIG_A": "#1f77b4", "SIG_B": "#d62728"},
                "L6": {"SIG_A": "#17becf", "SIG_B": "#ff7f0e"},
                "TOP": {"RF": "#2ca02c"}, "BOTTOM": {"RF": "#8c564b"}}


def shape_net(s: dict[str, Any]) -> str:
    meta = s.get("metadata") if isinstance(s.get("metadata"), dict) else {}
    return str(meta.get("net") or s.get("net") or "").strip()


def bbox_of(shapes: list[dict[str, Any]],
            layout: dict[str, Any] | None = None) -> tuple[float, float, float, float]:
    xs: list[float] = []
    ys: list[float] = []
    for s in shapes:
        if s["kind"] == "boundary":
            xs += [float(s["x"]), float(s["x"]) + float(s["w"])]
            ys += [float(s["y"]), float(s["y"]) + float(s["h"])]
        elif s.get("kind") == "polygon":
            for pt in s.get("points") or []:
                xs.append(float(pt[0]))
                ys.append(float(pt[1]))
    if not xs and isinstance(layout, dict):
        bb = ((layout.get("metadata") or {}).get("board_bbox_mm")
              or (layout.get("metadata") or {}).get("board_bbox"))
        if isinstance(bb, (list, tuple)) and len(bb) == 4:
            return float(bb[0]), float(bb[1]), float(bb[2]), float(bb[3])
    if not xs:
        xs, ys = [-5.0, 25.0], [-5.0, 5.0]
    return min(xs), min(ys), max(xs), max(ys)


def core_shapes(layout: dict[str, Any], nets: tuple[str, ...] = CORE_NETS) -> list[dict[str, Any]]:
    out = []
    for s in layout.get("shapes", []):
        if shape_net(s) in nets:
            out.append(s)
    return out


def write_svg(layout: dict[str, Any], path: Path, nets: tuple[str, ...] = CORE_NETS,
              title: str | None = None) -> Path:
    shapes = layout.get("shapes", [])
    core = core_shapes(layout, nets)
    x0, y0, x1, y1 = bbox_of(shapes, layout)
    pad = 3.0
    x0, y0, x1, y1 = x0 - pad, y0 - pad, x1 + pad, y1 + pad
    width_mm, height_mm = x1 - x0, y1 - y0
    scale = min(1600.0 / width_mm, 900.0 / height_mm)
    w_px, h_px = width_mm * scale + 120, height_mm * scale + 150

    def px(x: float) -> float:
        return 60 + (x - x0) * scale

    def py(y: float) -> float:
        return 80 + (y1 - y) * scale  # y-flip

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w_px:.0f}" height="{h_px:.0f}" '
        f'viewBox="0 0 {w_px:.0f} {h_px:.0f}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="{w_px/2:.0f}" y="34" font-family="Segoe UI, Arial" font-size="20" '
        f'text-anchor="middle" fill="#111">{title or "Differential via channel &#8212; core differential nets only"}</text>',
        f'<text x="{w_px/2:.0f}" y="56" font-family="Segoe UI, Arial" font-size="12" '
        f'text-anchor="middle" fill="#666">{layout.get("layout_id", "layout")}  '
        f'| board {width_mm:.2f} x {height_mm:.2f} mm  |  nets: SIG_A / SIG_B</text>',
    ]
    # board outline
    for s in shapes:
        if s["kind"] == "boundary":
            parts.append(
                f'<rect x="{px(float(s["x"])):.2f}" y="{py(float(s["y"]) + float(s["h"])):.2f}" '
                f'width="{float(s["w"]) * scale:.2f}" height="{float(s["h"]) * scale:.2f}" '
                f'fill="none" stroke="#9aa0a6" stroke-width="1.2" stroke-dasharray="6 4"/>')
    # core copper
    for s in core:
        net = str((s.get("metadata") or {}).get("net"))
        layer = str((s.get("metadata") or {}).get("copper_layer") or "L1")
        color = LAYER_COLORS.get(layer, NET_COLORS).get(net, NET_COLORS.get(net, "#555555"))
        style = LAYER_STYLE.get(layer, {"opacity": 1.0, "dash": None})
        dash = f' stroke-dasharray="{style["dash"]}"' if style["dash"] else ""
        if s["kind"] == "rect":
            parts.append(
                f'<rect x="{px(float(s["x"])):.2f}" y="{py(float(s["y"]) + float(s["h"])):.2f}" '
                f'width="{float(s["w"]) * scale:.2f}" height="{float(s["h"]) * scale:.2f}" '
                f'fill="{color}" fill-opacity="{style["opacity"]:.2f}" stroke="{color}" '
                f'stroke-width="0.8"{dash}/>')
        elif s["kind"] == "polygon":
            pts = " ".join(f'{px(float(pt[0])):.2f},{py(float(pt[1])):.2f}' for pt in s["points"])
            parts.append(f'<polygon points="{pts}" fill="{color}" fill-opacity="{style["opacity"]:.2f}" '
                         f'stroke="{color}" stroke-width="0.6"/>')
        elif s["kind"] == "via":
            r = float(s.get("pad_diameter") or s.get("diameter") or 1.0) / 2.0 * scale
            parts.append(f'<circle cx="{px(float(s["x"])):.2f}" cy="{py(float(s["y"])):.2f}" '
                         f'r="{max(r, 2.0):.2f}" fill="#222" stroke="{color}" stroke-width="1.4"/>')
    # ports
    for p in layout.get("ports", []):
        cx, cy = px(float(p["x"])), py(float(p["y"]))
        parts.append(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="4.5" fill="#fff" stroke="#000" stroke-width="1.4"/>')
        parts.append(f'<text x="{cx:.2f}" y="{cy - 9:.2f}" font-family="Segoe UI, Arial" font-size="11" '
                     f'text-anchor="middle" fill="#000">{p["name"]}</text>')
    # legend: one entry per (layer, net) actually drawn
    ly = h_px - 46
    seen: list[tuple[str, str, str | None]] = []
    for s in core:
        net = shape_net(s) or "?"
        layer = str((s.get("metadata") or {}).get("copper_layer") or s.get("layer") or "")
        color = LAYER_COLORS.get(layer, NET_COLORS).get(net, NET_COLORS.get(net, "#555555"))
        dash = "4 2" if layer in ("L6", "BOTTOM") else None
        label = f"{net}" + (f" ({layer})" if layer else "")
        if (label, color, dash) not in seen:
            seen.append((label, color, dash))
    items = seen or [("no core-net shape", "#999999", None)]
    lx = 70.0
    for label, color, dash in items:
        d = f' stroke-dasharray="{dash}"' if dash else ""
        parts.append(f'<line x1="{lx:.0f}" y1="{ly}" x2="{lx + 34:.0f}" y2="{ly}" stroke="{color}" '
                     f'stroke-width="5"{d}/>')
        parts.append(f'<text x="{lx + 40:.0f}" y="{ly + 4}" font-family="Segoe UI, Arial" font-size="12" '
                     f'fill="#333">{label}</text>')
        lx += 150
    parts.append(f'<text x="{w_px - 80:.0f}" y="{ly + 4}" font-family="Segoe UI, Arial" font-size="11" '
                 f'text-anchor="end" fill="#666">GND planes / vias and port pads hidden</text>')
    parts.append("</svg>")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(parts) + "\n", encoding="utf-8")
    return path


def write_png(layout: dict[str, Any], path: Path, nets: tuple[str, ...] = CORE_NETS,
              title: str | None = None) -> Path | None:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.patches import Circle, Polygon, Rectangle
    except Exception:  # noqa: BLE001
        return None
    shapes = layout.get("shapes", [])
    core = core_shapes(layout, nets)
    x0, y0, x1, y1 = bbox_of(shapes, layout)
    fig, ax = plt.subplots(figsize=(12, 4.6), dpi=170)
    for s in shapes:
        if s["kind"] == "boundary":
            ax.add_patch(Rectangle((float(s["x"]), float(s["y"])), float(s["w"]), float(s["h"]),
                                   fill=False, ec="#9aa0a6", lw=1.1, ls="--"))
    for s in core:
        net = shape_net(s) or "?"
        layer = str((s.get("metadata") or {}).get("copper_layer") or s.get("layer") or "")
        color = LAYER_COLORS.get(layer, {}).get(net) or NET_COLORS.get(net, "#555555")
        ls = "--" if layer == "L6" else "-"
        alpha = 0.45 if net == "GND" else 0.95
        if s["kind"] == "rect":
            ax.add_patch(Rectangle((float(s["x"]), float(s["y"])), float(s["w"]), float(s["h"]),
                                   facecolor=color, edgecolor=color, lw=0.6, ls=ls, alpha=alpha))
        elif s["kind"] == "polygon":
            ax.add_patch(Polygon([(float(a), float(b)) for a, b in s["points"]],
                                 closed=True, facecolor=color, edgecolor=color, lw=0.5, alpha=alpha))
        elif s["kind"] == "via":
            ax.add_patch(Circle((float(s["x"]), float(s["y"])),
                                float(s.get("pad_diameter") or s.get("diameter") or 1.0) / 2.0,
                                facecolor="#222", edgecolor=color, lw=1.2, zorder=5))
    for p in layout.get("ports", []):
        ax.plot(float(p["x"]), float(p["y"]), "o", mfc="white", mec="black", ms=6, zorder=6)
        ax.annotate(p["name"], (float(p["x"]), float(p["y"])), textcoords="offset points",
                    xytext=(0, 7), ha="center", fontsize=8)
    ax.set_xlim(x0 - 3, x1 + 3)
    ax.set_ylim(y0 - 3, y1 + 3)
    ax.set_aspect("equal")
    ax.set_xlabel("x (mm)")
    ax.set_ylabel("y (mm)")
    ax.set_title((title or "Differential via channel - core differential nets only")
                 + f" ({layout.get('layout_id', 'layout')})", fontsize=11)
    ax.grid(True, color="#eeeeee", lw=0.6)
    from matplotlib.lines import Line2D
    seen: list[tuple[str, str, str | None]] = []
    for s in core:
        net = shape_net(s) or "?"
        layer = str((s.get("metadata") or {}).get("copper_layer") or s.get("layer") or "")
        color = LAYER_COLORS.get(layer, {}).get(net) or NET_COLORS.get(net, "#555555")
        dash = "--" if layer in ("L6", "BOTTOM") else None
        label = f"{net}" + (f" ({layer})" if layer and layer not in ("cond",) else "")
        if label not in [item[0] for item in seen]:
            seen.append((label, color, dash))
    handles = [Line2D([0], [0], color=color, lw=3, ls=dash or "-", label=label)
               for label, color, dash in seen] or [Line2D([0], [0], color="#999", lw=3, label="no core-net shape")]
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.16),
              ncol=4, frameon=False, fontsize=9)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--layout", type=Path, required=True)
    ap.add_argument("--svg", type=Path, required=True)
    ap.add_argument("--png", type=Path, default=None)
    ap.add_argument("--nets", default="core",
                    help="'core' = SIG_A/SIG_B (default), 'all' = every net, "
                         "or a comma separated net list such as 'RF' / 'SIG_A,RF'")
    ap.add_argument("--title", default=None)
    args = ap.parse_args(argv)
    layout = json.loads(args.layout.read_text(encoding="utf-8"))
    if args.nets == "core":
        nets = CORE_NETS
    elif args.nets == "all":
        nets = ("SIG_A", "SIG_B", "GND")
    else:
        nets = tuple(n.strip() for n in args.nets.split(",") if n.strip())
    svg = write_svg(layout, args.svg, nets, args.title)
    print(f"wrote {svg}")
    if args.png:
        png = write_png(layout, args.png, nets, args.title)
        print(f"wrote {png}" if png else "png skipped (matplotlib unavailable)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
