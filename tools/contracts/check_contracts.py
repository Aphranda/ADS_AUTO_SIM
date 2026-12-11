#!/usr/bin/env python3
"""W0: input-contract checks for stackups, project configs and scoring profiles.

Runs without AEDT, so it is the cheapest gate and always runs first.
Exit: 0 all contracts hold, 4 at least one violation.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "projects" / "dsp_cpwg_baseline" / "runs" / "contracts.json"


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def check_stackup(path: Path) -> list[str]:
    """Schema of config/stackups/*.json: layers_bottom_to_top + materials."""
    errs: list[str] = []
    data = load(path)
    layers = data.get("layers_bottom_to_top") or data.get("layers") or []
    materials = data.get("materials") or {}
    if not layers:
        return [f"{path.name}: no layers_bottom_to_top"]
    names = [ly.get("name") for ly in layers]
    if len(names) != len(set(names)):
        errs.append(f"{path.name}: duplicate layer names")
    for ly in layers:
        th = ly.get("thickness_mm")
        if th is None:
            errs.append(f"{path.name}:{ly.get('name')}: missing thickness_mm")
        elif float(th) <= 0:
            errs.append(f"{path.name}:{ly.get('name')}: thickness_mm <= 0")
        kind = ly.get("kind", ly.get("type"))
        if kind == "dielectric":
            mat = materials.get(ly.get("material"), {})
            er = mat.get("er", mat.get("permittivity"))
            if er is None:
                errs.append(f"{path.name}:{ly.get('name')}: dielectric material without Dk")
            elif not (1.0 < float(er) < 20.0):
                errs.append(f"{path.name}:{ly.get('name')}: Dk out of range ({er})")
    geom = data.get("geometry") or {}
    if geom.get("signal_layer") and geom["signal_layer"] not in names:
        errs.append(f"{path.name}: geometry.signal_layer not in layers")
    if geom.get("reference_ground_layer") and geom["reference_ground_layer"] not in names:
        errs.append(f"{path.name}: geometry.reference_ground_layer not in layers")
    return errs


ACTIVE_FAMILIES = ("diff_cpwg", "dsp_cpwg")


def check_project(path: Path) -> list[str]:
    """Schema of config/projects/*.json: stackup_config + frequency + layout.defaults.

    Legacy families (SMA/BFP/SP8T/...) predate this contract and are reported as
    skipped instead of failing the active-project gate.
    """
    errs: list[str] = []
    data = load(path)
    ident = "{} {} {}".format(data.get("project_id", ""), data.get("device_family", ""),
                              path.name).lower()
    if not any(fam in ident for fam in ACTIVE_FAMILIES):
        return ["SKIP"]
    if "stackup_config" not in data:
        errs.append(f"{path.name}: missing stackup_config")
    else:
        ref = Path(str(data["stackup_config"]))
        ref_path = ref if ref.is_absolute() else (REPO / ref)
        if not ref_path.exists():
            errs.append(f"{path.name}: stackup_config not found ({ref_path})")
    freq = data.get("frequency") or {}
    lo, hi = freq.get("start_ghz"), freq.get("stop_ghz")
    if lo is None or hi is None:
        errs.append(f"{path.name}: missing frequency.start_ghz/stop_ghz")
    elif float(lo) >= float(hi):
        errs.append(f"{path.name}: frequency start >= stop")
    defaults = (data.get("layout") or {}).get("defaults") or {}
    length = defaults.get("length_mm", data.get("length_mm"))
    if length is None:
        def find(obj, key):
            if isinstance(obj, dict):
                if key in obj:
                    return obj[key]
                for v in obj.values():
                    hit = find(v, key)
                    if hit is not None:
                        return hit
            elif isinstance(obj, list):
                for v in obj:
                    hit = find(v, key)
                    if hit is not None:
                        return hit
            return None
        length = None
        for key in ("length_mm", "l_diff", "trace_length_mm"):
            length = find(data, key)
            if length is not None:
                break
    if length is None:
        errs.append(f"{path.name}: missing length_mm")
    elif float(length) <= 0:
        errs.append(f"{path.name}: length_mm <= 0")
    for key in ("w_mil", "s_mil", "g_mil"):
        if key in defaults and float(defaults[key]) <= 0:
            errs.append(f"{path.name}: {key} <= 0")
    return errs

def check_scoring(path: Path) -> list[str]:
    """Generic checks for every scoring profile; diff-CPWG metrics only for that family."""
    errs: list[str] = []
    data = load(path)
    band = data.get("band_ghz") or data.get("band") or {}
    lo, hi = band.get("min"), band.get("max")
    if lo is not None and hi is not None and float(lo) >= float(hi):
        errs.append(f"{path.name}: band_ghz min >= max")
    metrics = data.get("metrics") or data.get("limits") or data.get("gates") or []
    if not metrics and "diff_cpwg" not in (str(data.get("score_profile_id", "")) + path.name):
        return ["SKIP"]  # unknown schema family: not part of the diff-CPWG contract
    for m in metrics:
        if not isinstance(m, dict) or "id" not in m:
            errs.append(f"{path.name}: metric entry without id")
    profile = str(data.get("score_profile_id", "")) + path.name
    if "diff_cpwg" in profile:
        ids = {m.get("id") for m in metrics if isinstance(m, dict)}
        for required in ("zdiff_mean_ohm", "sdd11_worst_db", "sdd21_min_db"):
            if required not in ids:
                errs.append(f"{path.name}: diff_cpwg metric {required} missing")
    return errs


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true", help="check every config found")
    ap.add_argument("--strict", action="store_true",
                    help="treat skipped (legacy/unknown schema) items as failures")
    args = ap.parse_args(argv)

    checks = []
    for pattern, fn in (("config/stackups/*.json", check_stackup),
                        ("config/projects/*.json", check_project),
                        ("config/scoring/**/*.json", check_scoring)):
        matched = sorted(REPO.glob(pattern))
        if not matched:
            checks.append({"file": pattern, "ok": False, "skipped": False,
                           "errors": [f"no files matched {pattern}"]})
            continue
        for path in matched:
            errs = fn(path)
            skipped = errs == ["SKIP"]
            ok = (not errs) or (skipped and not args.strict)
            checks.append({"file": str(path.relative_to(REPO)), "ok": ok,
                           "skipped": skipped, "errors": [] if skipped else errs})

    failed = [c for c in checks if not c["ok"]]
    skipped = [c for c in checks if c["skipped"]]
    payload = {"schema_version": "0.2.0", "kind": "contracts", "checked": len(checks),
               "failed": len(failed), "skipped": len(skipped), "strict": bool(args.strict),
               "results": checks,
               "verdict": "PASS" if not failed else "FAIL"}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    for c in checks:
        flag = "SKIP" if c["skipped"] else ("OK  " if c["ok"] else "FAIL")
        print(f"{flag}  {c['file']}")
        for e in c["errors"]:
            print(f"      - {e}")
    print(f"verdict: {payload['verdict']}  "
          f"({len(failed)} failed, {len(skipped)} skipped / {len(checks)} checked) -> {OUT}")
    return 0 if not failed else 4


if __name__ == "__main__":
    raise SystemExit(main())
