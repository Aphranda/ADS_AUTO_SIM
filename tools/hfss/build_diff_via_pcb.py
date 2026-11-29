"""Build the 60 mm differential-via channel as an HFSS 3D Layout PCB model.

This is the "PCB model" counterpart of the earlier 3D Modeler experiment: the
stackup comes from ``config/stackups/M9_6L_1P6MM.json`` (M9, conventional six
layer 1.6 mm), the copper/vias are layout primitives on named layers, and the
design is created through the repository's HFSS 3D Layout pipeline.

Layer plan (bottom -> top): ETCH_BOTTOM, PP, INNER4, CORE, INNER3, PP, INNER2,
CORE, INNER1, PP, ETCH_TOP.  Signal: ETCH_TOP (L1) and ETCH_BOTTOM (L6);
references: INNER1 (below L1) and INNER4 (above L6).
"""

from __future__ import annotations

import argparse
import json
import sys
from argparse import Namespace
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
SRC_ROOT = REPO_ROOT / "src"
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

from simads.config.stackups import load_stackup_config  # noqa: E402
from simads.hfss.aedt_startup import OperationLifecycle, apply_grpc_startup_compat  # noqa: E402
from simads.hfss.build import build_hfss_layout_project  # noqa: E402
from simads.hfss.session import Hfss3dLayoutSessionConfig, open_hfss3dlayout_session  # noqa: E402
from simads.hfss.via_channel import diff_z0, solve_trace_width  # noqa: E402

apply_grpc_startup_compat()

AEDT_VERSION = "2026.1"


