#!/usr/bin/env python3
"""Overlay the parametric copper on the snapshot copper for the worst segments.

Answers "why does the deviation stay at X um": width mismatch, lateral offset,
or a shape difference (pad wing / local widening).

Usage:
    python tools/layout/plot_param_vs_snapshot_diff.py \
        --param projects/dsp_cpwg_baseline/layout/lanes_parametric/dsp_top_lanes_parametric.json \
        --top 3 --out projects/dsp_cpwg_baseline/evidence/param_diff_top.png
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


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--param", type=Path, required=True)
    ap.add_argument("--top", type=int, default=3)
    ap.add_argument("--curve", choices=["polyline", "spline"], default="polyline")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args(argv)

    param = json.loads(args.param.read_text(encoding="utf-8"))
    rows = []
    for seg in param.get("segments", []):
        base = seg.get("baseline_outline")
        if not base:
            continue
        poly = pm.offset_polygon(seg["centerline"], seg["width_mm"], curve=args.curve)
        if len(poly) < 3:
            continue
        rows.append((pm.max_deviation(poly, base), seg, poly, base))
    rows.sort(key=lambda r: r[0], reverse=True)
    rows = rows[: args.top]

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon as MPolygon

    fig, axes = plt.subplots(1, len(rows), figsize=(6.0 * len(rows), 5.6), dpi=160, squeeze=False)
    for ax, (dev, seg, poly, base) in zip(axes[0], rows):
        ax.add_patch(MPolygon([(p[0], p[1]) for p in base], closed=True, fill=False,
                              ec="#444444", lw=1.1, ls="--", label="snapshot (baseline)"))
        ax.add_patch(MPolygon([(p[0], p[1]) for p in poly], closed=True, fill=True,
                              fc="#1f77b4", ec="#1f77b4", alpha=0.45, label="parametric"))
        cx = [p[0] for p in seg["centerline"]]
        cy = [p[1] for p in seg["centerline"]]
        ax.plot(cx, cy, "-", color="#d62728", lw=0.8, label="centerline")
        ax.set_aspect("equal")
        ax.grid(True, color="#efefef", lw=0.5)
        ax.set_title(f"{seg['pair']}/{seg['side']}  dev={dev*1e3:.1f} µm  "
                     f"w={seg['width_mm']:.4f} mm", fontsize=9)
        ax.tick_params(labelsize=6)
        ax.legend(fontsize=6, loc="best")
    fig.suptitle(f"parametric vs snapshot - worst {len(rows)} segments "
                 f"({args.param.name})", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.out, bbox_inches="tight")
    print("wrote", args.out)
    for dev, seg, _p, _b in rows:
        print(f"  {seg['pair']}/{seg['side']} dev={dev*1e3:.1f}um w={seg['width_mm']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
