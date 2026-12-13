#!/usr/bin/env python3
"""Unit-check the deviation metrics on synthetic segments with known answers.

Cases (centerline on the x axis, width 0.2 mm):
  A identical        -> expect 0
  B wider by 0.05    -> expect 0.025
  C shifted by 0.03  -> expect 0.03
  D neighbour copper 0.1 mm away, otherwise identical -> expect 0 (immune)

Usage: python tools/workflows/test_param_metrics.py
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
HERE = REPO / "tools" / "layout"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


pm = _load("pm", HERE / "param_model_lane.py")
cm = _load("cm", HERE / "compare_param_vs_snapshot.py")

CL = [[0.0, 0.0], [10.0, 0.0], [20.0, 0.0]]
W = 0.2


def shifted(dy: float):
    return [[p[0], p[1] + dy] for p in CL]


def polygon(centre, width):
    return pm.offset_polygon(centre, width, curve="polyline")


def main(argv=None) -> int:
    import argparse
    import json
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", type=Path, default=None)
    args = ap.parse_args(argv)
    gen = polygon(CL, W)
    cases = {
        "A_identical": (polygon(CL, W), 0.0),
        "B_wider_0p05": (polygon(CL, W + 0.05), 0.025),
        "C_shift_0p03": (polygon(shifted(0.03), W), 0.03),
        "D_neighbour": (None, 0.0),
    }
    # D: identical copper plus a neighbour strip 0.1 mm below the lower rail
    nb = polygon(shifted(-(W / 2 + 0.1 + W / 2)), W)
    cases["D_neighbour"] = (gen + nb, 0.0)

    metrics = {
        "max": lambda b: pm.max_deviation(gen, b),
        "rails": lambda b: cm.rail_deviation(gen, b, CL, W),
        "base_to_gen": lambda b: pm.max_deviation(b, gen),
    }
    tol = 0.004
    print(f"{'case':16}{'expect':>9}" + "".join(f"{m:>14}" for m in metrics) + "   verdict")
    ok_all = {}
    for name, (base, expect) in cases.items():
        row = f"{name:16}{expect:9.4f}"
        for m, fn in metrics.items():
            try:
                v = fn(base)
            except Exception as exc:  # noqa: BLE001
                v = float("nan")
                print(f"  {m} raised {type(exc).__name__}: {exc}")
            row += f"{v:14.5f}"
            ok = abs(v - expect) <= tol
            ok_all.setdefault(m, []).append(ok)
        print(row)
    print()
    fails = 0
    for m, oks in ok_all.items():
        verdict = "PASS" if all(oks) else "FAIL"
        if verdict == "FAIL":
            fails += 1
        print(f"  {m:14} {verdict}  ({sum(oks)}/{len(oks)})")
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps({"kind": "param_metric_selftest",
                                         "verdict": "PASS" if fails == 0 else "FAIL",
                                         "metrics": {m: all(v) for m, v in ok_all.items()}},
                                        ensure_ascii=False, indent=2), encoding="utf-8")
        print("wrote", args.json)
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
