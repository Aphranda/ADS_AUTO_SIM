"""Audit the parametric differential-via channel geometry without AEDT.

Usage::

    python tools/hfss/audit_diff_via_channel.py \
        --spec projects/Diff_Via_Sim/model/diff_via_channel_spec.json \
        --out projects/Diff_Via_Sim/model/diff_via_channel_audit.json

Exit code is 0 when every non-warning check passes, 1 otherwise.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from simads.hfss.via_channel import Spec, build_design, summary


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--spec", required=True, type=Path)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    spec = Spec.load(args.spec)
    design = build_design(spec)
    payload = summary(design)

    failed = [f for f in design.findings if not f["ok"]]
    payload["status"] = "pass" if not failed else "fail"

    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    if not args.quiet:
        line = payload["line"]
        via = payload["via"]
        print(f"board : {payload['board']['thickness_mm']:.5f} mm thick, "
              f"{payload['board']['length_mm']:.1f} x {payload['board']['width_mm']:.1f} mm, "
              f"{len(payload['board']['layers'])} layers")
        print(f"line  : w={line['trace_w_mm']:.4f} mm gap={line['trace_gap_mm']:.4f} mm "
              f"pitch={line['pitch_mm']:.4f} mm, analytic Zdiff={line['z_diff_estimate_ohm']:.2f} ohm "
              f"(target {line['target_diff_ohm']:.1f})")
        print(f"via   : drill r={via['drill_r_mm']:.4f} pad r={via['pad_r_mm']:.4f} "
              f"anti r={via['anti_r_mm']:.4f} mm")
        print(f"counts: {payload['counts']}")
        print("--- findings ---")
        for f in design.findings:
            print(f"[{'ok  ' if f['ok'] else 'FAIL'}] {f['check']:<38} ({f['severity']:<7}) {f['detail']}")
        print(f"--- status: {payload['status']} ({len(failed)} failed) ---")

    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
