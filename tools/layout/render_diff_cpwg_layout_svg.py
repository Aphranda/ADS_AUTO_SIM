#!/usr/bin/env python3
"""Layout drawing v0.3 - two variants, 45 deg launch orientation.

① 全差分    : pair stays w_diff / s_diff (100 ohm coupled) and fans out at 45 deg
              to two launches 10 mm apart -> impedance rises where coupling is lost.
② 差分转单端: the fan-out also tapers the width to w50, so each branch keeps
              50 ohm after the coupling disappears.

Both share the stack-up, the material, the 10 mm launch pitch and the 45 deg
coaxial axis.  All numbers come from the blocks below.
"""
from __future__ import annotations

import math
import os

import numpy as np

GEOM = dict(
    w_diff=0.357, s_diff=0.200, g_diff=0.150,
    w50=0.437, g50=0.150,
    h=0.203, t=0.035,
    pad_d=1.20, antipad_d=2.00, via_ring_r=3.20, via_d=0.25, n_vias=12, via_pitch=0.30,
    fan_x0=20.0, pitch=16.0, r_fan=4.0,
    x_pad=20.0 + 4.0 * 0.70710678 + (8.0 - (0.4065 + 4.0 * 0.29289322)),
    board_l=42.0, board_w=28.0, nut_od=11.5,
    z_pad_v1=55.9, z_pad_v2=50.1,
)

W, H = 1600, 1240
FONT = "'Microsoft YaHei','Segoe UI',sans-serif"
CU, CU_EDGE = "#c08a2e", "#5d3f10"
SUB, SUB_EDGE = "#f7f1e3", "#8b7f68"
DIM, NOTE, GREY, BLUE = "#0e8177", "#a94f39", "#9aa39f", "#2f6f8f"

out: list[str] = []
add = out.append


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def text(x, y, s, size=12, fill="#222", anchor="start", weight="normal", extra=""):
    add(f'<text x="{x:.1f}" y="{y:.1f}" font-family="{FONT}" font-size="{size}" fill="{fill}" '
        f'text-anchor="{anchor}" font-weight="{weight}" {extra}>{esc(s)}</text>')


def line(x1, y1, x2, y2, stroke="#222", width=1.0, dash=None, opacity=1.0):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    add(f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{stroke}" '
        f'stroke-width="{width}" stroke-linecap="round" opacity="{opacity}"{d}/>')


def polygon(pts, fill, stroke="none", width=0.6, opacity=1.0):
    p = " ".join(f"{x:.2f},{y:.2f}" for x, y in pts)
    add(f'<polygon points="{p}" fill="{fill}" stroke="{stroke}" stroke-width="{width}" opacity="{opacity}"/>')


