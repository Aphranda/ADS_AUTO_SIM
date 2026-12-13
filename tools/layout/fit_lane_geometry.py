#!/usr/bin/env python3
"""Joint (width, lateral offset) fit per segment using a MEAN distance objective.

``max_dev`` is dominated by a few boundary points and is blind to a uniform width
error or lateral shift (R24/R30). Here both are fitted together against the
**mean** distance from the generated boundary to the snapshot boundary, and the
result is baked into the parameter file (``width_mm`` + shifted ``centerline``).

Usage:
    python tools/layout/fit_lane_geometry.py --param <file.json> [--skip-ends-mm 1.0]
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
_HERE = Path(__file__).resolve().parent


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


pm = _load("pm", _HERE / "param_model_lane.py")
cm = _load("cm", _HERE / "compare_param_vs_snapshot.py")


def mean_distance(gen: list[list[float]], base: list[list[float]]) -> float:
    if not gen or not base:
        return float("inf")
    g = np.asarray(gen, dtype=float)
    b = np.asarray(base, dtype=float)
    a, c = b, np.roll(b, -1, axis=0)
    ab = c - a
    denom = np.einsum("ij,ij->i", ab, ab)
    denom[denom == 0] = 1e-18
    idx = np.linspace(0, len(g) - 1, min(120, len(g))).astype(int)
    acc = []
    for p in g[idx]:
        t = np.clip(np.einsum("ij,ij->i", p - a, ab) / denom, 0.0, 1.0)
        d = np.linalg.norm(a + t[:, None] * ab - p, axis=1)
        acc.append(float(d.min()))
    return float(np.mean(acc))


def normal_of(cl: list[list[float]]) -> np.ndarray:
    c = np.asarray(cl, dtype=float)
    d = c[-1] - c[0]
    n = np.array([-d[1], d[0]])
    norm = np.linalg.norm(n)
    return n / norm if norm > 0 else np.array([0.0, 1.0])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--param", type=Path, required=True)
    ap.add_argument("--skip-ends-mm", type=float, default=1.0)
    ap.add_argument("--width-scales", default="0.6,0.7,0.8,0.9,1.0,1.1,1.2,1.3,1.4")
    ap.add_argument("--offsets-mm", default="-0.06,-0.04,-0.02,0,0.02,0.04,0.06")
    args = ap.parse_args(argv)

    data = json.loads(args.param.read_text(encoding="utf-8"))
    scales = [float(x) for x in args.width_scales.split(",")]
    offsets = [float(x) for x in args.offsets_mm.split(",")]
    fitted = 0
    improved = 0
    for seg in data.get("segments", []):
        base = seg.get("baseline_outline")
        cl = seg.get("centerline") or []
        if not base or len(cl) < 2:
            continue
        w0 = float(seg.get("width_edb_mm") or seg.get("width_mm") or 0.0)
        if w0 <= 0:
            continue
        n = normal_of(cl)
        c0 = np.asarray(cl, dtype=float)
        best = (float("inf"), None, None, None)
        for k in scales:
            w = w0 * k
            for off in offsets:
                shifted = (c0 + off * n)
                poly = pm.offset_polygon(shifted.tolist(), w, curve="polyline")
                if len(poly) < 3:
                    continue
                trimmed = cm.trim_polygon(poly, shifted.tolist(), args.skip_ends_mm)
                if len(trimmed) < 3:
                    trimmed = poly
                score = mean_distance(trimmed, base)
                if score < best[0]:
                    best = (score, w, off, shifted)
        if best[1] is None:
            continue
        base_score = mean_distance(pm.offset_polygon(cl, float(seg["width_mm"]), curve="polyline"), base)
        seg["width_edb_mm"] = round(w0, 6)
        seg["width_mm"] = round(best[1], 6)
        seg["width_source"] = "joint_fit"
        seg["offset_mm"] = round(best[2], 6)
        seg["fit_mean_dist_mm"] = round(best[0], 6)
        seg["centerline"] = [[round(float(x), 6), round(float(y), 6)] for x, y in best[3]]
        fitted += 1
        if best[0] < base_score:
            improved += 1
    args.param.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"joint-fitted {fitted} segments ({improved} improved) -> {args.param}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
