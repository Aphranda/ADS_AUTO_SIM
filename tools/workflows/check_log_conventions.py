#!/usr/bin/env python3
"""W0: log-convention conformance (docs/dsp_sim/LOG_CONVENTIONS.md).

Checks, in the order of the conventions document:

1. the conventions/index docs exist and carry the 5 header keys;
2. every run record JSON under projects/*/runs/ has schema_version, kind and
   (verdict or status) - the fields a log needs to be quotable;
3. every score/receipt file referenced by EVIDENCE_INDEX.md exists;
4. PARAM_ATTEMPT_LOG.md has the timeline table with the 6 required columns and
   the "don't do this" list;
5. MANUAL_INTERVENTION_LOG.md exists and each row has the required fields;
6. round reports: only reports created after the cut-off (D-LOG-01) are enforced;
   older ones are reported as grandfathered WARN, never FAIL.

Legacy files are never rewritten by this tool.

Usage:
    python tools/workflows/check_log_conventions.py [--json out.json]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

REPO = Path(r"D:\Work\ADS_AUTO_SIM")
DOCS = REPO / "docs/dsp_sim"
HEADER_KEYS = ["Status:", "Domain:", "Canonical:", "Related:", "Last updated:"]
ROUND_CUTOFF = 43          # D-LOG-01: reports below this number are grandfathered
REQUIRED_ROUND_SECTIONS = ["## 1.", "## 2.", "## 3.", "## 4.", "## 5.", "## 6."]
ATTEMPT_COLUMNS = ["#", "时间", "尝试", "结果", "证据", "结论"]


def load(p: Path):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", type=Path, default=None)
    args = ap.parse_args(argv)

    checks: list[dict] = []

    def check(name: str, ok: bool, detail: str = "", warn_only: bool = False):
        checks.append({"check": name, "ok": bool(ok), "warn_only": bool(warn_only),
                       "detail": str(detail)[:300]})

    # 1. canonical docs + header keys
    for rel in ("docs/dsp_sim/LOG_CONVENTIONS.md", "docs/dsp_sim/LOG_INDEX.md",
                "docs/dsp_sim/MANUAL_INTERVENTION_LOG.md", "docs/dsp_sim/PARAM_ATTEMPT_LOG.md",
                "docs/dsp_sim/ENV_LOG.md", "docs/dsp_sim/ROUND_INDEX.md",
                "docs/dsp_sim/HANDOVER.md", "docs/dsp_sim/ACCEPTANCE.md",
                "docs/dsp_sim/PARAM_MODELING.md", "docs/dsp_sim/EVIDENCE_INDEX.md",
                "docs/dsp_sim/BASELINE.md", "docs/dsp_sim/PROJECT_SYSTEM.md"):
        p = REPO / rel
        if not p.exists():
            check(f"doc {rel}", False, "missing")
            continue
        text = p.read_text(encoding="utf-8")
        missing = [k for k in HEADER_KEYS if k not in text]
        check(f"doc {rel}", not missing, f"missing header keys={missing}")

    # 2. run records. Enforce strictly on the artefacts the CURRENT workflows
    # write (their names are stable); everything else predates the convention and
    # is grandfathered (D-LOG-01). mtime is useless here - a git checkout bumps it.
    run_dir = REPO / "projects/dsp_cpwg_baseline/runs"
    STRICT = ("param_channel_", "contracts.json", "system_audit.json", "log_conventions.json",
              "check_all.json", "smoke.json")
    bad_runs, legacy_runs = [], []
    for p in sorted(run_dir.glob("*.json")):
        d = load(p)
        if not isinstance(d, dict):
            bad_runs.append(f"{p.name}: not an object")
            continue
        missing = [k for k in ("schema_version", "kind") if k not in d]
        if "verdict" not in d and "status" not in d:
            missing.append("verdict|status")
        if missing:
            strict = any(p.name.startswith(s) or p.name == s for s in STRICT)
            (bad_runs if strict else legacy_runs).append(f"{p.name}: {missing}")
    check("run records (new)", not bad_runs, f"{len(bad_runs)} incomplete: {bad_runs[:3]}")
    check("run records (legacy grandfathered)", True,
          f"{len(legacy_runs)} records predate the convention", warn_only=True)

    # 2a. legacy sidecar: every grandfathered record must appear in legacy_index.json
    # with the standard fields, so old evidence is still machine-readable without
    # rewriting the originals (D-LOG-01 + derived index).
    li = load(run_dir / "legacy_index.json")
    if li:
        indexed = {r["path"] for r in li.get("records", [])}
        try:
            import datetime as _dt
            index_ts = _dt.datetime.fromisoformat(li.get("generated_at"))
            index_epoch = index_ts.timestamp()
        except Exception:  # noqa: BLE001
            index_epoch = 0.0
        missing = []
        for entry in legacy_runs:
            name = entry.split(":")[0]
            rel = f"projects/dsp_cpwg_baseline/runs/{name}"
            if rel in indexed:
                continue
            # records written after the sidecar was generated simply need a rerun
            p = REPO / rel
            if p.exists() and p.stat().st_mtime > index_epoch + 1:
                continue
            missing.append(name)
        need = ("schema_version", "kind", "status", "generated_at", "sha256")
        incomplete = [r["path"] for r in li.get("records", []) if any(k not in r for k in need)]
        check("legacy index coverage", not missing and not incomplete,
              f"missing={len(missing)} incomplete={len(incomplete)} total={li.get('count')}")
    else:
        check("legacy index coverage", False, "runs/legacy_index.json missing (run build_evidence_index)")


    # 2b. run directories (D-RUNID-01, §10.4): manifest fields + logs present
    run_dirs = sorted((REPO / "projects/Diff_Via_Sim/runs").glob("*/manifest.json"))
    bad_dirs = []
    for mf in run_dirs:
        d = load(mf) or {}
        need = ["schema_version", "kind", "run_id", "timestamp", "backend", "route",
                "command", "env", "status", "exit_code", "duration_s", "artifacts", "metrics"]
        missing = [k for k in need if k not in d]
        if not (mf.parent / "logs").exists():
            missing.append("logs/")
        if str(mf.parent.name) != str(d.get("run_id")):
            missing.append("run_id!=dirname")
        if missing:
            bad_dirs.append(f"{mf.parent.name}: {missing}")
    check("run directories", not bad_dirs, f"{len(bad_dirs)} bad of {len(run_dirs)}: {bad_dirs[:3]}")

    # 2c. events.jsonl schema (conventions §6): one JSON object per line
    ev_bad = []
    for ev in sorted((REPO / "projects/Diff_Via_Sim/runs").glob("*/logs/events.jsonl")):
        for i, ln in enumerate(ev.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            ln = ln.strip()
            if not ln:
                continue
            try:
                d = json.loads(ln)
            except Exception:
                ev_bad.append(f"{ev.parent.parent.name}:{i} not JSON")
                continue
            missing = [k for k in ("label", "operation", "status", "timestamp_epoch", "elapsed_s")
                       if k not in d]
            if d.get("status") not in ("running", "ok", "failed"):
                missing.append(f"status={d.get('status')}")
            if d.get("status") in ("ok", "failed") and "duration_s" not in d:
                # the terminal event carries total_elapsed_s instead of duration_s
                if not (d.get("operation") == "lifecycle_finish" and "total_elapsed_s" in d):
                    missing.append("duration_s")
            if missing:
                ev_bad.append(f"{ev.parent.parent.name}:{i} {missing}")
    check("events.jsonl schema", not ev_bad, f"{len(ev_bad)} bad lines: {ev_bad[:3]}")

    # 3. evidence index coverage
    index = DOCS / "EVIDENCE_INDEX.md"
    if index.exists():
        text = index.read_text(encoding="utf-8")
        import re
        refs = set(re.findall(r"(?:projects/[\w./-]+/)?(?:runs|results)/[\w./-]+\.(?:json|s4p|svg)",
                              text))
        missing = []
        for rel in sorted(refs):
            cand = (REPO / rel) if rel.startswith("projects/") else \
                   (REPO / "projects/dsp_cpwg_baseline" / rel)
            if not cand.exists():
                missing.append(rel)
        check("evidence index targets", not missing, f"missing={missing[:5]} ({len(missing)})")
    else:
        check("evidence index targets", False, "EVIDENCE_INDEX.md missing")

    # 4. attempt log columns
    al = DOCS / "PARAM_ATTEMPT_LOG.md"
    if al.exists():
        text = al.read_text(encoding="utf-8")
        header = next((ln for ln in text.splitlines() if ln.startswith("| # |")), "")
        missing = [c for c in ATTEMPT_COLUMNS if c not in header]
        check("attempt log columns", not missing, f"missing={missing}")
        check("attempt log negative list", "别再做" in text, "missing 负面清单")
    else:
        check("attempt log", False, "PARAM_ATTEMPT_LOG.md missing")

    # 5. intervention log fields
    mi = DOCS / "MANUAL_INTERVENTION_LOG.md"
    if mi.exists():
        text = mi.read_text(encoding="utf-8")
        needed = ["intervention_id", "level", "action", "reason", "reproducibility_impact"]
        missing = [k for k in needed if k not in text]
        check("intervention log fields", not missing, f"missing={missing}")
    else:
        check("intervention log", False, "MANUAL_INTERVENTION_LOG.md missing")

    # 5b. environment log: present and not stale (conventions §3.3, <= 90 days)
    snap = load(REPO / "projects/dsp_cpwg_baseline/runs/env_snapshot.json")
    if snap:
        try:
            import datetime as _dt
            ts = _dt.datetime.fromisoformat(snap["timestamp"])
            age = (_dt.datetime.now() - ts).days
            ok = age <= 90
            check("env snapshot freshness", ok, f"age={age} days (>90 needs refresh)")
            need = ["schema_version", "kind", "timestamp", "os", "python", "packages", "aedt", "license"]
            missing = [k for k in need if k not in snap]
            check("env snapshot fields", not missing, f"missing={missing}")
        except Exception as exc:  # noqa: BLE001
            check("env snapshot freshness", False, f"unparsable timestamp: {exc}")
    else:
        check("env snapshot", False, "runs/env_snapshot.json missing")

    # 5c. round index covers every ROUND_* report
    ri = DOCS / "ROUND_INDEX.md"
    if ri.exists():
        text = ri.read_text(encoding="utf-8")
        reports = [p.name for p in DOCS.glob("ROUND_*_REPORT.md")] + \
                  [p.name for p in DOCS.glob("ROUND_*_PARAM_REPORT.md")]
        missing = sorted({r for r in set(reports) if r not in text})
        check("round index coverage", not missing, f"{len(missing)} missing: {missing[:3]}")
    else:
        check("round index", False, "ROUND_INDEX.md missing")

    # 6. round reports (grandfathered below the cut-off)
    legacy, new_bad = [], []
    for p in sorted(DOCS.glob("ROUND_*_REPORT.md")):
        num = p.name.split("_")[1]
        try:
            n = int(num)
        except ValueError:
            continue
        text = p.read_text(encoding="utf-8")
        missing = [s for s in REQUIRED_ROUND_SECTIONS if s not in text]
        missing_h = [k for k in HEADER_KEYS if k not in text]
        if missing or missing_h:
            (new_bad if n >= ROUND_CUTOFF else legacy).append(p.name)
    check("round reports (new)", not new_bad, f"{len(new_bad)} non-conformant: {new_bad[:3]}")
    check("round reports (legacy grandfathered)", True,
          f"{len(legacy)} legacy reports below ROUND_{ROUND_CUTOFF:02d}", warn_only=True)

    # 7. every log category must have at least one instance on disk
    categories = {
        "run": any((REPO / "projects/Diff_Via_Sim/runs").glob("*/manifest.json")),
        "round report": any(DOCS.glob("ROUND_*_REPORT.md")),
        "attempt": (DOCS / "PARAM_ATTEMPT_LOG.md").exists(),
        "intervention": (DOCS / "MANUAL_INTERVENTION_LOG.md").exists(),
        "decision": "| D-" in (DOCS / "LOG_CONVENTIONS.md").read_text(encoding="utf-8"),
        "environment": (REPO / "projects/dsp_cpwg_baseline/runs/env_snapshot.json").exists(),
    }
    empty = [k for k, v in categories.items() if not v]
    check("log categories instantiated", not empty, f"missing instances: {empty}")

    failed = [c for c in checks if not c["ok"] and not c["warn_only"]]
    payload = {"schema_version": "0.1.0", "kind": "log_conventions",
               "generated_at": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
               "checked": len(checks), "failed": len(failed),
               "verdict": "PASS" if not failed else "FAIL",
               "warnings": [c["detail"] for c in checks if c["warn_only"]],
               "results": checks}
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"verdict": payload["verdict"], "failed": len(failed),
                      "warnings": payload["warnings"]}, ensure_ascii=False, indent=2))
    for c in checks:
        if not c["ok"]:
            print(f"  {'WARN' if c['warn_only'] else 'FAIL'} {c['check']}: {c['detail']}")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