def circle(cx, cy, r, fill="none", stroke="#222", width=1.0, dash=None):
    ds = f' stroke-dasharray="{dash}"' if dash else ""
    add(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{r:.2f}" fill="{fill}" stroke="{stroke}" stroke-width="{width}"{ds}/>')


def arrow(x, y, ang, color=DIM, size=5.5):
    a = math.radians(ang)
    p1 = (x - size * math.cos(a - 0.34), y - size * math.sin(a - 0.34))
    p2 = (x - size * math.cos(a + 0.34), y - size * math.sin(a + 0.34))
    add(f'<path d="M{x:.2f},{y:.2f} L{p1[0]:.2f},{p1[1]:.2f} L{p2[0]:.2f},{p2[1]:.2f} Z" fill="{color}"/>')


def dim_h(x1, x2, y, label, size=10.5, color=DIM):
    if abs(x2 - x1) < 10:
        return
    line(x1, y, x2, y, color, 0.9)
    line(x1, y - 4, x1, y + 4, color, 0.9)
    line(x2, y - 4, x2, y + 4, color, 0.9)
    arrow(x1, y, 180, color)
    arrow(x2, y, 0, color)
    text((x1 + x2) / 2, y - 5, label, size, color, "middle")


def dim_v(y1, y2, x, label, size=10.5, color=DIM):
    if abs(y2 - y1) < 8:
        return
    line(x, y1, x, y2, color, 0.9)
    line(x - 4, y1, x + 4, y1, color, 0.9)
    line(x - 4, y2, x + 4, y2, color, 0.9)
    arrow(x, y1, 270, color)
    arrow(x, y2, 90, color)
    cy = (y1 + y2) / 2
    text(x - 5, cy, label, size, color, "middle",
         extra=f'transform="rotate(-90 {x - 5:.1f} {cy:.1f})"')


class Panel:
    def __init__(self, x0, y0, s):
        self.x0, self.y0, self.s = x0, y0, s

    def X(self, x):
        return self.x0 + x * self.s

    def Y(self, y):
        return self.y0 + (GEOM["board_w"] / 2 - y) * self.s


def band(p: Panel, pts_mm, width_at, fill, stroke="none"):
    """Polygon following pts, offset by +-width/2 along the local normal."""
    left, right = [], []
    n = len(pts_mm)
    for i, (x, y) in enumerate(pts_mm):
        x_prev, y_prev = pts_mm[max(0, i - 1)]
        x_next, y_next = pts_mm[min(n - 1, i + 1)]
        dx, dy = x_next - x_prev, y_next - y_prev
        L = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / L, dx / L
        hw = width_at(x) / 2
        left.append((p.X(x + nx * hw), p.Y(y + ny * hw)))
        right.append((p.X(x - nx * hw), p.Y(y - ny * hw)))
    polygon(left + right[::-1], fill, stroke)


def resample(pts_mm, step=0.05):
    out = [pts_mm[0]]
    for (x0, y0), (x1, y1) in zip(pts_mm, pts_mm[1:]):
        d = math.hypot(x1 - x0, y1 - y0)
        n = max(1, int(d / step))
        for i in range(1, n + 1):
            out.append((x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n))
    return out


def fence(p, pts_mm, width_fn, other_pts, pitch=0.30, offset=0.45, via_r=0.15,
          keep_out=0.85):
    """Ground stitching vias along both sides of a CPWG trace."""
    dense = resample(pts_mm, 0.05)
    other = np.array(other_pts) if other_pts is not None else None
    acc, nxt = 0.0, 0.0
    for i in range(1, len(dense)):
        x0, y0 = dense[i - 1]
        x1, y1 = dense[i]
        acc += math.hypot(x1 - x0, y1 - y0)
        if acc < nxt:
            continue
        nxt += pitch
        d = math.hypot(x1 - x0, y1 - y0) or 1.0
        nx, ny = -(y1 - y0) / d, (x1 - x0) / d
        hw = width_fn(x1) / 2 + offset
        for side in (+1, -1):
            vx, vy = x1 + nx * side * hw, y1 + ny * side * hw
            if other is not None:
                if np.min(np.hypot(other[:, 0] - vx, other[:, 1] - vy)) < keep_out:
                    continue
            circle(p.X(vx), p.Y(vy), via_r * p.s, fill="#3a3a3a", stroke="none")


def connector(p, x, y, sign, ring_r, n_vias, pad_d, antipad_d, body_r=4.955, label=None):
    """Top launch TLF50-001 seen from above (dims from the outline drawing)."""
    px, py = p.X(x), p.Y(y)
    # body OD .390 in = 9.91 mm
    circle(px, py, body_r * p.s, fill="none", stroke=GREY, width=1.3, dash="10 6")
    # coupling-nut envelope (assumed, to be replaced by the real OD)
    circle(px, py, (GEOM["nut_od"] / 2) * p.s, fill="none", stroke="#b3a58a", width=1.0, dash="2 4")
    # metal grounding ring OD .171 in = 4.34 mm, ID .049 in = 1.25 mm
    circle(px, py, 2.17 * p.s, fill="none", stroke="#8e6f3a", width=1.1, dash="5 3")
    circle(px, py, 0.625 * p.s, fill="none", stroke="#8e6f3a", width=1.1, dash="5 3")
    # 2X #0-80 UNF mounting screws, perpendicular to the launch axis
    ang_h = math.radians(45 * sign + 90)
    for dh in (+3.4, -3.4):
        circle(px + dh * math.cos(ang_h) * p.s, py - dh * math.sin(ang_h) * p.s,
               0.76 * p.s, fill="none", stroke=GREY, width=1.0, dash="4 3")
    # L2 antipad + via ring
    circle(px, py, (antipad_d / 2) * p.s, fill="none", stroke=DIM, width=1.2, dash="6 4")
    circle(px, py, ring_r * p.s, fill="none", stroke=BLUE, width=1.0, dash="3 3")
    for k in range(n_vias):
        aa = 2 * math.pi * k / n_vias + math.pi / 8
        circle(px + ring_r * p.s * math.cos(aa), py - ring_r * p.s * math.sin(aa),
               (GEOM["via_d"] / 2) * p.s, fill="#2f2f2f")
    # pad + centre pin footprint
    circle(px, py, (pad_d / 2) * p.s, fill=CU, stroke=CU_EDGE, width=1.2)
    circle(px, py, 0.625 * p.s, fill="none", stroke="#2f2f2f", width=0.9, dash="3 2")
    # 45 deg coax axis, pointing outwards and away from the pair
    ang = 45 * sign
    L = 7.5 * p.s
    ax, ay = px + L * math.cos(math.radians(ang)), py - L * math.sin(math.radians(ang))
    line(px, py, ax, ay, NOTE, 1.2, dash="7 4")
    arrow(ax, ay, ang if sign > 0 else ang, NOTE, 6.0)
    text(ax + 6 * math.cos(math.radians(ang)), ay - 6 * math.sin(math.radians(ang)) + (12 if sign > 0 else -4),
         "45°", 10.5, NOTE, weight="700")
    if label:
        text(px - 5.6 * p.s, py + 18 * sign, label, 11, "#4a5a55", "middle", extra="")


def fan_path(sign, x0, y0, y1, r):
    """45 deg arc (tangent at both ends) followed by a straight 45 deg run to the pad."""
    pts = []
    n = 48
    for i in range(n + 1):
        th = math.radians(45.0) * i / n
        pts.append((x0 + r * math.sin(th), sign * (y0 + r * (1 - math.cos(th)))))
    x_arc, y_arc = pts[-1][0], abs(pts[-1][1])
    dy = y1 - y_arc
    n2 = max(2, int(math.hypot(dy, dy) / 0.2))
    for i in range(1, n2 + 1):
        pts.append((x_arc + dy * i / n2, sign * (y_arc + dy * i / n2)))
    return pts, x_arc


# --------------------------------------------------------------------------- #
# frame
# --------------------------------------------------------------------------- #
add(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">')
add('<defs><pattern id="pour" width="10.5" height="10.5" patternUnits="userSpaceOnUse" '
    'patternTransform="rotate(45)"><rect width="10.5" height="10.5" fill="#f4e8cf"/>'
    '<line x1="0" y1="0" x2="0" y2="10.5" stroke="#c08a2e" stroke-width="3.6"/></pattern></defs>')
add(f'<rect width="{W}" height="{H}" fill="#ffffff"/>')
text(40, 40, "100 Ω 差分 CPWG · 版图 v0.3：① 全差分 与 ② 差分转单端（连接器同轴轴各向外偏 45°）", 19, "#1c2b27", weight="700")
text(40, 64, "RO4003C 4 层板，只建模 L1/L2 · 单位 mm · 两版共用叠层/材料/频段（0.1–40 GHz）· launch pitch 16.0（本体 Ø9.91；螺母包络 Ø11.5 也已让开）", 11.5, "#6b7a75")
text(40, 84, "连接器尺寸取自 TLF50-001_Outline.pdf（2.40 mm Top Launch，50 GHz）；pad/antipad/地孔环仍为初值", 11.5, NOTE)

GS = 13.5
p1 = Panel(80, 180, GS)
p2 = Panel(80, 740, GS)

for p, title, sub in (
    (p1, "① 全差分：w_diff / s_diff 不变，45° 扇出到两个 launch",
     "分叉后耦合消失，单线仍是 0.357 宽 → 端接处约 56 Ω（差分 112 Ω），TDR 约有 +12% 上冲"),
    (p2, "② 差分转单端：扇出同时把线宽锥到 w50，各段保持 50 Ω",
     "耦合消失的同时补偿线宽 → 端接处约 49 Ω，这是本例程的主线版本"),
):
    add(f'<rect x="{p.X(0):.1f}" y="{p.Y(GEOM["board_w"] / 2):.1f}" '
        f'width="{GEOM["board_l"] * p.s:.1f}" height="{GEOM["board_w"] * p.s:.1f}" '
        f'fill="url(#pour)" stroke="{CU_EDGE}" stroke-width="1.6"/>')
    text(p.X(0), p.Y(GEOM["board_w"] / 2) - 34, title, 14, "#1c2b27", weight="700")
    text(p.X(0), p.Y(GEOM["board_w"] / 2) - 16, sub, 10.8, "#6b7a75")

# --- panel 1 -----------------------------------------------------------------
y0 = GEOM["s_diff"] / 2 + GEOM["w_diff"] / 2
paths = {}
for sign in (+1, -1):
    fan, xs = fan_path(sign, GEOM["fan_x0"], y0, GEOM["pitch"] / 2, GEOM["r_fan"])
    head = [(x, sign * y0) for x in [GEOM["fan_x0"] * i / 60 for i in range(60)]]
    paths[sign] = head + fan
    band(p1, paths[sign], lambda x: GEOM["w_diff"] + 2 * GEOM["g_diff"], SUB)
    band(p1, paths[sign], lambda x: GEOM["w_diff"], CU, CU_EDGE)
for sign in (+1, -1):
    fence(p1, paths[sign], lambda x: GEOM["w_diff"], paths[-sign], pitch=GEOM["via_pitch"])
    connector(p1, GEOM["x_pad"], sign * GEOM["pitch"] / 2, sign,
              GEOM["via_ring_r"], GEOM["n_vias"], GEOM["pad_d"], GEOM["antipad_d"],
              label=f"J{1 if sign > 0 else 2}")

line(p1.X(0), p1.Y(-0.8), p1.X(0), p1.Y(0.8), "#c0392b", 2.2)
circle(p1.X(0), p1.Y(y0), 3.2, fill="#c0392b")
circle(p1.X(0), p1.Y(-y0), 3.2, fill="#c0392b")
text(p1.X(0) - 6, p1.Y(2.6), "P1", 11, "#c0392b", weight="700")
dim_h(p1.X(0), p1.X(GEOM["fan_x0"]), p1.Y(-GEOM["board_w"] / 2) + 26, f"l_diff = {GEOM['fan_x0']:g}")
dim_h(p1.X(GEOM["fan_x0"]), p1.X(xs), p1.Y(-GEOM["board_w"] / 2) + 26, f"R{GEOM['r_fan']:g} 圆弧")

dim_v(p1.Y(GEOM["pitch"] / 2), p1.Y(-GEOM["pitch"] / 2), p1.X(GEOM["board_l"]) + 24,
      f"pitch = {GEOM['pitch']:g}")
text(p1.X(0), p1.Y(-GEOM["board_w"] / 2) + 46,
     f"w_diff = {GEOM['w_diff']:g}，s_diff = {GEOM['s_diff']:g}，g = {GEOM['g_diff']:g}"
     f"　→　焊盘处单线等效 {GEOM['z_pad_v1']:g} Ω", 10.5, "#6b7a75")

# --- panel 2 -----------------------------------------------------------------
paths2 = {}
for sign in (+1, -1):
    fan, xs = fan_path(sign, GEOM["fan_x0"], y0, GEOM["pitch"] / 2, GEOM["r_fan"])
    head = [(x, sign * y0) for x in [GEOM["fan_x0"] * i / 60 for i in range(60)]]
    paths2[sign] = head + fan

    def w2(x, _xs=xs):
        if x <= GEOM["fan_x0"]:
            return GEOM["w_diff"]
        if x <= _xs:
            return GEOM["w_diff"] + (GEOM["w50"] - GEOM["w_diff"]) * (x - GEOM["fan_x0"]) / (_xs - GEOM["fan_x0"])
        return GEOM["w50"]

    def g2(x):
        return GEOM["g_diff"] if x <= GEOM["fan_x0"] else GEOM["g50"]

    band(p2, paths2[sign], lambda x, _w=w2, _g=g2: _w(x) + 2 * _g(x), SUB)
    band(p2, paths2[sign], w2, CU, CU_EDGE)
for sign in (+1, -1):
    fence(p2, paths2[sign], lambda x: GEOM["w_diff"] if x <= GEOM["fan_x0"] else GEOM["w50"],
          paths2[-sign], pitch=GEOM["via_pitch"])
    connector(p2, GEOM["x_pad"], sign * GEOM["pitch"] / 2, sign,
              GEOM["via_ring_r"], GEOM["n_vias"], GEOM["pad_d"], GEOM["antipad_d"],
              label=f"J{1 if sign > 0 else 2}")

line(p2.X(0), p2.Y(-0.8), p2.X(0), p2.Y(0.8), "#c0392b", 2.2)
circle(p2.X(0), p2.Y(y0), 3.2, fill="#c0392b")
circle(p2.X(0), p2.Y(-y0), 3.2, fill="#c0392b")
text(p2.X(0) - 6, p2.Y(2.6), "P1", 11, "#c0392b", weight="700")
dim_h(p2.X(0), p2.X(GEOM["fan_x0"]), p2.Y(-GEOM["board_w"] / 2) + 26, f"l_diff = {GEOM['fan_x0']:g}")
dim_h(p2.X(GEOM["fan_x0"]), p2.X(xs), p2.Y(-GEOM["board_w"] / 2) + 26, f"R{GEOM['r_fan']:g} 圆弧 + 锥形")

dim_v(p2.Y(GEOM["pitch"] / 2), p2.Y(-GEOM["pitch"] / 2), p2.X(GEOM["board_l"]) + 24,
      f"pitch = {GEOM['pitch']:g}")
text(p2.X(0), p2.Y(-GEOM["board_w"] / 2) + 46,
     f"w_diff {GEOM['w_diff']:g} → w50 {GEOM['w50']:g}，s_diff {GEOM['s_diff']:g} → {GEOM['pitch']:g}，"
     f"g = {GEOM['g50']:g}　→　焊盘处 {GEOM['z_pad_v2']:g} Ω", 10.5, "#6b7a75")

# --------------------------------------------------------------------------- #
# right column
# --------------------------------------------------------------------------- #
RX = 830
text(RX, 130, "截面 A-A：差分段 CPWG（① 与 ② 相同）", 13, "#1c2b27", weight="700")
CS = 150.0
ax, ay = RX + 190, 250
sw = 1.9
add(f'<rect x="{ax - sw / 2 * CS:.1f}" y="{ay:.1f}" width="{sw * CS:.1f}" height="{GEOM["h"] * CS:.1f}" fill="#efe3c8" stroke="{SUB_EDGE}" stroke-width="0.8"/>')
cuh = GEOM["t"] * CS
w, s, g = GEOM["w_diff"], GEOM["s_diff"], GEOM["g_diff"]


def draw_section_top(ax_, ay_, segs_, w_, g_):
    add(f'<rect x="{ax_ - sw / 2 * CS:.1f}" y="{ay_:.1f}" width="{sw * CS:.1f}" height="{GEOM["h"] * CS:.1f}" '
        f'fill="#efe3c8" stroke="{SUB_EDGE}" stroke-width="0.8"/>')
    add(f'<rect x="{ax_ - sw / 2 * CS:.1f}" y="{ay_:.1f}" width="{sw * CS:.1f}" height="{cuh:.1f}" fill="{CU}" stroke="{CU_EDGE}" stroke-width="0.7"/>')
    add(f'<rect x="{ax_ - sw / 2 * CS:.1f}" y="{ay_ + GEOM["h"] * CS:.1f}" width="{sw * CS:.1f}" height="{cuh:.1f}" fill="{CU}" stroke="{CU_EDGE}" stroke-width="0.7"/>')
    for (x0_, x1_, iscu) in segs_:
        add(f'<rect x="{ax_ + x0_ * CS:.1f}" y="{ay_:.1f}" width="{(x1_ - x0_) * CS:.1f}" height="{cuh:.1f}" '
            f'fill="{CU if iscu else "#efe3c8"}" stroke="{CU_EDGE if iscu else "none"}" stroke-width="0.5"/>')


segs_a = [(-sw / 2, -s / 2 - w - g, 1), (-s / 2 - w - g, -s / 2 - w, 0), (-s / 2 - w, -s / 2, 1),
          (-s / 2, s / 2, 0), (s / 2, s / 2 + w, 1), (s / 2 + w, s / 2 + w + g, 0), (s / 2 + w + g, sw / 2, 1)]
draw_section_top(ax, ay, segs_a, w, g)
dim_h(ax - s / 2 * CS, ax + s / 2 * CS, ay - 22, f"s {s:g}")
dim_h(ax + s / 2 * CS, ax + (s / 2 + w) * CS, ay - 44, f"w {w:g}")
dim_h(ax + (s / 2 + w) * CS, ax + (s / 2 + w + g) * CS, ay - 22, f"g {g:g}")
dim_v(ay, ay + GEOM["h"] * CS, ax - sw / 2 * CS - 20, f"h {GEOM['h']:g}")

text(RX, 370, "截面 B-B：单端段 CPWG（仅 ②）", 13, "#1c2b27", weight="700")
by = 490
w50, g50 = GEOM["w50"], GEOM["g50"]
segs_b = [(-sw / 2, -w50 / 2 - g50, 1), (-w50 / 2 - g50, -w50 / 2, 0), (-w50 / 2, w50 / 2, 1),
          (w50 / 2, w50 / 2 + g50, 0), (w50 / 2 + g50, sw / 2, 1)]
draw_section_top(ax, by, segs_b, w50, g50)
dim_h(ax - w50 / 2 * CS, ax + w50 / 2 * CS, by - 22, f"w50 {w50:g}")
dim_h(ax + w50 / 2 * CS, ax + (w50 / 2 + g50) * CS, by - 44, f"g50 {g50:g}")

# legend
text(RX, 590, "图例", 13, "#1c2b27", weight="700")
lx, ly = RX, 612
items = [("L1 铜皮", CU), ("净空 / 介质", SUB), ("L2 挖空 antipad", DIM),
         ("地孔环 / 缝合孔", BLUE), ("本体 Ø9.91（TLF50-001）", GREY)]
for i, (name, col) in enumerate(items):
    yy = ly + i * 20
    add(f'<rect x="{lx}" y="{yy - 9}" width="18" height="11" fill="{col}" stroke="{CU_EDGE}" stroke-width="0.5"/>')
    text(lx + 26, yy, name, 11, "#4a5a55")

# comparison table
text(RX + 250, 590, "两版对照（同叠层、同 pitch）", 13, "#1c2b27", weight="700")
rows = [
    ("分叉后线宽", f"{GEOM['w_diff']:g} 不变", f"{GEOM['w_diff']:g} → {GEOM['w50']:g}"),
    ("对内间距", f"{GEOM['s_diff']:g} → {GEOM['pitch']:g}", f"{GEOM['s_diff']:g} → {GEOM['pitch']:g}"),
    ("焊盘处单线阻抗", f"≈ {GEOM['z_pad_v1']:g} Ω", f"≈ {GEOM['z_pad_v2']:g} Ω"),
    ("差分/端口阻抗", "≈ 112 Ω（偏大 12%）", "≈ 100 Ω / 50 Ω"),
    ("主要失效", "TDR 上冲、回损差", "分叉处模式转换"),
]
yy = 616
for c0, c1, c2 in rows:
    text(RX + 250, yy, c0, 10.5, "#4a5a55", weight="700")
    text(RX + 380, yy, c1, 10.5, "#222")
    text(RX + 500, yy, c2, 10.5, "#222")
    yy += 20

# interference check against the TLF50-001 outline
text(RX, 748, "干涉检查：本体 Ø9.91（.390 in）", 13, "#1c2b27", weight="700")
irows = [("10.0", f"{10.0 - 9.91:+.2f}", f"{10.0 - 11.5:+.2f}", "相切"),
         ("12.0", f"{12.0 - 9.91:+.2f}", f"{12.0 - 11.5:+.2f}", "仍不足"),
         ("14.0", f"{14.0 - 9.91:+.2f}", f"{14.0 - 11.5:+.2f}", "仍不足"),
         ("16.0", f"{16.0 - 9.91:+.2f}", f"{16.0 - 11.5:+.2f}", "本版采用")]
yy = 772
text(RX, yy, "pitch", 10.5, "#4a5a55", weight="700")
text(RX + 66, yy, "对 Ø9.91", 10.5, "#4a5a55", weight="700")
text(RX + 150, yy, "对 Ø11.5", 10.5, "#4a5a55", weight="700")
text(RX + 240, yy, "结论", 10.5, "#4a5a55", weight="700")
yy += 19
for a, b, c, d in irows:
    text(RX, yy, a, 10.5, "#222")
    text(RX + 66, yy, b, 10.5, "#222")
    text(RX + 150, yy, c, 10.5, "#222")
    text(RX + 240, yy, d, 10.5, NOTE if d != "本版采用" else DIM)
    yy += 18

# notes
text(RX, yy + 16, "已按图纸确认（TLF50-001_Outline.pdf）", 13, "#1c2b27", weight="700")
notes = [
    "· 2.40 mm 接口 / 50 GHz；本体 Ø9.91；螺纹 M7×0.75",
    "· 接地环 OD Ø4.34、ID Ø1.25；环高 0.34~0.68",
    "· 2X #0-80 UNF 螺钉，位于同轴轴两侧（孔位示意 ±3.4）",
    "· 仍待定：中心针直径、pad/antipad 精确值、板边余量",
    "· 地孔：缝合孔 0.30 间距（λg/15 @40G），launch 环 12×Ø0.25",
]
yy += 40
for n in notes:
    text(RX, yy, n, 10.4, "#4a5a55")
    yy += 18

add("</svg>")

here = os.path.dirname(os.path.abspath(__file__))
dst = os.path.normpath(os.path.join(here, "..", "..", "docs", "assets", "layout_two_variants.svg"))
with open(dst, "w", encoding="utf-8") as fh:
    fh.write("\n".join(out))
print("wrote", dst, len("\n".join(out)))