def build_layout(stackup, spec: dict[str, Any], trace_w: float,
                 relief: str = "cpw") -> dict[str, Any]:
    st = spec["stackup"]
    pitch = float(spec["via"]["pair_pitch_mil"]) * 0.0254
    anti_r = float(spec["via"]["anti_pad_radius_mil"]) * 0.0254
    pad_r = float(spec["via"]["pad_radius_mil"]) * 0.0254
    drill_r = float(spec["via"]["drill_radius_mil"]) * 0.0254
    length = float(st["line_length_top_mm"]) + float(st["line_length_bottom_mm"])
    width = float(st["board_width_mm"])
    via_x = float(st["signal_via_center_x_mm"])
    gx = float(spec["ground_vias"]["offset_x_mm"])
    gy = float(spec["ground_vias"]["offset_y_mm"])

    half = width / 2.0
    slot_y = pitch / 2.0 + anti_r
    slot_x0, slot_x1 = via_x - anti_r, via_x + anti_r

    shapes: list[dict[str, Any]] = [
        {"kind": "boundary", "layer": "EM_BOUNDARY", "name": "board_outline",
         "x": 0.0, "y": -half, "w": length, "h": width},
    ]

    # --- signal traces with an angled (tapered) joint at the vias ----------
    # The line region uses the 100 ohm cross-section (gap = line_gap); the last
    # `jog_len` mm before/after the via flare out to the via pitch so the trace
    # meets the pad on a diagonal instead of a step.
    import math as _m

    line_gap = float(spec["line"].get("gap_mm") or 0.20)
    jog_len = 0.7
    y_line = (trace_w + line_gap) / 2.0
    y_via = pitch / 2.0

    def offset_polyline(pts: list[list[float]], width: float) -> list[list[float]]:
        """Outline of a polyline with mitered joints (2-3 points are enough)."""
        half = width / 2.0
        dirs, normals = [], []
        for i in range(len(pts) - 1):
            dx = pts[i + 1][0] - pts[i][0]
            dy = pts[i + 1][1] - pts[i][1]
            n = _m.hypot(dx, dy)
            dx, dy = dx / n, dy / n
            dirs.append((dx, dy))
            normals.append((-dy, dx))
        left, right = [], []
        for i, (px, py) in enumerate(pts):
            if i == 0:
                nx, ny = normals[0]
                lx, ly = px + nx * half, py + ny * half
                rx, ry = px - nx * half, py - ny * half
            elif i == len(pts) - 1:
                nx, ny = normals[-1]
                lx, ly = px + nx * half, py + ny * half
                rx, ry = px - nx * half, py - ny * half
            else:
                (n1x, n1y), (n2x, n2y) = normals[i - 1], normals[i]
                l1 = (pts[i][0] + n1x * half, pts[i][1] + n1y * half)
                l2 = (pts[i][0] + n2x * half, pts[i][1] + n2y * half)
                d1, d2 = dirs[i - 1], dirs[i]
                det = d1[0] * d2[1] - d1[1] * d2[0]
                if abs(det) < 1e-12:
                    lx, ly = l1
                else:
                    t = ((l2[0] - l1[0]) * d2[1] - (l2[1] - l1[1]) * d2[0]) / det
                    lx, ly = l1[0] + d1[0] * t, l1[1] + d1[1] * t
                r1 = (pts[i][0] - n1x * half, pts[i][1] - n1y * half)
                r2 = (pts[i][0] - n2x * half, pts[i][1] - n2y * half)
                if abs(det) < 1e-12:
                    rx, ry = r1
                else:
                    t = ((r2[0] - r1[0]) * d2[1] - (r2[1] - r1[1]) * d2[0]) / det
                    rx, ry = r1[0] + d1[0] * t, r1[1] + d1[1] * t
            left.append([lx, ly])
            right.append([rx, ry])
        return left + list(reversed(right))

    for sign, tag in ((-1.0, "a"), (1.0, "b")):
        yl = sign * y_line
        yv = sign * y_via
        top_pts = [[0.0, yl], [via_x - jog_len, yl], [via_x, yv]]
        bot_pts = [[via_x, yv], [via_x + jog_len, yl], [length, yl]]
        shapes.append({"kind": "polygon", "layer": "ETCH_TOP", "name": f"trace_top_{tag}",
                       "points": offset_polyline(top_pts, trace_w),
                       "metadata": {"net": f"SIG_{tag}"}})
        shapes.append({"kind": "polygon", "layer": "ETCH_BOTTOM", "name": f"trace_bottom_{tag}",
                       "points": offset_polyline(bot_pts, trace_w),
                       "metadata": {"net": f"SIG_{tag}"}})
    # --- coplanar ground on the signal layers (GCPW) -----------------------
    # Same-layer ground with a coplanar gap g around the traces.  Where the
    # layer has no trace (L1 after the via, L6 before it) the ground closes over
    # the slot, and around the via pads a relief window (pad + g) is kept so the
    # pour never touches the pads.
    cpw_g = float(spec["line"].get("cpw_gap_mm") or 0.20)
    y_in = y_line + trace_w / 2.0 + cpw_g
    if relief == "uniform":
        rx = anti_r                   # same capsule as the inner planes
    else:
        rx = pad_r + cpw_g            # pad + coplanar gap
    ry = y_via + rx                   # capsule waist (covers both pads)

    # intersection of the slot edge with the upper pad circle
    dx_in = _m.sqrt(max(rx * rx - (y_in - y_via) ** 2, 0.0))
    a_in = _m.degrees(_m.atan2(y_in - y_via, -dx_in))   # ~160 deg (left side)
    a_right = 180.0 - a_in                               # ~20 deg (right side)

    def arc_pts(cy: float, a0: float, a1: float, sign: float, n: int = 14) -> list[list[float]]:
        pts = []
        for i in range(n + 1):
            a = _m.radians(a0 + (a1 - a0) * i / n)
            pts.append([via_x + rx * _m.cos(a), sign * (cy + rx * _m.sin(a))])
        return pts

    def band(x0: float, x1: float, sign: float, notch_at: str | None,
             layer: str, side: str) -> None:
        """Ground band between the CPW gap edge and the board edge.

        The pad relief is the *rounded* capsule half, not a rectangle.
        """
        yi, yo = sign * y_in, sign * half
        if notch_at is None:
            pts = [[x0, yo], [x1, yo], [x1, yi], [x0, yi]]
        elif notch_at == "end":
            pts = [[x0, yi]] + arc_pts(y_via, a_in, 90.0, sign) + \
                  [[x1, sign * ry], [x1, yo], [x0, yo]]
        else:  # "start"
            pts = [[x0, sign * ry]] + arc_pts(y_via, 90.0, a_right, sign) + \
                  [[x1, yi], [x1, yo], [x0, yo]]
        shapes.append({"kind": "polygon", "layer": layer,
                       "name": f"cpw_gnd_{layer.lower()}_{side}", "points": pts,
                       "metadata": {"net": "GND"}})

    def solid(x0: float, x1: float, notch_at: str, layer: str, side: str) -> None:
        """Full-width ground where the layer carries no trace (rounded relief)."""
        right_half = arc_pts(y_via, 90.0, 0.0, 1.0) + arc_pts(-y_via, 0.0, -90.0, 1.0)
        if notch_at == "start":       # relief opens at x0, capsule to the right
            pts = ([[x0, -half], [x1, -half], [x1, half], [x0, half], [x0, ry]]
                   + right_half + [[x0, -ry]])
        else:                          # relief opens at x1, capsule to the left
            left_half = [[2 * via_x - p[0], p[1]] for p in right_half]
            left_half.reverse()
            pts = ([[x0, -half], [x1, -half], [x1, -ry]]
                   + left_half + [[x1, ry], [x1, half], [x0, half]])
        shapes.append({"kind": "polygon", "layer": layer,
                       "name": f"cpw_gnd_{layer.lower()}_{side}", "points": pts,
                       "metadata": {"net": "GND"}})

    # L1: slotted 0..via_x, solid via_x..length (relief opens at the via)
    for sign, side in ((1.0, "up"), (-1.0, "dn")):
        band(0.0, via_x, sign, "end", "ETCH_TOP", side)
    solid(via_x, length, "start", "ETCH_TOP", "full")
    # L6: solid 0..via_x (relief opens at the via), slotted via_x..length
    solid(0.0, via_x, "end", "ETCH_BOTTOM", "full")
    for sign, side in ((1.0, "up"), (-1.0, "dn")):
        band(via_x, length, sign, "start", "ETCH_BOTTOM", side)
    # --- reference / ground planes with the PPT anti-pad -------------------
    # PPT p25/p27/p28: anti-pad = two circles (r = Via_anti_Radius = 28.5 mil)
    # at y = +-14.9 mil, unioned with a 57 mil x 29.8 mil box.  Because the
    # circles overlap (pitch 29.8 < 2r 57), the union outline is:
    #   cap arc -> straight side at x = +-r -> cap arc
    # i.e. a stadium 57 mil wide (waist) and 86.8 mil long, with rounded ends.
    # Each plane is therefore one polygon whose inner edge follows that outline
    # (no straight rectangle slot, no self-intersection).
    import math

    planes = ["INNER1", "INNER2", "INNER3", "INNER4"]
    r = anti_r
    y_low, y_high = -pitch / 2.0, pitch / 2.0
    n_arc = 16

    def left_boundary() -> list[list[float]]:
        pts = [[via_x, y_low - r]]
        for i in range(1, n_arc + 1):          # lower cap: -90 deg -> 180 deg
            t = math.radians(-90.0 - 90.0 * i / n_arc)
            pts.append([via_x + r * math.cos(t), y_low + r * math.sin(t)])
        pts.append([via_x - r, y_high])        # straight side of the box
        for i in range(1, n_arc + 1):          # upper cap: 180 deg -> 90 deg
            t = math.radians(180.0 - 90.0 * i / n_arc)
            pts.append([via_x + r * math.cos(t), y_high + r * math.sin(t)])
        return pts

    def right_boundary() -> list[list[float]]:
        pts = [[via_x, y_low - r]]
        for i in range(1, n_arc + 1):          # lower cap: -90 deg -> 0 deg
            t = math.radians(-90.0 + 90.0 * i / n_arc)
            pts.append([via_x + r * math.cos(t), y_low + r * math.sin(t)])
        pts.append([via_x + r, y_high])
        for i in range(1, n_arc + 1):          # upper cap: 0 deg -> 90 deg
            t = math.radians(0.0 + 90.0 * i / n_arc)
            pts.append([via_x + r * math.cos(t), y_high + r * math.sin(t)])
        return pts

    for layer in planes:
        left = [[0.0, -half], [via_x, -half]] + left_boundary() + \
               [[via_x, half], [0.0, half]]
        right = [[length, -half], [via_x, -half]] + right_boundary() + \
                [[via_x, half], [length, half]]
        shapes.append({"kind": "polygon", "layer": layer, "name": f"plane_{layer}_left",
                       "points": left, "metadata": {"net": "GND"}})
        shapes.append({"kind": "polygon", "layer": layer, "name": f"plane_{layer}_right",
                       "points": right, "metadata": {"net": "GND"}})
    # --- vias ---------------------------------------------------------------
    for sign, tag in ((-1.0, "a"), (1.0, "b")):
        shapes.append({"kind": "via", "layer": "pcvia1", "name": f"via_sig_{tag}",
                       "x": via_x, "y": sign * pitch / 2.0,
                       "diameter": 2 * drill_r, "pad_diameter": 2 * pad_r,
                       "metadata": {"net": f"SIG_{tag}"}})
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            shapes.append({"kind": "via", "layer": "pcvia1",
                           "name": f"via_gnd_{'m' if sx < 0 else 'p'}{'m' if sy < 0 else 'p'}",
                           "x": via_x + sx * gx, "y": sy * gy,
                           "diameter": 2 * drill_r, "pad_diameter": 2 * pad_r,
                           "metadata": {"net": "GND"}})

    # --- GCPW stitching vias along the coplanar ground --------------------
    stitch = spec["ground_vias"].get("stitching") or {}
    if stitch.get("enabled", False):
        step = float(stitch.get("pitch_mm") or 2.0)
        sy_off = float(stitch.get("offset_y_mm") or 0.85)
        x0 = float(stitch.get("start_mm") or step)
        x1 = float(stitch.get("stop_mm") or length - step)
        n = int((x1 - x0) / step) + 1
        keep_out = float(stitch.get("via_keepout_mm") or 1.2)
        for i in range(n):
            xx = x0 + i * step
            near_via = abs(xx - via_x) < keep_out
            for sy in (-1.0, 1.0):
                yy = sy * (1.45 if near_via else sy_off)
                shapes.append({"kind": "via", "layer": "pcvia1",
                               "name": f"via_stitch_{i:02d}_{'m' if sy < 0 else 'p'}",
                               "x": xx, "y": yy,
                               "diameter": 2 * drill_r, "pad_diameter": 2 * pad_r,
                               "metadata": {"net": "GND"}})

    return {
        "metadata": {
            "layout_id": "diff_via_pcb_60mm",
            "stackup_id": stackup.stackup_id,
            "suppress_default_reference_ground_plane": True,
            "trace_w_mm": round(trace_w, 5),
            "z_diff_estimate_ohm": round(
                diff_z0(trace_w, line_gap or (pitch - trace_w), 0.105, 3.1), 2),
            "relief_mode": relief,
            "note": "layer relief is materialised as four plane parts; ports are added in a later step",
        },
        "ports": [],
        "shapes": shapes,
    }


