#!/usr/bin/env python3
"""Compare the parametric model against the snapshot (baseline) geometry.

For every segment in a ``*_lanes_parametric.json`` file:

* regenerate the copper from the parameters (centerline + width, B-spline +
  shapely round buffer),
* measure ``max_dev`` = max distance from the generated boundary to the
  baseline outline **edges**, and ``area_err`` = |A_gen - A_base| / A_base,
* aggregate p50 / p90 / p99 / max over all segments of the file.

Exit code 0 when p99 <= --p99-mm and max <= --max-mm (pad regions excluded by
``--skip-ends-mm``: the first/last part of each segment is covered by a padstack
and is modelled separately).

Usage:
    python tools/layout/compare_param_vs_snapshot.py \
        --param projects/dsp_cpwg_baseline/layout/lanes_parametric/dsp_top_lanes_parametric.json \
        --json projects/dsp_cpwg_baseline/runs/param_vs_snapshot_top.json
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
_HERE = Path(__file__).resolve().parent


def _helper(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


pm = _helper("pm", _HERE / "param_model_lane.py")


def trim_polygon(poly: list[list[float]], centre: list[list[float]], skip: float) -> list[list[float]]:
    """Drop boundary points within ``skip`` mm of either centerline end (pad zone)."""
    if skip <= 0 or not poly:
        return poly
    ends = [np.asarray(centre[0], dtype=float), np.asarray(centre[-1], dtype=float)]
    out = []
    for p in poly:
        q = np.asarray(p, dtype=float)
        if min(float(np.linalg.norm(q - e)) for e in ends) >= skip:
            out.append(p)
    return out


def percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    return float(np.percentile(np.asarray(values, dtype=float), q))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--param", type=Path, required=True)
    ap.add_argument("--json", type=Path, default=None)
    ap.add_argument("--curve", choices=["polyline", "spline"], default="spline")
    ap.add_argument("--skip-ends-mm", type=float, default=0.0,
                    help="ignore boundary within this distance of the segment ends (padstack zone)")
    ap.add_argument("--p99-mm", type=float, default=0.01)
    ap.add_argument("--max-mm", type=float, default=0.02)
    args = ap.parse_args(argv)

    param = json.loads(args.param.read_text(encoding="utf-8"))
    rows: list[dict] = []
    for seg in param.get("segments", []):
        base = seg.get("baseline_outline")
        if not base:
            continue
        poly = pm.offset_polygon(seg["centerline"], seg["width_mm"], curve=args.curve)
        if len(poly) < 3:
            continue
        trimmed = trim_polygon(poly, seg["centerline"], args.skip_ends_mm)
        if len(trimmed) < 3:
            trimmed = poly
        dev = pm.max_deviation(trimmed, base)
        a_base = pm.polygon_area(base)
        area_err = abs(pm.polygon_area(poly) - a_base) / a_base if a_base > 0 else float("inf")
        rows.append({"pair": seg["pair"], "side": seg["side"], "width_mm": seg["width_mm"],
                     "max_dev_mm": round(dev, 6), "area_err": round(area_err, 6),
                     "segments_points": len(seg["centerline"])})

    devs = [r["max_dev_mm"] for r in rows]
    areas = [r["area_err"] for r in rows]
    rows.sort(key=lambda r: r["max_dev_mm"], reverse=True)
    stats = {
        "segments": len(rows),
        "max_dev_mm": round(max(devs), 6) if devs else None,
        "p50_dev_mm": round(percentile(devs, 50), 6),
        "p90_dev_mm": round(percentile(devs, 90), 6),
        "p99_dev_mm": round(percentile(devs, 99), 6),
        "p50_area_err": round(percentile(areas, 50), 6),
        "p99_area_err": round(percentile(areas, 99), 6),
    }
    ok = (stats["p99_dev_mm"] is not None and stats["p99_dev_mm"] <= args.p99_mm
          and stats["max_dev_mm"] <= args.max_mm)
    report = {
        "kind": "param_vs_snapshot",
        "verdict": "PASS" if ok else "FAIL",
        "param": str(args.param),
        "curve": args.curve,
        "skip_ends_mm": args.skip_ends_mm,
        "criteria": {"p99_max_mm": args.p99_mm, "max_mm": args.max_mm},
        "stats": stats,
        "worst": rows[:8],
    }
    print(json.dumps({"verdict": report["verdict"], "stats": stats}, ensure_ascii=False))
    for r in rows[:5]:
        print(f"  worst {r['pair']}/{r['side']} dev={r['max_dev_mm']} area_err={r['area_err']}")
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print("wrote", args.json)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
