#!/usr/bin/env python3
"""Strict constraint gate for parametric / copied layout JSON.

Modelling must fail closed: a layout that violates any rule is rejected, with the
exact rule and object reported. This is the gate W8/W9 should call before a model
is used for simulation.

Rules
-----
R1  units must be "mm"
R2  every polygon: >= 3 finite points, |coord| < 1e4 mm
R3  every polygon has positive area
R4  metadata.geometry_validation.status == "passed" (when present)
R5  every area_check.ok is true and rel_error <= --area-tol (default 0.005)
R6  ports: when present, >= 2, and each port's layer carries a polygon
R7  params (when present): 0.02 <= w_mm <= 3, 0.02 <= gap_mm <= 3, 1 <= length_mm <= 500

Usage:
    python tools/layout/check_layout_constraints.py --layout <json> [--json-out <path>]
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def shoelace(pts) -> float:
    a = 0.0
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        a += x1 * y2 - x2 * y1
    return abs(a) / 2.0


def check(data: dict, area_tol: float) -> list[dict]:
    v: list[dict] = []

    def add(rule, detail, obj=None):
        v.append({"rule": rule, "detail": detail, "object": obj})

    if str(data.get("units", "")).lower() != "mm":
        add("R1", f"units={data.get('units')!r} (expected 'mm')")

    layers_with_polys = set()
    for idx, s in enumerate(data.get("shapes", [])):
        if s.get("kind") in ("rect", "polygon"):
            layers_with_polys.add(str(s.get("layer", "")))
        if s.get("kind") != "polygon":
            continue
        pts = s.get("points") or []
        name = s.get("name", f"polygon[{idx}]")
        layers_with_polys.add(str(s.get("layer", "")))
        if len(pts) < 3:
            add("R2", f"{len(pts)} points", name)
            continue
        bad = [p for p in pts if not (math.isfinite(p[0]) and math.isfinite(p[1]))
               or abs(p[0]) > 1e4 or abs(p[1]) > 1e4]
        if bad:
            add("R2", f"{len(bad)} non-finite/out-of-range points", name)
            continue
        if shoelace(pts) <= 1e-9:
            add("R3", "zero area", name)

    meta = data.get("metadata") or {}
    val = meta.get("geometry_validation") or {}
    status = str(val.get("status", ""))
    if status and status != "passed":
        add("R4", f"geometry_validation.status={status}")

    for c in val.get("area_checks") or []:
        rel = c.get("rel_error")
        if not c.get("ok") or rel is None or rel != rel or rel > area_tol:
            add("R5", f"area rel_error={rel}", f"{c.get('net')}@{c.get('layer')}")

    ports = data.get("ports") or []
    if ports:
        if len(ports) < 2:
            add("R6", f"only {len(ports)} ports")
        for p in ports:
            if str(p.get("layer", "")) not in layers_with_polys:
                add("R6", f"port layer {p.get('layer')!r} has no polygon", p.get("name"))

    params = meta.get("params") or {}
    if params:
        for key, lo, hi in (("w_mm", 0.02, 3.0), ("gap_mm", 0.02, 3.0), ("length_mm", 1.0, 500.0)):
            if key in params:
                val_ = params[key]
                if not isinstance(val_, (int, float)) or not (lo <= val_ <= hi):
                    add("R7", f"{key}={val_} outside [{lo}, {hi}]")
    return v


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--layout", type=Path, required=True)
    ap.add_argument("--area-tol", type=float, default=0.005)
    ap.add_argument("--json-out", type=Path, default=None)
    args = ap.parse_args(argv)

    data = json.loads(args.layout.read_text(encoding="utf-8"))
    violations = check(data, args.area_tol)
    by_rule: dict[str, int] = {}
    for item in violations:
        by_rule[item["rule"]] = by_rule.get(item["rule"], 0) + 1
    verdict = "PASS" if not violations else "FAIL"
    payload = {"schema_version": "0.1.0", "kind": "layout_constraints",
               "layout": str(args.layout), "verdict": verdict,
               "area_tol": args.area_tol, "violations": violations,
               "by_rule": by_rule}
    out = args.json_out or (REPO / "projects/dsp_cpwg_baseline/runs/layout_constraints.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"{verdict}  {args.layout.name}  violations={len(violations)}  by_rule={by_rule}")
    for item in violations[:8]:
        print(f"  {item['rule']} {item['object']} :: {item['detail']}")
    return 0 if verdict == "PASS" else 4


if __name__ == "__main__":
    raise SystemExit(main())
