#!/usr/bin/env python3
"""生成差分过孔通道的 layout JSON（参数化建模边界改造 阶段 A）。

边界约定（`docs/arch/ARCH_LAYOUT_CODE_CONSTRAINT.md` LAYOUT-CODE-01）：
**几何全部在这里用代码算出来并落成文件**；HFSS 只负责导入 + 建端口 + 求解。
因此本脚本**不启动 AEDT**，只消费 `spec` 并复用 `simads.hfss.via_channel.build_design`
（那是一个纯计算的几何计划），把它翻译成 layout JSON 的 `shapes` / `ports`。

输入：spec JSON（体积参数、37 个 design variable 的来源）
输出：layout JSON（shapes + ports + metadata.params + 自检结果）

用法：
    python tools/layout/generate_diff_via_channel_layout.py \
        --spec projects/Diff_Via_Sim/rebuild/quick/spec.json \
        --out  projects/Diff_Via_Sim/layout/quick/layout.json
    # 可选：--parity build.json  与现有 AEDT 工程的几何 bbox 对照
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(r"D:\Work\ADS_AUTO_SIM")
sys.path.insert(0, str(REPO / "src"))

from simads.hfss.via_channel import (  # noqa: E402
    Spec, build_design, design_variables,
)

STACKUP_ID = "DIFF_VIA_6L_1P6358"
MIL_MM = 0.0254


def per_layer_antipad_radius_mm(spec, layer_idx: int) -> float:
    """Anti-pad radius for one inner layer.

    Per-layer parameterisation ("每一层都需要改动参数化"): the global
    ``via.anti_pad_radius_mil`` is the default, and
    ``via.anti_pad_radius_mil_by_layer`` overrides it per layer, e.g.
    ``{"L4": 40.0}`` widens only L4.
    """
    via = spec.via
    default = float(via.get("anti_pad_radius_mil", 28.5))
    by_layer = via.get("anti_pad_radius_mil_by_layer") or {}
    value = by_layer.get(f"L{layer_idx}", by_layer.get(str(layer_idx), default))
    return float(value) * MIL_MM


def layer_name(layer_idx: int | None) -> str:
    """Layout-JSON layer for copper shapes.

    The layout contract (`tools/check_layout_contract.py`) and the 3D Layout
    importer treat the generic name ``cond`` as copper and resolve the physical
    layer through ``metadata.stackup_id``; the real layer is still recorded per
    shape in ``metadata.copper_layer`` so nothing is lost.
    """
    return "cond"


def copper_layer_name(layer_idx: int | None) -> str:
    """Copper layer index (1..6) -> stackup layer name (L1..L6)."""
    if layer_idx and 1 <= int(layer_idx) <= 6:
        return f"L{int(layer_idx)}"
    return "cond"


def prim_to_shape(p) -> dict | None:
    """Prim (plane box / trace box / cylinder) -> layout JSON shape."""
    if p.role in ("drill", "antipad", "air", "port", "dielectric"):
        # drills/antipads/dielectrics are not layout copper: the drill and the
        # anti-pad are represented through the stackup/via definition and the
        # clearance windows, the dielectric comes from the stackup config.
        # (Emitting the 5 dielectric boxes as copper on net SIG_B shorted the
        # whole board and produced "ambiguous net assignment" in AEDT.)
        return None
    if p.kind == "cylinder":
        # barrels are the actual through vias (contract: layer must be "pcvia1");
        # the round pads are copper disks on a copper layer -> polygon approximation
        if p.name.startswith(("barrel_", "gnd_barrel_")):
            is_gnd = p.name.startswith("gnd_")
            # two traces = two nets; sharing one "SIG" net shorts the pair
            net = "GND" if is_gnd else ("SIG_A" if p.name.endswith("_a") else "SIG_B")
            return {
                "kind": "via",
                "layer": "pcvia1",
                "name": p.name,
                "x": round(p.cx, 6),
                "y": round(p.cy, 6),
                "diameter": round(2 * p.radius, 6),
                "pad_diameter": round(2 * getattr(p, "radius", p.radius), 6),
                "metadata": {
                    "net": net,
                    "role": "barrel",
                    # signal barrels run L1 -> L6; ground barrels tie the inner
                    # planes L2 -> L5 (multi-layer: the span is per-via)
                    "copper_layer": "L2" if is_gnd else "L1",
                    "via_top_layer": "L2" if is_gnd else "L1",
                    "via_bottom_layer": "L5" if is_gnd else "L6",
                },
            }
        return None
    return {
        "kind": "rect",
        "layer": layer_name(p.layer),
        "name": p.name,
        "x": round(p.x0, 6),
        "y": round(p.y0, 6),
        "w": round(p.dx, 6),
        "h": round(p.dy, 6),
        "metadata": {"net": ("GND" if p.name.startswith("plane_")
                             else ("SIG_A" if p.name.endswith("_a") else "SIG_B")),
                     "role": p.role,
                     "copper_layer": copper_layer_name(p.layer)},
    }


def pad_shape(p) -> dict:
    """Round pad (cylinder, role copper, name pad_*) -> polygon on its copper layer."""
    import math
    n = 24
    r = float(p.radius)
    pts = [[round(p.cx + r * math.cos(2 * math.pi * i / n), 6),
            round(p.cy + r * math.sin(2 * math.pi * i / n), 6)] for i in range(n)]
    return {
        "kind": "polygon",
        "layer": layer_name(p.layer),
        "name": p.name,
        "points": pts,
        "metadata": {"net": ("GND" if p.name.startswith("gnd_")
                             else ("SIG_A" if p.name.endswith("_a") else "SIG_B")),
                     "role": "pad", "diameter_mm": round(2 * r, 6),
                     "copper_layer": copper_layer_name(p.layer)},
    }


def port_shapes(design) -> list[dict]:
    """One port shape per terminal (contract: a port point must lie on metal).

    The two terminals of an end are declared as a differential pair in
    ``metadata.hfss.differential_pairs``; the actual port creation happens in
    HFSS (LAYOUT-CODE-01: ports are simulation setup, not layout).
    """
    out = []
    # Port numbers follow the 2-port convention the existing importer expects:
    # #1 = near end, #2 = far end (used to derive the reference-ground span),
    # #3/#4 = the second terminal of each end. The differential pairing is kept
    # in metadata.hfss.differential_pairs.
    number = 1
    pitch_half = (float(design.trace_w_mm) + float(design.trace_gap_mm)) / 2.0
    # AEDT 3D Layout rectangle edge order (as used by build_diff_via_pcb.py):
    #   0=bottom, 1=right, 2=top, 3=left
    # so the near end (x=0) is edge 3 and the far end (x=L) is edge 1. Each port
    # is declared together with a small *reference pad* on the reference layer:
    # `create_wave_port_from_two_conductors([signal, reference], [edge, ref_edge])`
    # is the binding that actually works (proven by build_diff_via_pcb.py).
    trace_name = {1: {("T1"): "trace_L1_a", ("T2"): "trace_L1_b"},
                  2: {("T1"): "trace_L6_a", ("T2"): "trace_L6_b"}}
    layer_of = {1: ("L1", "L2"), 2: ("L6", "L5")}
    for tag, sign in (("T1", -1.0), ("T2", 1.0)):
        for i, port in enumerate(design.ports, start=1):
            y0, y1 = port["y_mm"]
            cy = (y0 + y1) / 2.0
            width = float(design.trace_w_mm)
            sig_layer, ref_layer = layer_of[i]
            out.append({
                "kind": "port",
                "name": f"P{i}_{tag}",
                "number": number,
                "x": round(port["x_mm"], 6),
                "y": round(cy + sign * pitch_half, 6),
                "width": round(width, 6),
                "layer": "cond",
                "orientation_deg": 180.0 if i == 1 else 0.0,
                "reference": None,
                "metadata": {
                    "group": f"P{i}", "terminal": tag,
                    "hfss": {
                        "type": "edge-gap",
                        "primitive": trace_name[i][tag],
                        "edge": 3 if i == 1 else 1,
                        "ref_edge": 3 if i == 1 else 1,
                        "signal_layer": sig_layer,
                        "reference_layer": ref_layer,
                    },
                },
            })
            number += 1

    return out


def split_planes_around_clearances(shapes: list[dict], cutouts: list[tuple],
                                   layer: str | None = None) -> list[dict]:
    """Cut the anti-pad clearance out of every plane rectangle.

    3D Layout has no "void" primitive in this schema, so a plane with a clearance
    is materialised as up to four rectangles around the clearance window. Without
    this the signal via barrel touches the inner planes and AEDT reports
    "ambiguous net assignment ... may result from a short".
    """
    out: list[dict] = []
    for s in shapes:
        if s["kind"] != "rect" or not str(s.get("name", "")).startswith("plane_"):
            out.append(s)
            continue
        if layer is not None:
            meta = s.get("metadata") or {}
            if meta.get("copper_layer") != layer:
                out.append(s)
                continue
        x0, y0 = float(s["x"]), float(s["y"])
        x1, y1 = x0 + float(s["w"]), y0 + float(s["h"])
        for (cx0, cy0, cx1, cy1) in cutouts:
            if cx1 <= x0 or cx0 >= x1 or cy1 <= y0 or cy0 >= y1:
                continue
            ix0, iy0 = max(x0, cx0), max(y0, cy0)
            ix1, iy1 = min(x1, cx1), min(y1, cy1)
            base = s["name"]
            pieces = {
                f"{base}_w": (x0, y0, ix0, y1),
                f"{base}_e": (ix1, y0, x1, y1),
                f"{base}_s": (ix0, y0, ix1, iy0),
                f"{base}_n": (ix0, iy1, ix1, y1),
            }
            for nm, (px0, py0, px1, py1) in pieces.items():
                if px1 - px0 > 1e-9 and py1 - py0 > 1e-9:
                    out.append({**s, "name": nm, "x": round(px0, 6), "y": round(py0, 6),
                                "w": round(px1 - px0, 6), "h": round(py1 - py0, 6)})
            break
        else:
            out.append(s)
    return out


def _unused_port_shapes(design) -> list[dict]:
    """Kept for reference: the previous per-end loop (2 ports, both terminals)."""
    out = []
    number = 1
    for i, port in enumerate(design.ports, start=1):
        y0, y1 = port["y_mm"]
        half = (y1 - y0) / 2.0
        # two terminals sit at the two trace centres (pair pitch / 2)
        cy = (y0 + y1) / 2.0
        pitch_half = abs(port.get("terminals_y", [cy - half / 2, cy + half / 2])[1]
                         - port.get("terminals_y", [cy - half / 2, cy + half / 2])[0]) / 2.0
        width = float(design.trace_w_mm)
        names = []
        for tag, sign in (("T1", -1.0), ("T2", 1.0)):
            name = f"P{i}_{tag}"
            names.append(name)
            out.append({
                "kind": "port",
                "name": name,
                "number": number,
                "x": round(port["x_mm"], 6),
                "y": round(cy + sign * pitch_half, 6),
                "width": round(width, 6),
                "layer": "cond",
                "orientation_deg": 180.0 if i == 1 else 0.0,
                "reference": None,
                "metadata": {"group": f"P{i}", "terminal": tag},
            })
            number += 1
        out[-2]["metadata"]["hfss"] = {
            "differential_pairs": [{
                "name": f"DIFF_P{i}",
                "common_name": f"COMM_P{i}",
                "positive": names[0],
                "negative": names[1],
                "differential_reference_ohm": 100.0,
                "common_reference_ohm": 25.0,
            }],
        }
    return out


def geometry_check(shapes: list[dict], design) -> dict:
    rects = [s for s in shapes if s["kind"] == "rect"]
    vias = [s for s in shapes if s["kind"] == "via"]
    polys = [s for s in shapes if s["kind"] == "polygon"]
    area = sum(s["w"] * s["h"] for s in rects) + sum(0.0 for _ in polys)
    xs = [s["x"] for s in rects] + [s["x"] for s in vias]
    ys = [s["y"] for s in rects] + [s["y"] for s in vias]
    xe = [s["x"] + s["w"] for s in rects]
    ye = [s["y"] + s["h"] for s in rects]
    return {
        "counts": {"rect": len(rects), "via": len(vias), "polygon": len(polys),
                   "signal_vias": sum(1 for v in vias if v["metadata"]["net"] == "SIG"),
                   "ground_vias": sum(1 for v in vias if v["metadata"]["net"] == "GND")},
        "copper_area_mm2": round(area, 4),
        "bbox_mm": [[round(min(xs), 6), round(min(ys), 6)],
                    [round(max(xe), 6), round(max(ye), 6)]],
        "expected": {"trace_prims": sum(1 for p in design.primitives
                                        if p.kind == "box" and p.name.startswith("trace_")),
                     "plane_prims": sum(1 for p in design.primitives
                                        if p.name.startswith("plane_")),
                     "via_prims": sum(1 for p in design.primitives if p.kind == "cylinder"
                                      and p.role == "copper")},
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--parity", type=Path, default=None,
                    help="optional build.json to compare the bbox against")
    args = ap.parse_args(argv)

    spec = Spec.load(args.spec)
    design = build_design(spec)

    shapes = []
    for p in design.primitives:
        if p.kind == "cylinder" and p.role == "copper" and p.name.startswith(
                ("pad_", "connector_pad_")):
            shapes.append(pad_shape(p))
            continue
        s = prim_to_shape(p)
        if s:
            shapes.append(s)
    # plane clearances, PER LAYER: each inner layer gets its own anti-pad window
    # (radius may differ per layer through via.anti_pad_radius_mil_by_layer), so
    # "每一层都需要改动参数化" holds for the planes, not just the signal layers.
    via_x_mm = float(design.spec.stackup["signal_via_center_x_mm"])
    pitch_mm = float(design.spec.via["pair_pitch_mil"]) * MIL_MM
    for layer_idx in range(2, 6):
        r = per_layer_antipad_radius_mm(design.spec, layer_idx)
        window = (via_x_mm - r, -pitch_mm / 2.0 - r, via_x_mm + r, pitch_mm / 2.0 + r)
        shapes = split_planes_around_clearances(shapes, [window], layer=f"L{layer_idx}")

    def reference_piece(x: float, y: float, layer: str) -> str | None:
        """Name of the plane piece on `layer` that contains the point."""
        for s in shapes:
            if s.get("kind") != "rect":
                continue
            meta = s.get("metadata") or {}
            if meta.get("net") != "GND" or meta.get("copper_layer") != layer:
                continue
            if s["x"] <= x <= s["x"] + s["w"] and s["y"] <= y <= s["y"] + s["h"]:
                return s["name"]
        return None
    ports = port_shapes(design)
    # attach each port to the reference plane piece it actually sits over
    ref_layer_of = {"P1": "L2", "P2": "L5"}
    for p in ports:
        group = str(p["metadata"]["group"])
        piece = reference_piece(float(p["x"]), float(p["y"]), ref_layer_of.get(group, "L2"))
        if piece:
            p["metadata"]["hfss"]["reference_primitive"] = piece

    # reference pads for `create_wave_port_from_two_conductors`: a small ground
    # pad on the reference layer right under each trace end
    ref_pads = []
    port_meta = {p["name"]: p for p in ports}
    for p in ports:
        hfss = p["metadata"]["hfss"]
        ref_layer = hfss["reference_layer"]
        w = float(p["width"])
        name = f"ref_pad_{p['name']}"
        ref_pads.append({
            "kind": "rect", "layer": "cond", "name": name,
            "x": round(float(p["x"]) - (w / 2.0 if hfss["edge"] == 3 else 0.0), 6),
            "y": round(float(p["y"]) - w / 2.0, 6),
            "w": round(w, 6), "h": round(w, 6),
            "metadata": {"net": "GND", "copper_layer": ref_layer, "role": "port_reference_pad"},
        })
        hfss["reference_primitive"] = name
    shapes.extend(ref_pads)
    check = geometry_check(shapes, design)

    # board outline: 3D Layout needs an explicit boundary; keep it slightly larger
    # than the copper band so nothing is clipped at the edge
    st = spec.stackup
    board_l = float(st["line_length_top_mm"]) + float(st["line_length_bottom_mm"])
    board_w = float(st["board_width_mm"])
    boundary = {"kind": "boundary", "layer": "EM_BOUNDARY", "name": "board_outline",
                "x": -1.0, "y": round(-board_w / 2.0 - 1.0, 6),
                "w": round(board_l + 2.0, 6), "h": round(board_w + 2.0, 6)}

    payload = {
        "units": "mm",
        "layout_id": f"{spec.raw.get('name', 'diff_via_channel')}_layout",
        # the layout contract requires the generic copper/via layer names; the
        # physical stackup layer of every shape is kept in metadata.copper_layer
        "layers": [
            {"name": "cond", "purpose": "metal"},
            {"name": "pcvia1", "purpose": "via"},
            {"name": "EM_BOUNDARY", "purpose": "drawing"},
        ],
        "shapes": [boundary] + shapes + ports,
        "ports": ports,
        "metadata": {
            "layout_id": f"{spec.raw.get('name', 'diff_via_channel')}_layout",
            "stackup_id": STACKUP_ID,
            "generator": "tools/layout/generate_diff_via_channel_layout.py",
            "source_spec": str(args.spec),
            "stage": design.stage,
            "port_scheme": design.port_scheme,
            "bottom_layer": design.bottom_layer,
            "stub_mm": design.stub_mm,
            "params": design_variables(design),
            "layer_map": {f"L{i}": "signal" if i in (1, 6) else "reference_ground"
                          for i in range(1, 7)},
            "layer_map_version": "profile-default-v1",
            "hfss": {
                "differential_pairs": [
                    {"name": "DIFF_P1", "common_name": "COMM_P1",
                     "positive": "P1_T1", "negative": "P1_T2",
                     "differential_reference_ohm": 100.0, "common_reference_ohm": 25.0},
                    {"name": "DIFF_P2", "common_name": "COMM_P2",
                     "positive": "P2_T1", "negative": "P2_T2",
                     "differential_reference_ohm": 100.0, "common_reference_ohm": 25.0},
                ],
            },
            "geometry_validation": check,
            "suppress_default_reference_ground_plane": True,
            "note": "geometry only; ports are created in HFSS from ports[].metadata.hfss",
        },
    }

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    result = {"wrote": str(args.out), "shapes": len(shapes), "ports": len(ports),
              "check": check["counts"], "bbox": check["bbox_mm"]}

    if args.parity and args.parity.exists():
        b = json.loads(args.parity.read_text(encoding="utf-8"))
        solids = b.get("solids") or []
        old = {}
        for s in solids:
            nm = s.get("name", "")
            old.setdefault("all", []).append(s["bbox_mm"])
        # compare overall xy bbox of the AEDT model against the layout bbox
        xs = [bb[0][0] for bb in old.get("all", [])]
        ys = [bb[0][1] for bb in old.get("all", [])]
        xe = [bb[1][0] for bb in old.get("all", [])]
        ye = [bb[1][1] for bb in old.get("all", [])]
        if xs:
            parity = {"aedt_bbox_mm": [[round(min(xs), 6), round(min(ys), 6)],
                                       [round(max(xe), 6), round(max(ye), 6)]],
                      "layout_bbox_mm": check["bbox_mm"],
                      "note": "AEDT bbox includes the air box; compare only the copper band"}
            result["parity"] = parity
            parity_path = args.out.with_name(args.out.stem + "_parity.json")
            parity_path.write_text(json.dumps(parity, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
