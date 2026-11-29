"""Render the parametric PCB layout to an SVG, one panel per copper layer.

Panels:
  1..6  each copper layer (L1..L6) on its own, with the vias that exist there
  7     zoom on the via / anti-pad region
  8     side view of the 11-layer stack

Pure stdlib, no matplotlib. Re-runs in well under a second.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

# copper layers top -> bottom, with the layer name used in the stackup JSON
LAYERS = [
    ("L1", "ETCH_TOP", "#c0392b", "信号 + 共面地（GCPW）"),
    ("L2", "INNER1", "#f5b041", "参考地 / 反焊盘"),
    ("L3", "INNER2", "#b7950b", "地平面"),
    ("L4", "INNER3", "#b7950b", "地平面"),
    ("L5", "INNER4", "#f5b041", "参考地 / 反焊盘"),
    ("L6", "ETCH_BOTTOM", "#2471a3", "信号 + 共面地（GCPW）"),
]


def bbox(s: dict[str, Any]) -> tuple[float, float, float, float]:
    if s.get("points"):
        xs = [p[0] for p in s["points"]]
        ys = [p[1] for p in s["points"]]
        return min(xs), min(ys), max(xs), max(ys)
    return s["x"], s["y"], s["x"] + s["w"], s["y"] + s["h"]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--layout", type=Path, required=True)
    ap.add_argument("--stackup", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()

    layout = json.loads(args.layout.read_text(encoding="utf-8"))
    stack = json.loads(args.stackup.read_text(encoding="utf-8"))
    shapes = layout["shapes"]

    boundary = next(s for s in shapes if s.get("kind") == "boundary")
    bx, by, bw, bh = boundary["x"], boundary["y"], boundary["w"], boundary["h"]
    vias = [s for s in shapes if s.get("kind") == "via"]
    sig = [v for v in vias if "sig" in v["name"]]
    via_x = sig[0]["x"]
    pitch = abs(sig[0]["y"] - sig[1]["y"]) + 2 * abs(sig[0]["y"])
    pitch = 2 * abs(sig[0]["y"])
    top = next(s for s in shapes if s["name"] == "trace_top_a")
    ys0 = [p[1] for p in top["points"] if abs(p[0]) < 1e-6]
    w = max(ys0) - min(ys0)
    gap = 2 * abs((max(ys0) + min(ys0)) / 2.0) - w

    W = 1320
    left, right = 110, 1150
    scale = (right - left) / bw          # px per mm, same for every panel
    panel_h = bh * scale
    gap_y = 34
    y = 96
    panels: list[tuple[int, str, str, str]] = []
    for label, layer, colour, note in LAYERS:
        panels.append((y, label, layer, note))
        y += panel_h + gap_y
    zoom_y = y + 30
    zoom_h = 300
    side_y = zoom_y
    H = zoom_y + max(zoom_h, 380) + 170

    def X(x: float) -> float:
        return left + (x - bx) * scale

    def Y(yy: float, top_y: float) -> float:
        # plan panels share one mapping, offset by the panel origin
        return top_y + (by + bh - yy) * scale

    out: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
        f'font-family="Segoe UI, Microsoft YaHei, Arial">',
        f'<rect width="{W}" height="{H}" fill="#ffffff"/>',
        '<text x="60" y="40" font-size="24" fill="#111">M9 六层 1.6 mm 差分过孔通道 — 逐层版图</text>',
        f'<text x="60" y="66" font-size="13" fill="#555">60 mm 差分链路 · 线区 w={w * 1000:.1f} µm / gap={gap * 1000:.1f} µm（Zdiff 100 Ω 解析）'
        f' · 过孔 pitch {pitch:.4f} mm · 反焊盘长圆槽</text>',
    ]

    # ---------------------------------------------------------- layer panels
    for top_y, label, layer, note in panels:
        out.append(f'<rect x="{left}" y="{top_y}" width="{right - left}" height="{panel_h:.1f}" '
                   f'fill="#fbfbfb" stroke="#999" stroke-width="0.8"/>')
        out.append(f'<text x="{left - 12}" y="{top_y + 13:.1f}" text-anchor="end" '
                   f'font-size="14" fill="#111">{label}</text>')
        out.append(f'<text x="{right - 8}" text-anchor="end" y="{top_y + panel_h / 2 + 5:.1f}" font-size="11" fill="#333">{note}</text>')
        colour = next(c for lab, lay, c, _ in LAYERS if lay == layer)
        layer_shapes = [s for s in shapes if s.get("layer") == layer]
        # coplanar ground is poured under the traces: draw it first
        layer_shapes.sort(key=lambda s: 0 if str(s.get("name", "")).startswith("cpw_gnd_") else 1)
        for s in layer_shapes:
            if s.get("layer") != layer:
                continue
            if s.get("kind") == "polygon":
                pts = " ".join(f"{X(p[0]):.2f},{Y(p[1], top_y):.2f}" for p in s["points"])
                out.append(f'<polygon points="{pts}" fill="{colour}" '
                           f'fill-opacity="{"0.22" if str(s.get("name", "")).startswith("cpw_gnd_") else "0.95"}" '
                           f'stroke="{colour}" '
                           f'stroke-width="{"0.3" if str(s.get("name", "")).startswith("cpw_gnd_") else "0.8"}"/>')
            elif s.get("kind") == "rect":
                out.append(f'<rect x="{X(s["x"]):.2f}" y="{Y(s["y"] + s["h"], top_y):.2f}" '
                           f'width="{s["w"] * scale:.2f}" height="{s["h"] * scale:.2f}" '
                           f'fill="{colour}" fill-opacity="0.75" stroke="{colour}" stroke-width="0.5"/>')
        # vias that carry a pad on this layer
        for v in vias:
            if "sig" in v["name"]:
                on_layer = layer in ("ETCH_TOP", "ETCH_BOTTOM")
            else:
                on_layer = layer in ("INNER1", "INNER2", "INNER3", "INNER4")
            if not on_layer:
                continue
            r = max(v["pad_diameter"] / 2 * scale, 2.5)
            out.append(f'<circle cx="{X(v["x"]):.2f}" cy="{Y(v["y"], top_y):.2f}" r="{r:.2f}" '
                       f'fill="#7d3c98" fill-opacity="0.45" stroke="#4a235a" stroke-width="0.8"/>')
            out.append(f'<circle cx="{X(v["x"]):.2f}" cy="{Y(v["y"], top_y):.2f}" r="{max(v["diameter"] / 2 * scale, 1.4):.2f}" '
                       f'fill="#ffffff" stroke="#4a235a" stroke-width="0.6"/>')

    # ---------------------------------------------------------------- zoom
    zx0, zx1 = via_x - 2.0, via_x + 2.0
    zy0, zy1 = -2.2, 2.2
    z_left, z_width = 110, 560
    zscale = z_width / (zx1 - zx0)
    z_height = (zy1 - zy0) * zscale

    def ZX(x: float) -> float:
        return z_left + (x - zx0) * zscale

    def ZY(yy: float) -> float:
        return zoom_y + (zy1 - yy) * zscale

    out.append(f'<rect x="{z_left}" y="{zoom_y}" width="{z_width}" height="{z_height:.1f}" '
               f'fill="#fbfbfb" stroke="#999" stroke-width="0.8"/>')
    out.append(f'<text x="{z_left}" y="{zoom_y - 8}" font-size="14" fill="#222">⑦ 过孔/反焊盘放大（4 × 4.4 mm）</text>')
    out.append(f'<defs><clipPath id="zoomClip"><rect x="{z_left}" y="{zoom_y}" '
               f'width="{z_width}" height="{z_height:.1f}"/></clipPath></defs>')
    out.append('<g clip-path="url(#zoomClip)">')
    for layer in ("INNER1", "ETCH_BOTTOM", "ETCH_TOP"):
        colour = next(c for lab, lay, c, _ in LAYERS if lay == layer)
        for s in shapes:
            if s.get("layer") != layer or s.get("kind") != "polygon":
                continue
            pts = " ".join(f"{ZX(p[0]):.2f},{ZY(p[1]):.2f}" for p in s["points"])
            if str(s.get("name", "")).startswith("cpw_gnd_"):
                out.append(f'<polygon points="{pts}" fill="#ffffff" fill-opacity="0.5" '
                           f'stroke="#7f8c8d" stroke-width="0.8" stroke-dasharray="4 3"/>')
            else:
                out.append(f'<polygon points="{pts}" fill="{colour}" fill-opacity="0.5" stroke="{colour}" stroke-width="0.8"/>')
    for v in vias:
        out.append(f'<circle cx="{ZX(v["x"]):.2f}" cy="{ZY(v["y"]):.2f}" r="{v["pad_diameter"] / 2 * zscale:.2f}" '
                   f'fill="#7d3c98" fill-opacity="0.35" stroke="#4a235a" stroke-width="1"/>')
        out.append(f'<circle cx="{ZX(v["x"]):.2f}" cy="{ZY(v["y"]):.2f}" r="{v["diameter"] / 2 * zscale:.2f}" '
                   f'fill="#ffffff" stroke="#4a235a" stroke-width="1"/>')
    out.append('</g>')

    # ------------------------------------------------------------- side view
    sx, sw = 720, 480
    layers = stack["layers_bottom_to_top"]
    total = sum(float(l["thickness_mm"]) for l in layers)
    body = 300
    unit = body / total
    band = 24
    out.append(f'<rect x="{sx}" y="{side_y}" width="{sw}" height="{band * len(layers) + 30}" '
               f'fill="#fbfbfb" stroke="#999" stroke-width="0.8"/>')
    out.append(f'<text x="{sx}" y="{side_y - 8}" font-size="14" fill="#222">⑧ 叠层剖面（11 层，1.6 mm）</text>')
    yy = side_y + 18
    for l in reversed(layers):
        h = max(float(l["thickness_mm"]) * unit, 3.0)
        if l["kind"] == "conductor":
            fill = "#c0392b" if l["name"] == "ETCH_TOP" else ("#2471a3" if l["name"] == "ETCH_BOTTOM" else "#b7950b")
        else:
            fill = "#d6eaf8"
        out.append(f'<rect x="{sx + 120}" y="{yy:.2f}" width="{sw - 220}" height="{h:.2f}" '
                   f'fill="{fill}" stroke="#888" stroke-width="0.4"/>')
        out.append(f'<text x="{sx + 114}" y="{yy + max(h / 2 + 3, 8):.2f}" text-anchor="end" font-size="9" fill="#333">{l["name"]}</text>')
        out.append(f'<text x="{sx + sw - 94}" y="{yy + max(h / 2 + 3, 8):.2f}" font-size="9" fill="#555">'
                   f'{float(l["thickness_mm"]) * 1000:.0f} µm</text>')
        yy += h + 0.6

    # ---------------------------------------------------------------- footer
    fy = H - 96
    out.append(f'<text x="60" y="{fy}" font-size="13" fill="#111">图例</text>')
    out.append(f'<text x="60" y="{fy + 22}" font-size="12" fill="#333">'
               f'L1/L6 = 信号层（差分线，斜角收拢到过孔）；L2–L5 = 地平面，L2/L5 在孔位处挖长圆反焊盘</text>')
    out.append(f'<text x="60" y="{fy + 44}" font-size="12" fill="#333">'
               f'紫色圆 = 过孔焊盘 Ø0.457 mm；白色圆心 = 钻孔 Ø0.254 mm；信号孔 2 个 + 地孔 4 个</text>')
    out.append(f'<text x="60" y="{fy + 66}" font-size="12" fill="#333">'
               f'反焊盘 = 2 × Ø1.448 mm 圆 ∪ 1.448 × 0.757 mm 方框（PPT p27/p28 参数）</text>')
    out.append("</svg>")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(out), encoding="utf-8")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
