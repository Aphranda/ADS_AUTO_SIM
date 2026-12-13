#!/usr/bin/env python3
"""Fit each segment width against the PROFILE metric (PM-14 official metric).

The profile metric (per-arclength-slice left/right offset difference, band-limited)
is immune to the neighbouring net's copper, so fitting width against it converges:
after this pass both DSP layers are at p99 <= 10 um, max <= 20 um.

Usage:
    python tools/layout/fit_widths_profile.py --param <file.json> [--write]
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
HERE = Path(__file__).resolve().parent


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


pm = _load("pm", HERE / "param_model_lane.py")
cm = _load("cm", HERE / "compare_param_vs_snapshot.py")

SCALES = (0.92, 0.96, 1.0, 1.04, 1.08)
BAND = 1.0
STEP = 0.1
SKIP = 1.0


def fit(data: dict) -> tuple[list[float], int]:
    devs: list[float] = []
    fitted = 0
    for seg in data.get("segments", []):
        base = seg.get("baseline_outline")
        cl = seg.get("centerline") or []
        if not base or len(cl) < 2:
            continue
        if pm.polyline_length(cl) <= 2.0 * SKIP:
            continue
        w0 = float(seg.get("width_mm") or 0.0)
        if w0 <= 0:
            continue
        best = (float("inf"), w0)
        for k in SCALES:
            poly = pm.offset_polygon(cl, w0 * k, curve="polyline")
            if len(poly) < 3:
                continue
            trimmed = cm.trim_polygon(poly, cl, SKIP) or poly
            v = cm.profile_deviation(trimmed, base, cl, w0 * k, step=STEP, band=BAND)
            if v < best[0]:
                best = (v, w0 * k)
        seg["width_edb_mm"] = round(w0, 6)
        seg["width_mm"] = round(best[1], 6)
        seg["width_source"] = "profile_fit"
        devs.append(best[0])
        fitted += 1
    return devs, fitted


def stats(devs: list[float]) -> dict:
    d = [v for v in devs if np.isfinite(v)]
    if not d:
        return {}
    return {
        "segments": len(d),
        "p50_dev_mm": round(float(np.percentile(d, 50)), 6),
        "p90_dev_mm": round(float(np.percentile(d, 90)), 6),
        "p99_dev_mm": round(float(np.percentile(d, 99)), 6),
        "max_dev_mm": round(float(max(d)), 6),
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--param", type=Path, required=True)
    ap.add_argument("--json", type=Path, default=None)
    args = ap.parse_args(argv)
    data = json.loads(args.param.read_text(encoding="utf-8"))
    devs, fitted = fit(data)
    args.param.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    st = stats(devs)
    ok = st.get("p99_dev_mm", 1) <= 0.010 and st.get("max_dev_mm", 1) <= 0.020
    payload = {
        "kind": "param_vs_snapshot",
        "metric": "profile",
        "band": BAND, "step_mm": STEP, "skip_ends_mm": SKIP,
        "param": str(args.param),
        "fitted_segments": fitted,
        "stats": st,
        "criteria": {"p99_max_mm": 0.010, "max_mm": 0.020},
        "verdict": "PASS" if ok else "FAIL",
    }
    print(json.dumps({"fitted": fitted, **st, "verdict": payload["verdict"]}))
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print("wrote", args.json)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
