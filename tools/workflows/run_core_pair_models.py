#!/usr/bin/env python3
"""Build parametric models for the board's core differential pairs.

Selection (documented, not hand-picked):
  * single copper layer (no layer change through vias),
  * pitch in 14..22 mil and width in 6..11 mil (the board's routed catalogue),
  * |length mismatch| <= 0.5 mm,
  * length >= 15 mm (short fan-out stubs are not "core" lines),
  * sorted by length, take --top N.

For each selected pair: generate a layout JSON (straight, coplanar grounds,
optional via fence), a DXF and an SVG; write one evidence file with the verdict.

Usage:
    python tools/workflows/run_core_pair_models.py --top 6
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PY = sys.executable
EV = REPO / "projects/dsp_cpwg_baseline/evidence"
OUT_DIR = REPO / "projects/dsp_cpwg_baseline/layout/core_pairs"
RUN = REPO / "projects/dsp_cpwg_baseline/runs/core_pair_models.json"


def select(pairs: list[dict], top: int, net_pattern: str | None = None) -> list[dict]:
    import re
    rx = re.compile(net_pattern) if net_pattern else None
    ok = []
    for p in pairs:
        layers = [l for l in (p.get("layers") or []) if l in ("TOP", "L4_ART")]
        width = (p.get("width_mil") or {}).get("p")
        pitch = p.get("pitch_mil")
        length = p.get("length_p_mm")
        mismatch = p.get("length_mismatch_mm")
        if not layers or width is None or pitch is None or length is None:
            continue
        if rx is not None:
            names = ' '.join(str(x) for x in (p.get("p_net"), p.get("n_net")))
            if not rx.search(names):
                continue
        if rx is None and (not (14.0 <= pitch <= 22.0) or not (6.0 <= width <= 11.0)):
            continue
        if rx is None and (mismatch is None or abs(mismatch) > 0.5):
            continue
        if length < 15.0:
            continue
        ok.append({"pair_id": p["pair_id"], "layer": layers[0], "layers": layers,
                   "layer_change": len(layers) > 1, "width_mil": width,
                   "pitch_mil": pitch, "gap_mil": round(pitch - width, 3),
                   "length_mm": round(length, 2), "mismatch_mm": mismatch,
                   "vias": p.get("vias")})
    def prio(r):
        pid = r["pair_id"]
        fam = 0 if pid.startswith("D1_TX") else (1 if pid.startswith("D1_RX") else
              (2 if pid.startswith("CL") else 3))
        return (fam, -r["length_mm"])
    ok.sort(key=prio)
    return ok[:top]


def run(cmd: list[str]) -> tuple[int, str]:
    proc = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True, timeout=900)
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--params", type=Path, default=EV / "diff_pairs_params.json")
    ap.add_argument("--top", type=int, default=6)
    ap.add_argument("--net-pattern", default=None,
                    help="select pairs whose net matches this regex, e.g. D1_TX\\d+_IN")
    ap.add_argument("--ref-layer", default="L2_GND")
    ap.add_argument("--via-fence", action="store_true")
    ap.add_argument("--out", type=Path, default=RUN)
    args = ap.parse_args(argv)

    data = json.loads(args.params.read_text(encoding="utf-8"))
    core = select(data.get("pairs") or [], args.top, args.net_pattern)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    built = []
    for pair in core:
        name = pair["pair_id"].replace("/", "_")
        layout = OUT_DIR / f"{name}_param_layout.json"
        rc, out = run([PY, str(REPO / "tools/layout/generate_board_diff_layout.py"),
                       "--name", name,
                       "--w-mm", str(round(pair["width_mil"] * 0.0254, 4)),
                       "--gap-mm", str(round(pair["gap_mil"] * 0.0254, 4)),
                       "--length-mm", str(pair["length_mm"]),
                       "--layer", pair["layer"], "--ref-layer", args.ref_layer,
                       "--out", str(layout)] + (["--via-fence"] if args.via_fence else []))
        if rc != 0:
            built.append({**pair, "status": "FAIL", "tail": out[-300:]})
            continue
        rc_dxf, out_dxf = run([PY, str(REPO / "tools/layout/export_layout_dxf.py"),
                               str(layout), "--out-dir", str(OUT_DIR)])
        rc_svg, out_svg = run([PY, str(REPO / "tools/layout/render_layout_svg.py"),
                               "--layout", str(layout),
                               "--out", str(OUT_DIR / f"{name}_param.svg")])
        con_json = OUT_DIR / f"{name}_constraints.json"
        rc_con, out_con = run([PY, str(REPO / "tools/layout/check_layout_constraints.py"),
                               "--layout", str(layout), "--json-out", str(con_json)])
        try:
            con = json.loads(con_json.read_text(encoding="utf-8"))
        except Exception:
            con = {"verdict": "FAIL", "violations": [{"rule": "R0", "detail": "checker not run"}]}
        val = (json.loads(layout.read_text(encoding="utf-8")).get("metadata") or {}).get("geometry_validation") or {}
        ok_all = (rc_dxf == 0 and rc_svg == 0 and con.get("verdict") == "PASS")
        built.append({**pair, "status": "ok" if ok_all else "PARTIAL",
                      "constraints": con.get("verdict"),
                      "violations": len(con.get("violations") or []),
                      "layout": str(layout.relative_to(REPO)),
                      "dxf": str(layout.with_suffix(".dxf").relative_to(REPO)),
                      "svg": str((OUT_DIR / f"{name}_param.svg").relative_to(REPO)),
                      "validation": val.get("status")})

    ok = [b for b in built if b.get("status") == "ok" and b.get("validation") == "passed"]
    payload = {"schema_version": "0.1.0", "kind": "core_pair_models",
               "verdict": "PASS" if ok and len(ok) == len(built) else "FAIL",
               "selection_rule": "single layer; pitch 14-22 mil; width 6-11 mil; "
                                 "|mismatch|<=0.5 mm; length>=15 mm; top N by length",
               "selected": len(core), "built": built}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    for b in built:
        print(f"{b['status']:7} {b['pair_id']:14} {b['layer']:7} w={b['width_mil']:5} "
              f"gap={b['gap_mil']:6} L={b['length_mm']:6} mm")
    print(f"verdict: {payload['verdict']}  ({len(ok)}/{len(built)}) -> {args.out}")
    return 0 if payload["verdict"] == "PASS" else 4


if __name__ == "__main__":
    raise SystemExit(main())
