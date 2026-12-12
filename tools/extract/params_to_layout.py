#!/usr/bin/env python3
"""Convert the EDB differential-pair table into the repo's parameterized layout schema.

The repo's 3D Layout extractor (`tools/hfss/extract_hfss3dlayout_parameterized_layout.py`)
cannot read primitive geometry on AEDT 2026.1 (gRPC API limitation, see ROUND_13),
so the EDB table is the working source. This converter emits the same top-level
shape (project/design/layers/objects/api_limits) so downstream consumers do not
need to care where the numbers came from.

Usage:
    python tools/extract/params_to_layout.py \
        --params evidence/diff_pairs_params.json \
        --out evidence/board_param_layout.json
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--params", type=Path,
                    default=REPO / "projects/dsp_cpwg_baseline/evidence/diff_pairs_params.json")
    ap.add_argument("--source", default=r"D:\Work\DSP\Data\800G_87803_1291434\800G_87803_1291434-24.1.aedb")
    ap.add_argument("--out", type=Path,
                    default=REPO / "projects/dsp_cpwg_baseline/evidence/board_param_layout.json")
    args = ap.parse_args(argv)

    data = json.loads(args.params.read_text(encoding="utf-8"))
    pairs = data.get("pairs") or []

    objects = []
    for p in pairs:
        if p.get("status") != "ok":
            continue
        layers = p.get("layers") or []
        width = (p.get("width_mil") or {}).get("p")
        pitch = p.get("pitch_mil")
        objects.append({
            "name": p["pair_id"],
            "kind": "differential_pair",
            "layer": layers[0] if layers else None,
            "layers": layers,
            "nets": {"positive": p.get("p_net"), "negative": p.get("n_net")},
            "width_mil": width,
            "pitch_mil": pitch,
            "edge_gap_mil": (round(pitch - width, 2) if (pitch and width) else None),
            "length_mm": {"positive": p.get("length_p_mm"), "negative": p.get("length_n_mm"),
                          "mismatch": p.get("length_mismatch_mm")},
            "vias": p.get("vias"),
            "segments": p.get("segments"),
        })

    payload = {
        "project": "DSP",
        "design": "DSP",
        "schema_version": "0.1.0",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "source": {"kind": "edb", "path": args.source, "params": str(args.params)},
        "api_contract": "simads.layout.param.v1",
        "model_units": "mil",
        "layers_requested": sorted({o["layer"] for o in objects if o["layer"]}),
        "objects": objects,
        "api_limits": [
            "Geometry came from pyedb primitives (length/width/centre-line), not from the "
            "3D Layout gRPC extractor, which exposes no primitive geometry on AEDT 2026.1.",
            "edge_gap_mil is derived as pitch - width; it assumes symmetric parallel routing.",
        ],
        "distilled": {
            "pair_count": len(objects),
            "layers": sorted({o["layer"] for o in objects if o["layer"]}),
        },
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {args.out} ({len(objects)} pairs)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
