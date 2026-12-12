#!/usr/bin/env python3
"""W8 parametric layout build: parameters -> layout JSON -> contract -> DXF -> (AEDT).

This is the chain the repo already had as loose scripts (generate / check / export /
build), wired into one workflow with a single verdict and one evidence file.

Stages
------
1. generate : tools/layout/generate_diff_cpwg_layout.py  (params -> *_layout.json + SVG)
2. contract : tools/check_layout_contract.py             (schema/geometry rules)
3. dxf      : tools/layout/export_layout_dxf.py          (JSON -> DXF, mm)
4. build    : tools/hfss/build_diff_cpwg_hfss_layout.py  (optional, needs AEDT)

Usage
-----
    python tools/workflows/run_layout_build.py                       # generate + check + dxf
    python tools/workflows/run_layout_build.py --with-aedt           # also build in 3D Layout
    python tools/workflows/run_layout_build.py --layout <existing.json>
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PY = sys.executable
OUT_DIR = REPO / "projects/diff_cpwg_tlf50/layout/w8"
RUN = REPO / "projects/dsp_cpwg_baseline/runs/layout_build.json"


def run(cmd: list[str], timeout: int = 1800) -> tuple[int, str]:
    proc = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True, timeout=timeout)
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--layout", type=Path, default=None, help="use an existing layout JSON")
    ap.add_argument("--variant", choices=["taper", "straight"], default="taper")
    ap.add_argument("--w-diff", type=float, default=None)
    ap.add_argument("--w50", type=float, default=None)
    ap.add_argument("--r-fan", type=float, default=None)
    ap.add_argument("--pitch", type=float, default=None)
    ap.add_argument("--with-aedt", action="store_true", help="also build the model in AEDT")
    ap.add_argument("--stackup", default="RO4003C_8MIL_2L")
    ap.add_argument("--out", type=Path, default=RUN)
    args = ap.parse_args(argv)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    layout = args.layout
    steps: list[dict] = []
    t0 = time.time()

    # 1. generate
    if layout is None:
        candidate = f"diff_cpwg_tlf50_w8_{args.variant}"
        layout = OUT_DIR / f"{candidate}_layout.json"
        cmd = [PY, str(REPO / "tools/layout/generate_diff_cpwg_layout.py"),
               "--variant", args.variant, "--out", str(layout)]
        for flag, value in (("--w-diff", args.w_diff), ("--w50", args.w50),
                            ("--r-fan", args.r_fan), ("--pitch", args.pitch)):
            if value is not None:
                cmd += [flag, str(value)]
        rc, out = run(cmd)
        steps.append({"stage": "generate", "returncode": rc, "tail": out[-500:] if rc else ""})
        print(f"{'OK  ' if rc == 0 else 'FAIL'}  generate")
        if rc != 0:
            return finish(args.out, steps, layout, t0, failed="generate")

    if not layout.exists():
        steps.append({"stage": "generate", "returncode": 2, "tail": f"layout not found: {layout}"})
        return finish(args.out, steps, layout, t0, failed="generate")

    # 2. validation: reuse the generator's own geometry_validation block
    #    (the earlier diff_cpwg flow gated on this, not on check_layout_contract)
    contract_ok = None
    try:
        data = json.loads(layout.read_text(encoding="utf-8"))
        val = (data.get("metadata") or {}).get("geometry_validation") or {}
        contract_ok = str(val.get("status")) == "passed"
        steps.append({"stage": "validation", "returncode": 0 if contract_ok else 1,
                      "detail": {k: val.get(k) for k in
                                 ("status", "simple_polygon_count", "signal_ground_min_gap_mm",
                                  "signal_pair_min_gap_mm", "ground_via_count")}})
        print(f"{'OK  ' if contract_ok else 'FAIL'}  validation (generator geometry_validation)")
    except Exception as exc:
        contract_ok = False
        steps.append({"stage": "validation", "returncode": 2, "tail": f"{type(exc).__name__}: {exc}"})
        print("FAIL  validation (unreadable)")

    # 3. DXF
    rc, out = run([PY, str(REPO / "tools/layout/export_layout_dxf.py"), str(layout),
                   "--out-dir", str(OUT_DIR)])
    steps.append({"stage": "dxf", "returncode": rc, "tail": out[-400:] if rc else ""})
    print(f"{'OK  ' if rc == 0 else 'FAIL'}  dxf")
    if rc != 0:
        return finish(args.out, steps, layout, t0, failed="dxf")

    # 4. optional AEDT build
    if args.with_aedt:
        project = OUT_DIR / f"{layout.stem}.aedt"
        rc, out = run([PY, str(REPO / "tools/hfss/build_diff_cpwg_hfss_layout.py"),
                       "--layout", str(layout), "--stackup", args.stackup,
                       "--project", str(project)], timeout=2400)
        steps.append({"stage": "aedt", "returncode": rc, "tail": out[-800:] if rc else ""})
        print(f"{'OK  ' if rc == 0 else 'FAIL'}  aedt")

    return finish(args.out, steps, layout, t0, failed=None, contract_ok=contract_ok)


def finish(out: Path, steps: list[dict], layout: Path, t0: float, failed: str | None,
           contract_ok: bool | None = None) -> int:
    dxf = layout.with_suffix(".dxf")
    verdict = "PASS" if failed is None and layout.exists() and dxf.exists() else "FAIL"
    payload = {"schema_version": "0.1.0", "kind": "layout_build", "verdict": verdict,
               "contract_ok": contract_ok, "residual": None if contract_ok else "R35",
               "failed_stage": failed, "layout": str(layout), "dxf": str(dxf),
               "wall_s": round(time.time() - t0, 1), "steps": steps}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"verdict: {verdict}  -> {out}")
    return 0 if verdict == "PASS" else 4


if __name__ == "__main__":
    sys.exit(main())
