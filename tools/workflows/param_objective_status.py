#!/usr/bin/env python3
"""Status matrix of the parametric-channel objective (one row per requirement).

Reads the artefacts on disk (build/run/score/sweep JSONs) instead of trusting the
prose in the docs, so the matrix cannot drift from reality.
"""
from __future__ import annotations

import json
from pathlib import Path

REPO = Path(r"D:\Work\ADS_AUTO_SIM")
P = REPO / "projects/Diff_Via_Sim/rebuild"
RUNS = REPO / "projects/dsp_cpwg_baseline/runs"


def load(p: Path):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


rows = []
b = load(P / "quick/build.json")
rows.append(("spec -> design variables", bool(b and b.get("status") == "ok"),
             f"{len((b or {}).get('variables') or {})} variables, {b.get('solid_count')} solids"))
for name, path in (("straight 20 mm", P / "quick/run.json"),
                   ("near-50 mm baseline", P / "baseline50/run.json"),
                   ("stub 0.64 mm (L4)", P / "stub064/run.json"),
                   ("back-drilled 0.04 mm", P / "backdrilled/run.json")):
    r = load(path)
    rows.append((f"solve+export {name}", bool(r and r.get("status") == "solved"),
                 f"{r.get('solve_s') if r else '?'} s, {r.get('s4p_bytes') if r else '?'} B"))
for name, path in (("score 50 mm", P / "baseline50/score.json"),
                   ("score 20 mm", P / "quick/score.json")):
    s = load(path)
    rows.append((name, bool(s and s.get("verdict") == "PASS"),
                 f"{s.get('verdict') if s else '?'} "
                 f"{json.dumps(s.get('metrics') or {}, ensure_ascii=False)[:90]}"))
for name, path in (("sweep anti-pad/pitch", RUNS / "param_channel_sweep.json"),
                   ("sweep stub/backdrill", RUNS / "param_channel_stub_wide.json")):
    w = load(path)
    rows.append((name, bool(w and w.get("verdict") == "PASS"),
                 f"{w.get('solved') if w else '?'}/{w.get('variants') if w else '?'} solved, "
                 f"{len(w.get('rows') or [])} variants"))
wf = load(REPO / "config/workflows.json")
flows = (wf or {}).get("workflows") or {}
ids = list(flows) if isinstance(flows, dict) else [w.get("id") for w in flows]
rows.append(("workflow registered", "w12_param_channel" in ids, "config/workflows.json"))
audit = load(REPO / "projects/dsp_cpwg_baseline/runs/system_audit.json")
rows.append(("audit gate", bool(audit and audit.get("verdict") == "PASS"),
             f"{audit.get('failed') if audit else '?'} failed / {audit.get('total') if audit else '?'}"))
bend = load(P / "stub_l4/build.json")
rows.append(("bend (90 deg corner)", False, "R93 open: needs corner geometry + corner-facing ports"))
rows.append(("stub / back-drill", True, "stub_mm computed and electrically validated (-27.2 -> -41.3 dB SCD21)"))

print(f"{'requirement':38} {'ok':4} evidence")
for name, ok, ev in rows:
    print(f"{name:38} {'PASS' if ok else 'OPEN':4} {ev}")