def build_args(design: str) -> Namespace:
    return Namespace(
        er=None, loss_tangent=None, substrate_height_mm=None, copper_thickness_mm=None,
        gnd_boundary_mode="em-boundary",
        signal_layer="ETCH_TOP", reference_ground_layer="INNER1",
        via_top_layer="ETCH_TOP", via_bottom_layer="ETCH_BOTTOM",
        ground_plane_name="hfss_ground_plane",
        configure_extents=True, diel_extent_type="BboxExtent",
        diel_horizontal_padding="0.005", diel_honor_primitives=True,
        include_3d_subdesigns=False,
        airbox_extent_type="BboxExtent", truncate_airbox_at_ground=False,
        airbox_horizontal_padding="2", airbox_vertical_positive_padding="2",
        airbox_vertical_negative_padding="2", airbox_vertical_sync=True,
        open_region_type="Radiation", use_radiation_boundary=True, pml_visible=False,
        open_region_frequency_ghz=19.0, radiation_factor=0.0,
        skip_ports=True,
        setup="Setup_0to38G", sweep="Sweep_0to38G_401pt",
        mesh_size_factor=2.0, enable_design_intersection_check=False,
        adaptive_frequency_ghz=19.0, start_ghz=0.0, stop_ghz=38.0, points=401,
        sweep_type="Interpolating", interpolation_tol_percent=0.5,
        interpolation_max_solutions=80, build_only=True, design=design,
    )


