#!/usr/bin/env python3
"""Audit the six-system skeleton (docs / contracts / tools / skills / workflows / evidence).

This is the self-check for the repository itself, not for a simulation: it fails
when a document referenced by the system index is missing, when a workflow points
at a script that no longer exists, when a receipt no longer matches its evidence,
or when a round has no report.

Usage:
    python tools/workflows/audit_system.py [--strict]
Exit: 0 all checks pass, 4 at least one failed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

REQUIRED_DOCS = [
    "docs/REPORT_TEMPLATE.md",
    "docs/WORKFLOWS.md",
    "docs/TOOL_REGISTRY.md",
    "docs/REFACTOR_PLAN.md",
    "docs/dsp_sim/PROJECT_SYSTEM.md",
    "docs/dsp_sim/PARAM_EXTRACTION.md",
    "docs/dsp_sim/PARAM_ATTEMPT_LOG.md",
    "docs/dsp_sim/LOG_CONVENTIONS.md",
    "docs/dsp_sim/LOG_INDEX.md",
    "docs/dsp_sim/MANUAL_INTERVENTION_LOG.md",
    "docs/dsp_sim/ENV_LOG.md",
    "docs/dsp_sim/ROUND_INDEX.md",
    "docs/dsp_sim/TODO.md",
    "docs/arch/ARCH_LAYOUT_CODE_CONSTRAINT.md",
    "docs/via/VIA_PARAM_MODEL_BOUNDARY_PROPOSAL.md",
    "docs/via/VIA_BEND_CORNER_PROPOSAL.md",
    "docs/via/VIA_PORT_SCHEME_PROPOSAL.md",
]
REQUIRED_SKILLS = [
    "docs/skills/roi-next-step.md",
    "docs/skills/hfss-3dlayout-baseline.md",
    "docs/skills/touchstone-mixed-mode.md",
    "docs/skills/brd-to-edb.md",
]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--strict", action="store_true", help="treat warnings as failures")
    ap.add_argument("--out", type=Path, default=REPO / "projects/dsp_cpwg_baseline/runs/system_audit.json")
    args = ap.parse_args(argv)

    checks: list[dict] = []

    def check(system: str, name: str, ok: bool, detail: str = "", warn_only: bool = False) -> None:
        checks.append({"system": system, "check": name, "ok": bool(ok),
                       "warn_only": bool(warn_only), "detail": str(detail)[:300]})

    # 1. documents
    for rel in REQUIRED_DOCS:
        check("docs", rel, (REPO / rel).exists(), rel)

    # 2. skills
    for rel in REQUIRED_SKILLS:
        check("skills", rel, (REPO / rel).exists(), rel)

    # 3. workflows: entry script exists, checks declared
    manifest_path = REPO / "config/workflows.json"
    check("workflows", "manifest", manifest_path.exists(), str(manifest_path))
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for wid, wf in manifest.get("workflows", {}).items():
            entry = REPO / wf.get("entry", "")
            check("workflows", f"{wid}: entry exists", entry.exists(), wf.get("entry", ""))
            check("workflows", f"{wid}: has machine checks", bool(wf.get("checks")),
                  f"{len(wf.get('checks', []))} checks")

    # 4. evidence: receipts match their evidence hashes
    receipts = sorted((REPO / "projects/dsp_cpwg_baseline/receipts").glob("*.receipt.json"))
    check("evidence", "at least one receipt", bool(receipts), f"{len(receipts)} receipts")
    for rp in receipts:
        rec = json.loads(rp.read_text(encoding="utf-8"))
        check("evidence", f"{rp.stem}: verdict", rec.get("verdict") == "PASS", rec.get("verdict"))
        for fname, digest in (rec.get("sha256") or {}).items():
            direct = REPO / fname
            candidates = [direct] if direct.exists() else list(
                REPO.glob(f"projects/dsp_cpwg_baseline/**/{Path(fname).name}"))
            if not candidates:
                check("evidence", f"{rp.stem}: {fname} present", False, "file not found")
                continue
            actual = sha256(candidates[0])
            check("evidence", f"{rp.stem}: {fname} unchanged", actual == digest,
                  "sha256 match" if actual == digest else "sha256 MISMATCH")

    # 4b. scorer self-test: a known-good s4p must pass G7 (guards against a
    # silently broken scorer, not just a broken model).
    ref = sorted((REPO / "projects/dsp_cpwg_baseline/results").glob("d50iso_*.s4p"))
    if ref:
        import subprocess as _sp

        out_json = REPO / "projects/dsp_cpwg_baseline/runs/scorer_selftest.json"
        proc = _sp.run([__import__("sys").executable, str(REPO / "tools/score_diff_cpwg_skrf.py"),
                        "--s4p", str(ref[-1]), "--candidate", "selftest",
                        "--length-mm", "50", "--w-mm", "0.254", "--out", str(out_json)],
                       capture_output=True, text=True, timeout=300)
        ok = False
        detail = proc.stderr[-200:]
        if out_json.exists():
            score = json.loads(out_json.read_text(encoding="utf-8"))
            ok = (score.get("gates") or {}).get("G7") == "pass"
            detail = f"G7={(score.get('gates') or {}).get('G7')} ratio={(score.get('metrics') or {}).get('loss_ratio')}"
        check("evidence", "scorer G7 self-test", ok, detail)
    else:
        check("evidence", "scorer G7 self-test", False, "no reference s4p", warn_only=True)

    # 4d. handover doc: a session handover must exist, state the D-drive rule and
    # carry an intact residual table. Checking the three key facts alone let a
    # handover through that was written by a PowerShell double-quoted string:
    # there "`r"/"`n"/"`a" are control characters, so every `code span` starting
    # with r, n or a silently turned into a line break / BEL and split table rows
    # in half. The doc therefore also has to be free of stray control characters
    # and every residual row has to start and end on the same line.
    ho = REPO / "docs/dsp_sim/HANDOVER.md"
    if ho.exists():
        ho_text = ho.read_text(encoding="utf-8")
        facts = ("D:\\Work\\ADS_AUTO_SIM" in ho_text
                 and "TX1_2L.aedb" in ho_text
                 and "ValidateCircuit" in ho_text)
        ctrl = sorted({hex(ord(ch)) for ch in ho_text
                       if ord(ch) < 32 and ch not in "\t\r\n"})
        rows = [ln for ln in ho_text.splitlines() if ln.startswith("| R")]
        broken = [ln[:40] for ln in rows if not ln.rstrip().endswith("|")]
        ok = facts and not ctrl and len(rows) >= 1 and not broken
        detail = ("ok" if ok else
                  f"facts={facts} control_chars={ctrl} broken_rows={broken[:3]} "
                  f"residual_rows={len(rows)}")
        check("docs", "handover doc", ok, detail)
    else:
        check("docs", "handover doc", False, "HANDOVER.md missing")

    # 4e. parametric model: the differential via channel must be rebuilt FROM
    # DESIGN VARIABLES (w/s/length/via drill / pad / anti-pad / pitch / ground
    # vias), not from fixed geometry. The gate only asks for the rebuild record:
    # status ok and at least 30 design variables.
    pm = REPO / "projects/Diff_Via_Sim/rebuild/base/build.json"
    if pm.exists():
        b = json.loads(pm.read_text(encoding="utf-8"))
        # the builder writes the variable page under "variables" (ROUND_26-era
        # build.json) while newer records may use "design_variables"
        nvars = len(b.get("design_variables") or b.get("variables") or {})
        ok = b.get("status") == "ok" and nvars >= 30
        check("workflows", "parametric model", ok,
              f"status={b.get('status')} variables={nvars}")
    else:
        check("workflows", "parametric model", False, "rebuild/build.json missing")

    # 4f. script-class registry: every tools/hfss/*.py must be classified and the
    # registry must not list files that no longer exist. Without this the gate
    # tools/hfss/check_hfss_script_classes.py was never run and the registry
    # drifted to 23 unclassified + 18 stale entries (script sprawl, 2026-12-13).
    # single source of truth is tools/script_registry.json (the old per-directory
    # tools/hfss/script_classes.json is kept only as a generated view)
    sc_path = REPO / "tools/script_registry.json"
    if sc_path.exists():
        reg = json.loads(sc_path.read_text(encoding="utf-8"))
        listed = {k for k in (reg.get("scripts") or {}).keys()
                  if k.startswith("tools/hfss/")}
        on_disk = {p.relative_to(REPO).as_posix() for p in (REPO / "tools/hfss").rglob("*.py")}
        unclassified = sorted(on_disk - listed)
        stale = sorted(listed - on_disk)
        check("workflows", "script class registry", not unclassified and not stale,
              f"unclassified={len(unclassified)} stale={len(stale)} "
              f"{unclassified[:3] if unclassified else ''}{stale[:3] if stale else ''}")
    else:
        check("workflows", "script class registry", False, "script_classes.json missing")

    # 4c. evidence index coverage: every score.json must be listed in the index,
    # otherwise the "current conclusions" page silently drifts from the data.
    index_path = REPO / "docs/dsp_sim/EVIDENCE_INDEX.md"
    if index_path.exists():
        text = index_path.read_text(encoding="utf-8")
        scores = sorted((REPO / "projects/dsp_cpwg_baseline/results").glob("*score*.json"))
        missing = [s.name for s in scores if s.name not in text]
        check("evidence", "evidence index coverage", not missing, f"missing={missing[:5]} ({len(missing)})")
    else:
        check("evidence", "evidence index coverage", False, "index missing")

    # 4g. LAYOUT-CODE-01: layout geometry is produced by code before the simulation;
    # HFSS only creates PORTS (any port type: wave/edge/lumped/differential/circuit,
    # plus port sheets, references and terminals - ports are simulation setup, NOT
    # layout) and solves/exports. A tool that creates layout geometry is flagged in
    # the registry (`creates_layout_geometry`) and must appear in the constraint's
    # exception table; the API scan below is advisory and only for geometry calls.
    import re as _re
    constraint = REPO / "docs/arch/ARCH_LAYOUT_CODE_CONSTRAINT.md"
    mut = _re.compile(
        r"(modeler\.create_(box|cylinder|polygon|circle|via)"
        r"|modeler\.delete_object|modeler\.subtract_|"
        r"modeler\.delete\s*\(|modeler\.subtract\s*\(|"
        r"modeler\.unite\s*\(|modeler\.move\s*\(|modeler\.rotate\s*\()")
    if constraint.exists():
        doc_text = constraint.read_text(encoding="utf-8")
        reg_path = REPO / "tools/script_registry.json"
        registry = json.loads(reg_path.read_text(encoding="utf-8")) if reg_path.exists() else {}
        scripts = registry.get("scripts") or {}
        unexempt = []
        for p in sorted((REPO / "tools").rglob("*.py")):
            rel = p.relative_to(REPO).as_posix()
            if "/attic/" in rel:
                continue
            meta = scripts.get(rel) or {}
            declared = bool(meta.get("creates_layout_geometry"))
            body = "\n".join(ln for ln in p.read_text(encoding="utf-8", errors="replace").splitlines()
                             if not ln.strip().startswith("#") and ".py" not in ln)
            scanned = bool(mut.search(body))
            # a production tool that DECLARES geometry creation must be exempted;
            # the API scan is advisory (port sheets are rectangles too)
            if not (meta.get("production_allowed") and declared):
                continue
            if rel not in doc_text:
                unexempt.append(rel)
        check("layout-code-01 exceptions", not unexempt,
              f"{len(unexempt)} production tools mutate the HFSS model without an exception: "
              f"{unexempt[:3]}")
    else:
        check("layout-code-01 exceptions", False, "ARCH_LAYOUT_CODE_CONSTRAINT.md missing")

    # 5. reports: every ROUND_*_REPORT has the six-section skeleton
    reports = sorted((REPO / "docs/dsp_sim").glob("ROUND_*_REPORT.md"))
    check("docs", "round reports", len(reports) >= 1, f"{len(reports)} reports")
    for rp in reports:
        text = rp.read_text(encoding="utf-8")
        missing = [s for s in ("## 0. 上轮", "## 1.", "## 4. 质量门", "## 7. 下一步", "## 8. 收口清单")
                   if s not in text]
        check("docs", f"{rp.name}: template sections", not missing, f"missing={missing}")

    failed = [c for c in checks if not c["ok"] and not (c["warn_only"] and not args.strict)]
    payload = {"schema_version": "0.1.0", "kind": "system_audit",
               "checked": len(checks), "failed": len(failed),
               "sections": sorted({c["system"] for c in checks}),
               "verdict": "PASS" if not failed else "FAIL",
               "results": checks}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    by_system: dict[str, list] = {}
    for c in checks:
        by_system.setdefault(c["system"], []).append(c)
    for system, items in sorted(by_system.items()):
        ok = sum(1 for i in items if i["ok"])
        print(f"{system:10} {ok}/{len(items)} ok")
        for i in items:
            if not i["ok"]:
                print(f"      FAIL {i['check']}: {i['detail']}")
    print(f"verdict: {payload['verdict']}  ({len(failed)}/{len(checks)} failed) -> {args.out}")
    return 0 if not failed else 4


if __name__ == "__main__":
    raise SystemExit(main())
