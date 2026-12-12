#!/usr/bin/env python3
"""Check that every 3D Layout edge port sits at a trace END, not mid-trace.

Why this exists: `TX1.aedb` passed `ValidateCircuit=1`, solved for 22 minutes and
exported an s2p - yet one of its two ports was parked in the middle of the trace
(t=0.79, ~4.8 mm from the end). `ValidateCircuit` only checks connectivity and
the solver happily terminates a line in its middle: the result is a 50 ohm load
mid-line, S11 ~ 1, and no channel measurement at all.

The check projects each edge port's terminal point onto the principal axis of its
trace polygon: a real launch sits at an end (t ~ 0 or t ~ 1), anything inside the
middle band is reported as MID_TRACE. Component/wave ports (whose reference is a
boolean flag and whose net is the port name) are listed as not measurable instead
of being judged.

Usage:
    python tools/hfss/check_port_placement.py <aedb> [--out report.json]
Exit: 0 PASS, 4 FAIL, 3 INCONCLUSIVE or ERROR.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pyedb

MID_BAND = (0.15, 0.85)


def polygon_points(prim) -> np.ndarray:
    pts = [(float(p[0]), float(p[1])) for p in prim.polygon_data.points
           if abs(float(p[0])) < 1e6 and abs(float(p[1])) < 1e6]
    return np.array(pts, dtype=float)


def axis_position(trace: np.ndarray, point: np.ndarray) -> tuple[float, float]:
    """(t along the principal axis, clamped to [0,1]; perpendicular offset in m)."""
    centre = trace.mean(axis=0)
    centred = trace - centre
    cov = np.cov(centred.T)
    w, v = np.linalg.eigh(cov)
    direction = v[:, int(np.argmax(w))]
    proj = centred @ direction
    lo, hi = float(proj.min()), float(proj.max())
    t = 0.0 if hi == lo else (float(point @ direction - centre @ direction) - lo) / (hi - lo)
    perp = float(np.abs(np.cross(direction, point - centre)))
    return min(1.0, max(0.0, t)), perp


def inspect_port(name, port, by_net, metal_layers, em) -> dict:
    try:
        ref_net = port.reference_net_name
    except Exception:  # noqa: BLE001 - vertical edge ports have no reference net
        ref_net = None
    row = {"port": name, "net": port.net_name, "reference_net": ref_net,
           "_problems": []}
    info = {}
    try:
        info = em.get_edge_info_from_port(port)
    except Exception as exc:  # noqa: BLE001
        row["edge_info_error"] = f"{type(exc).__name__}: {str(exc)[:80]}"
    point_xy = info.get("point")
    trace = None
    if point_xy:
        row["point"] = [round(float(point_xy[0]), 6), round(float(point_xy[1]), 6)]
        cands = by_net.get(str(port.net_name)) or []
        if cands:
            trace = max(cands, key=lambda p: len(p.polygon_data.points))

    # Reference of a port can come from a polygon (gap port created on a polygon) or
    # from a layer name (vertical edge port created with reference_layer=...); the
    # latter raises AttributeError on reference_object instead of returning None.
    try:
        ref = port.reference_object
    except Exception:  # noqa: BLE001
        ref = None
    try:
        ref_layer = port.reference_layer
    except Exception:  # noqa: BLE001
        ref_layer = None
    if ref is None and ref_layer:
        row["reference"] = {"layer": str(ref_layer)}
        row["style"] = "vertical_edge_port"
        if str(ref_layer) not in metal_layers:
            row["_problems"].append(
                f"{name}: reference layer {ref_layer} is not a metal layer")
    elif ref is None:
        row["reference"] = "none"
        row["_problems"].append(f"{name}: NO_REFERENCE")
    elif not hasattr(ref, "layer_name"):
        row["reference"] = {"type": type(ref).__name__}
        row["style"] = "component_or_wave_port"
    else:
        row["reference"] = {"layer": ref.layer_name, "net": ref.net_name}
        row["style"] = "edge_terminal"
        if trace is None:
            row["_problems"].append(f"{name}: NO_TRACE_POLYGON for net {port.net_name}")
        if str(ref.layer_name) not in metal_layers:
            row["_problems"].append(
                f"{name}: reference layer {ref.layer_name} is not a metal layer")

    if trace is not None and point_xy:
        t, perp = axis_position(polygon_points(trace),
                                np.array([float(point_xy[0]), float(point_xy[1])]))
        row.update({"trace_layer": trace.layer_name,
                    "t_along_trace": round(t, 3), "perp_mm": round(perp * 1e3, 4)})
        if MID_BAND[0] < t < MID_BAND[1]:
            row["_problems"].append(f"{name}: MID_TRACE t={t:.2f} on {trace.layer_name}")
    else:
        row["trace_found"] = trace is not None
        row["point_found"] = point_xy is not None
    return row


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("aedb", type=Path)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args(argv)

    rows, problems, session_error = [], [], None
    edb = pyedb.Edb(str(args.aedb))
    try:
        raw = edb.modeler.primitives
        prims = list(raw.values()) if hasattr(raw, "values") else list(raw)
        by_net = {}
        for p in prims:
            by_net.setdefault(str(getattr(p, "net_name", "")), []).append(p)
        metal_layers = set(edb.stackup.signal_layers.keys())
        em = edb.excitation_manager
        for name, port in edb.ports.items():
            try:
                row = inspect_port(name, port, by_net, metal_layers, em)
            except Exception as exc:  # noqa: BLE001 - a dead EDB session must not kill the report
                session_error = f"{type(exc).__name__}: {str(exc)[:160]}"
                break
            problems.extend(row.pop("_problems"))
            rows.append(row)
    finally:
        edb.close()

    evaluated = [r for r in rows if "t_along_trace" in r]
    if session_error:
        verdict = "ERROR"
    elif problems:
        verdict = "FAIL"
    elif not evaluated:
        verdict = "INCONCLUSIVE"      # never PASS on an empty measurement
    else:
        verdict = "PASS"

    report = {"aedb": str(args.aedb), "ports": rows, "problems": problems,
              "evaluated": len(evaluated), "session_error": session_error,
              "verdict": verdict}
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    for row in rows:
        print(f"{row['port']:10} net={row['net']:12} style={row.get('style', '?'):22} "
              f"t={row.get('t_along_trace', '?')!s:>6} ref={row.get('reference')}")
    for problem in problems:
        print("PROBLEM", problem)
    if session_error:
        print("SESSION_ERROR", session_error)
    print(f"verdict: {verdict} (evaluated {len(evaluated)}/{len(rows)})")
    return {"PASS": 0, "FAIL": 4}.get(verdict, 3)


if __name__ == "__main__":
    raise SystemExit(main())
