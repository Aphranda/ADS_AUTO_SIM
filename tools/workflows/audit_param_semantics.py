#!/usr/bin/env python3
"""Audit layout scripts against the parametric-vs-baseline semantics.

Semantics: ``docs/arch/PARAM_VS_BASELINE_SEMANTICS.md``

Each script under ``tools/layout`` and ``tools/extract`` is classified from its
source:

* ``baseline_extract``   reads an ``.aedb``/``.brd`` and has no generation input
                         (width/gap) parameter -> may only write baseline files
* ``parametric_generate``takes width/gap/length parameters and does not open an EDB
* ``render_only``        reads JSON/SVG only
* ``mixed``              reads an EDB **and** accepts generation parameters  (violation)

Plus file-level checks on the JSON artifacts we produce:

* P-05: every ``*_param*.json`` / ``*_baseline*.json`` must declare ``kind``
* P-01: a parametric file must not carry geometry results (``outline``/``points``)
  as its parameters, and must declare ``degrees_of_freedom``

Usage:
    python tools/workflows/audit_param_semantics.py [--json OUT]
Exit code 0 = PASS.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCAN_DIRS = ("tools/layout", "tools/extract")
ARTIFACT_GLOBS = (
    # only the artifacts governed by this semantics: lane snapshots + rebuilt layouts.
    # API extracts / stats files (evidence/*.json) have their own schemas.
    "projects/*/layout/lanes_param/*.json",
    "projects/*/layout/lanes_rebuilt/*.json",
)
SCRIPT_EXCEPTIONS = {
    # documented baseline copiers: they read the EDB and copy copper verbatim, the
    # width/gap flags only select what to copy (no geometry synthesis)
    "tools/layout/copy_board_geometry.py": "baseline copier (documented exception)",
}

GEN_PARAM = re.compile(r"--(w|width|gap|length|pitch|w-mm|gap-mm|length-mm|trace-w|trace-gap)", re.I)
EDB_READ = re.compile(r"Edb\(|\.aedb|edb_to_dxf|read_aedb", re.I)
WRITE_JSON = re.compile(r"write_text\(|json\.dump", re.I)
GEOMETRY_FIELDS = ("outline", "points", "polygon", "centerline")
GRANDFATHERED = (
    "diff_cpwg_tlf50",              # historical baseline artifacts (pre 2026-12-13)
    "layout/core_pairs/",           # legacy per-pair layouts generated before the rule
    "bfp_real_board_hfss/layouts/",
    "sp8t_real_board_hfss/layouts/",
)


def classify(path: Path) -> dict:
    src = path.read_text(encoding="utf-8", errors="replace")
    reads_edb = bool(EDB_READ.search(src))
    has_gen = bool(GEN_PARAM.search(src))
    writes = bool(WRITE_JSON.search(src))
    if reads_edb and has_gen:
        kind = "mixed"
    elif reads_edb:
        kind = "baseline_extract"
    elif has_gen and writes:
        kind = "parametric_generate"
    elif writes:
        kind = "render_only" if ".svg" in src.lower() else "unknown"
    else:
        kind = "render_only"
    return {"script": path.relative_to(REPO).as_posix(), "kind": kind,
            "reads_edb": reads_edb, "generation_params": has_gen, "writes_json": writes}


def audit_artifact(path: Path) -> list[str]:
    problems: list[str] = []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return [f"{path.name}: unreadable JSON"]
    if not isinstance(data, dict):
        return []
    name = path.name.lower()
    meta = data.get("metadata") if isinstance(data.get("metadata"), dict) else {}
    kind = data.get("kind") or meta.get("kind")
    looks_param = "_param" in name or "_params" in name
    looks_baseline = "_baseline" in name or "_extracted" in name
    rel = path.as_posix()
    grandfathered = any(token in rel for token in GRANDFATHERED)
    if grandfathered:
        return []
    if (looks_param or looks_baseline) and not kind:
        problems.append(f"{path.name}: missing kind (baseline|parametric) [P-05]")
    if looks_param and kind not in ("parametric", "reproducible_snapshot"):
        problems.append(f"{path.name}: named as parameters but kind={kind!r}, expected "
                        f"'parametric' or 'reproducible_snapshot' [P-05]")
    if kind == "parametric":
        text = json.dumps(data, ensure_ascii=False)
        present = [f for f in GEOMETRY_FIELDS if '"' + f + '"' in text]
        if present:
            problems.append(f"{path.name}: parametric file carries geometry results "
                            f"{present} [P-01]")
        if not (data.get("degrees_of_freedom") or meta.get("degrees_of_freedom")):
            problems.append(f"{path.name}: missing degrees_of_freedom [P-03]")
    if kind == "reproducible_snapshot":
        if not (data.get("source") or meta.get("source")):
            problems.append(f"{path.name}: snapshot without source [P-05]")
        if not (data.get("reproduce") or meta.get("reproduce")):
            problems.append(f"{path.name}: snapshot without reproduce recipe [P-02]")
    return problems


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", type=Path, default=None)
    args = ap.parse_args(argv)

    scripts = []
    for d in SCAN_DIRS:
        for path in sorted((REPO / d).glob("*.py")):
            info = classify(path)
            if any(token in info["script"] for token in GRANDFATHERED):
                info["grandfathered"] = True
            scripts.append(info)

    artifacts: list[str] = []
    seen: set[str] = set()
    for pattern in ARTIFACT_GLOBS:
        for path in sorted(REPO.glob(pattern)):
            if path.name in seen:
                continue
            seen.add(path.name)
            artifacts += audit_artifact(path)

    counts: dict[str, int] = {}
    for s in scripts:
        counts[s["kind"]] = counts.get(s["kind"], 0) + 1
    violations = [f"{s['script']}: classified mixed (reads EDB and takes generation "
                  f"parameters in one tool) [P-04]"
                  for s in scripts if s["kind"] == "mixed" and not s.get("grandfathered")
                  and s["script"] not in SCRIPT_EXCEPTIONS]
    warnings = [f"{s['script']}: mixed (grandfathered) [P-04]"
                for s in scripts if s["kind"] == "mixed" and s.get("grandfathered")]
    failures = violations + artifacts

    payload = {
        "schema_version": "0.1.0",
        "kind": "param_semantics_audit",
        "semantics": "docs/arch/PARAM_VS_BASELINE_SEMANTICS.md",
        "scripts": scripts,
        "counts": counts,
        "violations": failures,
        "warnings": warnings,
        "verdict": "PASS" if not failures else "FAIL",
    }
    print(json.dumps({"counts": counts, "violations": len(failures)}, ensure_ascii=False))
    for line in failures[:20]:
        print("  FAIL", line)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print("wrote", args.json)
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
