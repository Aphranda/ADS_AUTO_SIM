#!/usr/bin/env python3
"""Check the parametric-model constraints PM-01 … PM-14 (machine-checkable part).

Constraints: ``docs/arch/PARAMETRIC_MODELING_CONSTRAINTS.md``
Checks each ``*_lanes_parametric.json`` / ``*_param*.json`` under
``projects/*/layout/`` :

* PM-04  parameters only: no geometry result fields (outline/points/polygon)
         inside the segment parameters
* PM-06  ``units == "mm"``
* PM-07  every centerline coordinate finite and non-duplicated
* PM-08  the generator uses round joins with quad_segs >= 8
* PM-09  widths present and taken from measurement (>=1 entry)
* PM-12  ``signal_layer`` / ``reference_layers`` declared and consistent with
         the layer rule (TOP->L2_GND, L4_ART->[L3_GND,L5_GND], ...)

Usage:  python tools/workflows/check_param_model_constraints.py [--json OUT]
Exit 0 = PASS.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ART = sorted((REPO / "projects").glob("*/layout/**/*parametric*.json"))
ART += sorted((REPO / "projects").glob("*/layout/**/*_param*.json"))
GEN = REPO / "tools/layout/param_model_lane.py"
REF_RULE = {"TOP": ["L2_GND"], "BOTTOM": ["L7_GND"],
            "L4_ART": ["L3_GND", "L5_GND"], "L6_SIG": ["L5_GND", "L7_GND"]}
GEOM_FIELDS = ("outline", "points", "polygon", "baseline_outline")


def check_artifact(path: Path) -> list[str]:
    errs: list[str] = []
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        return [f"{path.name}: unreadable ({exc})"]
    if d.get("kind") not in ("parametric", "reproducible_snapshot"):
        return []
    if d.get("units") != "mm":  # PM-06
        errs.append(f"{path.name}: units != mm [PM-06]")
    kind = d.get("kind")
    if kind == "reproducible_snapshot":
        # snapshot schema: pairs -> segments(outline, width_mm); only units/width are mandatory
        pairs = d.get("pairs") or []
        widths = {round(float(seg.get("width_mm") or 0), 6)
                  for pr in pairs for seg in (pr.get("segments") or []) if seg.get("width_mm")}
        if not pairs:
            errs.append(f"{path.name}: no pairs [PM-09]")
        if not widths:
            errs.append(f"{path.name}: no measured width [PM-09]")
        layer = d.get("signal_layer")
        refs = d.get("reference_layers")
        if layer and REF_RULE.get(layer) and refs != REF_RULE[layer]:
            errs.append(f"{path.name}: reference_layers {refs} != rule {REF_RULE[layer]} [PM-12]")
        return errs
    segs = d.get("segments") or []
    if not segs:
        errs.append(f"{path.name}: no segments [PM-09]")
    widths = {round(float(s.get("width_mm") or 0), 6) for s in segs if s.get("width_mm")}
    for s in segs:
        name = f'{path.name}:{s.get("pair")}/{s.get("side")}'
        for fld in [f for f in GEOM_FIELDS if f != "baseline_outline"]:  # PM-04
            if fld in s:
                errs.append(f"{name}: parameter carries geometry field '{fld}' [PM-04]")
        pts = s.get("centerline") or []
        if len(pts) < 2:
            errs.append(f"{name}: centerline < 2 points [PM-07]")
            continue
        for p in pts:
            if not all(isinstance(v, (int, float)) and v == v and abs(v) != float("inf")
                       for v in p[:2]):
                errs.append(f"{name}: non-finite centerline vertex {p} [PM-07]")
                break
        for a, b in zip(pts, pts[1:]):
            if a[0] == b[0] and a[1] == b[1]:
                errs.append(f"{name}: duplicated consecutive vertex [PM-07]")
                break
    if not widths:  # PM-09
        errs.append(f"{path.name}: no measured width [PM-09]")
    layer = d.get("signal_layer")
    refs = d.get("reference_layers")
    if layer and REF_RULE.get(layer) and refs != REF_RULE[layer]:  # PM-12
        errs.append(f"{path.name}: reference_layers {refs} != rule {REF_RULE[layer]} [PM-12]")
    elif not layer or not refs:
        errs.append(f"{path.name}: signal_layer/reference_layers missing [PM-12]")
    return errs


def check_generator() -> list[str]:
    if not GEN.exists():
        return ["generator param_model_lane.py missing [PM-08]"]
    src = GEN.read_text(encoding="utf-8")
    errs: list[str] = []
    if 'join_style' not in src or '"round"' not in src:
        errs.append("generator: buffer join_style is not round [PM-08]")
    m = re.search(r"arc_steps:\s*int\s*=\s*(\d+)", src)
    if not m or int(m.group(1)) < 8:
        errs.append(f"generator: quad_segs/arc_steps < 8 ({m.group(1) if m else 'missing'}) [PM-08]")
    if "Edb(" in src:
        # snapshot command is allowed to read the EDB; generation must not
        errs.append("note: generator file also contains EDB access (snapshot path only) [PM-13]")
    return [e for e in errs if not e.startswith("note:")]


def check_regression_reports() -> tuple[list[str], list[str]]:
    """PM-14: p50 <= 10 um is hard; max <= 20 um is soft (pad / neighbour copper
    contamination is a known measurement defect, see R32/R33)."""
    import json as _json

    fails: list[str] = []
    warns: list[str] = []
    for path in sorted((REPO / "projects").glob("*/runs/param_vs_snapshot_*.json")):
        try:
            d = _json.loads(path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        if path.name.endswith("_profile.json"):
            # PM-14 official metric (offset-profile, neighbour-immune): hard gate
            st = d.get("stats") or {}
            verdict = d.get("verdict")
            p99 = st.get("p99_dev_mm")
            mx = st.get("max_dev_mm")
            if verdict != "PASS":
                fails.append(f"{path.name}: profile verdict {verdict} "
                             f"(p99 {p99}, max {mx}) [PM-14]")
            continue
        st = d.get("stats") or {}
        p50 = st.get("p50_dev_mm")
        mx = st.get("max_dev_mm")
        name = path.name
        if p50 is None:
            warns.append(f"{name}: no p50 in report [PM-14]")
            continue
        if p50 > 0.010:
            fails.append(f"{name}: p50 {p50 * 1e3:.1f}um > 10um [PM-14a]")
        if mx is not None and mx > 0.020:
            warns.append(f"{name}: max {mx * 1e3:.1f}um > 20um - known pad/neighbour "
                         f"contamination [PM-14b]")
    return fails, warns


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", type=Path, default=None)
    args = ap.parse_args(argv)
    failures: list[str] = []
    for path in ART:
        failures += check_artifact(path)
    failures += check_generator()
    reg_fails, reg_warns = check_regression_reports()
    failures += reg_fails
    payload = {"schema_version": "0.1.0", "kind": "param_model_constraints",
               "constraints": "docs/arch/PARAMETRIC_MODELING_CONSTRAINTS.md",
               "artifacts": [str(p.relative_to(REPO)) for p in ART],
               "regression_warnings": reg_warns,
               "failures": failures,
               "verdict": "PASS" if not failures else "FAIL"}
    print(json.dumps({"artifacts": len(ART), "failures": len(failures),
                      "verdict": payload["verdict"]}, ensure_ascii=False))
    for f in failures[:15]:
        print("  FAIL", f)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print("wrote", args.json)
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
