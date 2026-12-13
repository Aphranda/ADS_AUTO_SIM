#!/usr/bin/env python3
"""Fit each segment's width against the snapshot and write it back (PM-09).

The EDB ``core.width`` over-reports the routed-body width by ~15% (R11 sweep), so
the width is calibrated per segment: scan a width grid, keep the value that
minimises the trimmed max deviation, and store it as ``width_mm`` with
``width_source="fitted"``.

Usage:
    python tools/layout/fit_lane_widths.py \
        --param projects/dsp_cpwg_baseline/layout/lanes_parametric/dsp_top_lanes_parametric.json \
        --skip-ends-mm 0.4
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
_HERE = Path(__file__).resolve().parent


def _helper(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


pm = _helper("pm", _HERE / "param_model_lane.py")
cmp_mod = _helper("cmp", _HERE / "compare_param_vs_snapshot.py")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--param", type=Path, required=True)
    ap.add_argument("--skip-ends-mm", type=float, default=0.4)
    ap.add_argument("--scales", default="0.70,0.75,0.80,0.85,0.90,0.95,1.00")
    ap.add_argument("--out", type=Path, default=None, help="defaults to in-place")
    args = ap.parse_args(argv)

    data = json.loads(args.param.read_text(encoding="utf-8"))
    scales = [float(s) for s in args.scales.split(",") if s.strip()]
    fitted = 0
    for seg in data.get("segments", []):
        base = seg.get("baseline_outline")
        if not base or len(seg.get("centerline") or []) < 2:
            continue
        w_edb = float(seg.get("width_edb_mm") or seg.get("width_mm") or 0.0)
        if w_edb <= 0:
            continue
        best = (float("inf"), w_edb)
        for k in scales:
            w = w_edb * k
            poly = pm.offset_polygon(seg["centerline"], w, curve="polyline")
            if len(poly) < 3:
                continue
            trimmed = cmp_mod.trim_polygon(poly, seg["centerline"], args.skip_ends_mm)
            if len(trimmed) < 3:
                trimmed = poly
            # score by AREA error: max_dev is dominated by the end regions and is
            # blind to the body width (R24 finding)
            a_base = pm.polygon_area(base)
            dev = abs(pm.polygon_area(poly) - a_base) / a_base if a_base > 0 else 1.0
            if dev < best[0]:
                best = (dev, w)
        seg.setdefault("width_edb_mm", round(w_edb, 6))
        seg["width_mm"] = round(best[1], 6)
        seg["width_source"] = "fitted"
        seg["width_fit_dev_mm"] = round(best[0], 6)
        fitted += 1
    out = args.out or args.param
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"fitted {fitted} segments -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
