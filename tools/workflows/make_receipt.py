#!/usr/bin/env python3
"""W6: build a receipt for one candidate from its evidence files.

The receipt is the acceptance artefact: it proves that a conclusion has a run
record, an S-parameter file, a score, matching convergence settings and a named
reviewer — or it fails and says which piece is missing.

Usage:
    python tools/workflows/make_receipt.py --candidate diff_67g_w8p5 \
        --run projects/dsp_cpwg_baseline/runs/diff_67g_w8p5.json \
        --s4p projects/dsp_cpwg_baseline/results/diff_67g_w8p5.s4p \
        --score projects/dsp_cpwg_baseline/results/diff_67g_w8p5_score.json \
        --reviewer "cross-check:agent-2"
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
OUT_DIR = REPO / "projects/dsp_cpwg_baseline/receipts"
MIN_SOLVE_S = 30.0
MAX_DELTA_S = 0.005


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidate", required=True)
    ap.add_argument("--run", type=Path, required=True)
    ap.add_argument("--s4p", type=Path, required=True)
    ap.add_argument("--score", type=Path, required=True)
    ap.add_argument("--reviewer", default="unassigned")
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args(argv)

    checks: list[dict] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"check": name, "ok": bool(ok), "detail": str(detail)[:200]})

    run = score = {}
    check("run exists", args.run.exists(), str(args.run))
    if args.run.exists():
        run = json.loads(args.run.read_text(encoding="utf-8"))
        check("run solved", run.get("status") == "solved", run.get("status"))
        check("solve long enough", (run.get("solve_s") or 0) >= MIN_SOLVE_S, f"{run.get('solve_s')} s")
        delta = run.get("delta_s")
        check("convergence set", delta is not None, f"delta_s={delta}")
        check("convergence <= 0.005", (delta is not None) and float(delta) <= MAX_DELTA_S, f"delta_s={delta}")
        ports = run.get("port_list") or []
        expected = 4 if run.get("mode", "diff") == "diff" else 2
        check("port count", len(ports) == expected, f"{len(ports)} ports (expect {expected})")

    check("s4p exists", args.s4p.exists(), str(args.s4p))
    if args.s4p.exists():
        check("s4p non-trivial", args.s4p.stat().st_size > 1000, f"{args.s4p.stat().st_size} B")

    check("score exists", args.score.exists(), str(args.score))
    if args.score.exists():
        score = json.loads(args.score.read_text(encoding="utf-8"))
        check("score verdict present", score.get("verdict") in ("PASS", "FAIL"), score.get("verdict"))
        metrics = score.get("metrics") or {}
        check("zdiff measured", (metrics.get("zdiff_mean_ohm") or 0) > 1, metrics.get("zdiff_mean_ohm"))
        check("score matches s4p", str(score.get("s4p", "")) .replace("\\", "/")
              .endswith(args.s4p.name), score.get("s4p"))

    check("reviewer named", args.reviewer not in ("", "unassigned"), args.reviewer)

    failed = [c for c in checks if not c["ok"]]
    verdict = "PASS" if not failed else "FAIL"
    receipt = {
        "schema_version": "0.1.0",
        "kind": "receipt",
        "candidate": args.candidate,
        "verdict": verdict,
        "reviewer": args.reviewer,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "checks": checks,
        "failed": [c["check"] for c in failed],
        "metrics": score.get("metrics"),
        "gates": score.get("gates"),
        "score_verdict": score.get("verdict"),
        "geometry": run.get("geometry_mil"),
        "solve_s": run.get("solve_s"),
        "delta_s": run.get("delta_s"),
        "sha256": {str(p.resolve().relative_to(REPO.resolve())): sha256(p)
                   for p in (args.run, args.s4p, args.score) if p.exists()},
    }
    out = args.out or (OUT_DIR / f"{args.candidate}.receipt.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")

    for c in checks:
        print(f"{'OK  ' if c['ok'] else 'FAIL'}  {c['check']:22} {c['detail']}")
    print(f"verdict: {verdict}  -> {out}")
    return 0 if verdict == "PASS" else 4


if __name__ == "__main__":
    raise SystemExit(main())