def add_edge_ports(app: Any) -> list[dict[str, Any]]:
    """Create one wave/circuit edge port per trace end.

    AEDT 3D Layout rectangle edge order is 0=bottom, 1=right, 2=top, 3=left,
    so the x=0 ends of the top traces are edge 3 and the x=60 ends of the
    bottom traces are edge 1.
    """
    desired = [
        ("P1a", "trace_top_a", 3, "ref_pad_top_a", 3),
        ("P1b", "trace_top_b", 3, "ref_pad_top_b", 3),
        ("P2a", "trace_bottom_a", 1, "ref_pad_bottom_a", 1),
        ("P2b", "trace_bottom_b", 1, "ref_pad_bottom_b", 1),
    ]
    report: list[dict[str, Any]] = []
    for name, prim, edge, ref_prim, ref_edge in desired:
        before = set(app.port_list)
        try:
            app.create_wave_port_from_two_conductors(
                assignment=[prim, ref_prim],
                edge_numbers=[edge, ref_edge],
            )
        except Exception as exc:
            report.append({"name": name, "primitive": prim, "edge": edge,
                           "ok": False, "error": f"{type(exc).__name__}: {exc}"})
            continue
        new = sorted(set(app.port_list) - before)
        if new and new[0] != name:
            try:
                app.modeler.oeditor.ChangeProperty([
                    "NAME:AllTabs",
                    ["NAME:Geometry3DAttributeTab",
                     ["NAME:PropServers", f"Excitations:{new[0]}"],
                     ["NAME:ChangedProps", ["NAME:Name", "Value:=", name]]],
                ])
            except Exception:
                pass
        report.append({"name": name, "primitive": prim, "edge": edge,
                       "ok": bool(new), "created": new})
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--spec", type=Path, required=True)
    ap.add_argument("--stackup", type=Path, required=True)
    ap.add_argument("--project", type=Path, required=True)
    ap.add_argument("--layout-out", type=Path, default=None)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--design", default="DiffViaPCB")
    ap.add_argument("--version", default=AEDT_VERSION)
    ap.add_argument("--keep-open", action="store_true")
    ap.add_argument("--skip-ports", action="store_true")
    ap.add_argument("--relief", choices=["cpw", "uniform"], default="cpw",
                    help="signal-layer pad relief: cpw = pad + coplanar gap, "
                         "uniform = same capsule as the inner antipad")
    args = ap.parse_args(argv)

    spec = json.loads(args.spec.read_text(encoding="utf-8"))
    stackup = load_stackup_config(args.stackup)
    top_diel = next(l for l in stackup.layers_bottom_to_top
                    if l.kind == "dielectric" and l.name.startswith("DIEL_PP_TOP"))
    er = float(stackup.materials[top_diel.material].er)
    pitch = float(spec["via"]["pair_pitch_mil"]) * 0.0254
    line_gap = float(spec["line"].get("gap_mm") or 0.0)
    target = float(spec["line"]["target_diff_ohm"])
    if line_gap > 0:
        # 100 ohm differential in the line region with the gap fixed
        lo, hi = 0.05, 0.60
        for _ in range(80):
            mid = (lo + hi) / 2.0
            if diff_z0(mid, line_gap, top_diel.thickness_mm, er) > target:
                lo = mid
            else:
                hi = mid
        trace_w = (lo + hi) / 2.0
    else:
        trace_w = solve_trace_width(pitch, top_diel.thickness_mm, er, target)
    layout = build_layout(stackup, spec, trace_w, args.relief)
    if args.layout_out:
        args.layout_out.parent.mkdir(parents=True, exist_ok=True)
        args.layout_out.write_text(json.dumps(layout, ensure_ascii=False, indent=2), encoding="utf-8")

    project = args.project.resolve()
    project.parent.mkdir(parents=True, exist_ok=True)
    lifecycle = OperationLifecycle("build_diff_via_pcb", output=project.with_suffix(".events.jsonl"))
    payload: dict[str, Any] = {
        "status": "starting", "project": str(project), "stackup": stackup.stackup_id,
        "trace_w_mm": round(trace_w, 5), "shapes": len(layout["shapes"]),
        "z_diff_estimate_ohm": layout["metadata"]["z_diff_estimate_ohm"],
    }
    try:
        cfg = Hfss3dLayoutSessionConfig(
            label="build_diff_via_pcb", project=None, design=args.design,
            version=args.version, non_graphical=True, new_desktop=True,
            close_on_exit=False, keep_open=args.keep_open, wait_ready=False,
        )
        with open_hfss3dlayout_session(cfg, lifecycle) as session:
            app = session.app
            result = build_hfss_layout_project(
                app, layout, build_args(args.design),
                project_path=project, stackup_config=stackup,
            ).to_dict()
            payload["build"] = result
            if not args.skip_ports:
                payload["ports"] = add_edge_ports(app)
                payload["ports_after"] = list(app.port_list)
                app.save_project()
            payload["layers"] = [l.name for l in stackup.layers_bottom_to_top]
            payload["stackup_thickness_mm"] = round(
                sum(l.thickness_mm for l in stackup.layers_bottom_to_top), 4)
            try:
                payload["validation_check"] = bool(app.validate_full_design())
            except Exception as exc:
                payload["validation_check"] = f"error: {type(exc).__name__}: {exc}"
            payload["status"] = "ok"
    except BaseException as exc:
        import traceback
        payload.update({"status": "failed", "error_type": type(exc).__name__,
                        "error": str(exc), "traceback": traceback.format_exc()})
    finally:
        payload["lifecycle_status"] = lifecycle.finish(status=payload["status"])["status"]
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str),
                                encoding="utf-8")
        print(json.dumps({k: payload.get(k) for k in
                          ("status", "stackup", "trace_w_mm", "z_diff_estimate_ohm",
                           "shapes", "validation_check", "error")},
                         ensure_ascii=False, indent=2, default=str))
    return 0 if payload["status"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
