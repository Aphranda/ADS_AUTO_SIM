#!/usr/bin/env python3
"""Parametric routed-pair model: axis-aligned segments with bends.

The board .aedb is gone (E: drive is not coming back), so the core differential
pair is rebuilt from parameters instead of extracted geometry:

    python tools/hfss/run_param_pair.py --segments "20:0,10:90,20:0" \
        --w-mil 8.5 --s-mil 10.5 --g-mil 10 --fmax 10 --points 5

Each segment is (length_mm, heading_deg); heading 0 = +x, 90 = +y. Both traces
follow the same path offset by +/- s/2 perpendicular to each segment, so the
pair stays parallel through the bends. Corners are overlapping rectangles (a
staircase approximation of a real 45-degree break), which is enough to see the
impedance/TDR effect of a routed path.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
MIL = 0.0254


def parse_segments(spec: str) -> list[tuple[float, float]]:
    out = []
    for item in spec.split(","):
        length, _, heading = item.partition(":")
        out.append((float(length), float(heading or 0)))
    return out


def rect_for_segment(x0: float, y0: float, length: float, heading: float,
                     offset: float, w: float) -> tuple[list[str], list[str]]:
    """Return (origin, size) for a rectangle of a trace offset by *offset*."""
    import math

    rad = math.radians(heading)
    dx, dy = math.cos(rad), math.sin(rad)
    # perpendicular offset
    px, py = -dy * offset, dx * offset
    start = (x0 + px, y0 + py)
    end = (start[0] + dx * length, start[1] + dy * length)
    if abs(dx) >= abs(dy):                      # horizontal segment
        x = min(start[0], end[0])
        y = start[1] - w / 2
        return ([f"{x}mm", f"{y}mm"], [f"{abs(end[0]-start[0])}mm", f"{w}mm"])
    x = start[0] - w / 2
    y = min(start[1], end[1])
    return ([f"{x}mm", f"{y}mm"], [f"{w}mm", f"{abs(end[1]-start[1])}mm"])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--segments", default="20:0,10:90,20:0")
    ap.add_argument("--w-mil", type=float, default=8.5)
    ap.add_argument("--s-mil", type=float, default=10.5)
    ap.add_argument("--g-mil", type=float, default=10.0)
    ap.add_argument("--band-mm", type=float, default=2.0)
    ap.add_argument("--fmax", type=float, default=10.0)
    ap.add_argument("--points", type=int, default=5)
    ap.add_argument("--delta-s", type=float, default=0.005)
    ap.add_argument("--version", default="2026.1")
    ap.add_argument("--stackup", type=Path, default=REPO / "config/stackups/TU933P_2L_TOP.json")
    ap.add_argument("--out-json", type=Path, default=REPO / "projects/dsp_cpwg_baseline/runs/param_pair.json")
    ap.add_argument("--s4p", type=Path, default=REPO / "projects/dsp_cpwg_baseline/results/param_pair.s4p")
    args = ap.parse_args(argv)

    from simads.hfss import layout_ops

    segments = parse_segments(args.segments)
    w, s, g = args.w_mil * MIL, args.s_mil * MIL, args.g_mil * MIL
    payload = {"schema_version": "0.1.0", "kind": "param_pair",
               "segments": segments, "geometry_mil": {"w": args.w_mil, "s": args.s_mil, "g": args.g_mil},
               "delta_s": args.delta_s, "fmax_ghz": args.fmax, "port_type": "pin",
               "status": "starting", "started_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}

    proj = REPO / "projects/dsp_cpwg_baseline/baseline" / f"PP_{int(time.time())}.aedt"
    try:
        with layout_ops.open_layout(proj, "PP", version=args.version) as app:
            payload["stackup"] = layout_ops.apply_stackup(app, args.stackup)

            x, y = 0.0, 0.0
            points = [(x, y)]
            for length, heading in segments:
                import math

                rad = math.radians(heading)
                x += math.cos(rad) * length
                y += math.sin(rad) * length
                points.append((x, y))

            xs = [p[0] for p in points]
            ys = [p[1] for p in points]
            margin = s / 2 + w / 2 + g + args.band_mm
            layout_ops.draw_ground(app, "gnd_l2", "GND", "L2_GND",
                                   min(ys) - margin, max(ys) + margin, max(xs) - min(xs) + 2 * margin)
            # shift the ground to cover negative coordinates as well
            payload["bbox"] = {"x": [min(xs), max(xs)], "y": [min(ys), max(ys)]}

            x, y = 0.0, 0.0
            off_main = s / 2 + w / 2
            for idx, (length, heading) in enumerate(segments):
                # Extend interior segment ends by the offset so the two traces
                # actually meet through a 90-degree corner (without this the
                # corner is an open circuit: se_s11 = 0 dB, R29).
                ext_start = off_main + w / 2 if idx > 0 else 0.0
                ext_end = off_main + w / 2 if idx < len(segments) - 1 else 0.0
                import math as _m

                rad = _m.radians(heading)
                sx = x - _m.cos(rad) * ext_start
                sy = y - _m.sin(rad) * ext_start
                seg_len = length + ext_start + ext_end
                for tag, off in (("p", off_main), ("n", -off_main)):
                    origin, size = rect_for_segment(sx, sy, seg_len, heading, off, w)
                    app.modeler.create_rectangle("TOP", origin, size,
                                                 name=f"t{idx}_{tag}", net=f"SIG_{tag.upper()}")
                import math

                rad = math.radians(heading)
                x += math.cos(rad) * length
                y += math.sin(rad) * length

            payload["status"] = "geometry"
            layout_ops.write_json(args.out_json, payload)

            # ports at the two ends of each trace
            import math

            rad0 = math.radians(segments[0][1])
            rad1 = math.radians(segments[-1][1])
            start = (0.0, 0.0)
            end = (points[-1][0], points[-1][1])
            sites = [
                ("P_start_p", start[0], start[1] + (s / 2 + w / 2)),
                ("P_start_n", start[0], start[1] - (s / 2 + w / 2)),
                ("P_end_p", end[0], end[1] + (s / 2 + w / 2)),
                ("P_end_n", end[0], end[1] - (s / 2 + w / 2)),
            ]
            made = layout_ops.add_pin_ports(app, sites, top="TOP", bottom="L2_GND")
            payload["ports"] = made
            payload["port_list"] = list(app.port_list)
            payload["status"] = "ports"
            layout_ops.write_json(args.out_json, payload)

            layout_ops.add_setup_sweep(app, "S20", args.fmax, args.points, delta_s=args.delta_s)
            app.save_project()
            payload["status"] = "built"
            layout_ops.write_json(args.out_json, payload)

            if len(app.port_list) >= 4:
                result = layout_ops.solve(app, "S20")
                payload.update(result)
                try:
                    app.save_project()
                except Exception as exc:
                    payload["save_after_solve_error"] = f"{type(exc).__name__}: {exc}"
                layout_ops.write_json(args.out_json, payload)
                exported = layout_ops.export(app, "S20", "SwS20", args.s4p)
                payload.update(exported)
                payload["s4p"] = str(args.s4p) if args.s4p.exists() else None
                payload["status"] = "solved" if payload["s4p"] else "export_failed"
                layout_ops.write_json(args.out_json, payload)
            else:
                payload["status"] = "port_failed"
    except BaseException as exc:
        import traceback

        payload.update({"status": "failed", "error_type": type(exc).__name__, "error": str(exc),
                        "traceback": traceback.format_exc()})
        layout_ops.write_json(args.out_json, payload)

    layout_ops.write_json(args.out_json, payload)
    print(json.dumps({k: payload.get(k) for k in
                      ("status", "port_list", "s4p", "solve_s", "error")},
                     ensure_ascii=False, indent=2, default=str)[:1200])
    return 0 if payload["status"] == "solved" else 1


if __name__ == "__main__":
    raise SystemExit(main())
