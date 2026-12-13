#!/usr/bin/env python3
"""Extract 1:1 parametric descriptions of the DSP core differential lines.

Every routed differential net becomes a parameter record that can be redrawn
exactly:

    {"pair": "HTX1", "layer": "TOP", "width_mm": 0.2362, "gap_mm": 0.3,
     "positive": {"net": "HTX1+", "centerline": [[x, y], ...]},
     "negative": {"net": "HTX1-", "centerline": [[x, y], ...]},
     "references": ["L2_GND"]}

The centreline points come from the EDB path (``core.center_line``), the width
from ``core.width``, so a renderer that strokes the centreline with that width
reproduces the original copper 1:1. Scaling ``width_mm`` / ``gap_mm`` and
replaying the same centrelines is what makes the model parametric.

pyedb opens the ``.aedb`` read-only; AEDT is never started.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
_HERE = Path(__file__).resolve().parent

REFERENCE_MAP = {
    "TOP": ["L2_GND"],
    "BOTTOM": ["L7_GND"],
    "L4_ART": ["L3_GND", "L5_GND"],
    "L6_SIG": ["L5_GND", "L7_GND"],
}


def _helper(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


rp = _helper("rp", _HERE / "render_edb_core_pairs_svg.py")


def width_m(value: Any) -> float:
    """pyedb width ("9.3mil") or float metres -> millimetres."""
    if value is None:
        return 0.0
    if isinstance(value, (int, float)):
        return float(value) * 1e3
    text = str(value).strip().lower()
    num = "".join(ch for ch in text if ch.isdigit() or ch in ".-")
    try:
        v = float(num)
    except ValueError:
        return 0.0
    if text.endswith("mil"):
        return v * 0.0254
    if text.endswith("um"):
        return v * 1e-3
    if text.endswith("mm"):
        return v
    return v * 1e3


def polyline_length(points: list[list[float]]) -> float:
    return sum(math.dist(points[i], points[i + 1]) for i in range(len(points) - 1))


def min_gap(p: list[list[float]], n: list[list[float]]) -> float:
    best = float("inf")
    for a in p:
        for b in n:
            d = math.dist(a, b)
            if d < best:
                best = d
    return best


def extract(aedb: Path, pair_nets: dict[str, dict[str, str]]):
    """Collect the exact copper outline of every pair segment.

    Uses the same primitive walk that the renderers rely on (``points()`` outline)
    instead of ``core.center_line``: the outline is always available and redrawing
    it reproduces the original copper 1:1.
    """
    from ansys.aedt.core import Edb

    net_to_pair: dict[str, tuple[str, str]] = {}
    for pid, side in pair_nets.items():
        if side.get("positive"):
            net_to_pair[side["positive"]] = (pid, "P")
        if side.get("negative"):
            net_to_pair[side["negative"]] = (pid, "N")

    edb = Edb(str(aedb), version="2026.1", isreadonly=True)
    records: dict[str, dict[str, Any]] = {}
    frame = None
    try:
        for prim in edb.modeler.primitives:
            net = prim.net.name if getattr(prim, "net", None) else ""
            if net not in net_to_pair:
                continue
            layer = prim.layer.name if getattr(prim, "layer", None) else ""
            pid, side = net_to_pair[net]
            try:
                bb = prim.bbox
            except Exception:  # noqa: BLE001
                bb = None
            if bb:
                frame = bb if frame is None else [min(frame[0], bb[0]), min(frame[1], bb[1]),
                                                  max(frame[2], bb[2]), max(frame[3], bb[3])]
            outline = rp.path_outline(prim)
            if len(outline) < 3:
                continue
            pts = [[round(p[0] * 1e3, 6), round(p[1] * 1e3, 6)] for p in outline]
            w = width_m(getattr(prim.core, "width", None))
            rec = records.setdefault(pid, {"pair": pid, "layer": layer, "segments": []})
            rec["segments"].append({"net": net, "side": side, "width_mm": round(w, 6),
                                    "outline": pts,
                                    "bbox_mm": [round(v * 1e3, 6) for v in bb] if bb else None})
    finally:
        edb.close()
    return records, frame


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--aedb", type=Path, required=True)
    ap.add_argument("--params", type=Path, default=None)
    ap.add_argument("--from-phy", type=Path, default=None)
    ap.add_argument("--exclude-pairs", default="")
    ap.add_argument("--out-dir", type=Path, required=True)
    args = ap.parse_args(argv)

    if args.from_phy:
        pair_nets = rp.load_phy_nets(args.from_phy)
    elif args.params:
        pair_nets = rp.load_core_nets(args.params, None)
    else:
        raise SystemExit("either --from-phy or --params is required")
    for name in (n.strip() for n in args.exclude_pairs.split(",") if n.strip()):
        pair_nets.pop(name, None)

    records, frame = extract(args.aedb, pair_nets)
    print(f"extracted {len(records)} pair records (input pairs={len(pair_nets)})")
    by_layer: dict[str, list[dict[str, Any]]] = {}
    for rec in records.values():
        by_layer.setdefault(rec["layer"], []).append(rec)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    for layer, recs in sorted(by_layer.items()):
        if layer not in REFERENCE_MAP:
            print(f"skip {layer}: not a signal layer")
            continue
        for rec in recs:
            p_segs = [s for s in rec["segments"] if s["side"] == "P"]
            n_segs = [s for s in rec["segments"] if s["side"] == "N"]
            rec["width_mm"] = round(max((s["width_mm"] for s in rec["segments"]), default=0.0), 6)
            rec["gap_mm"] = round(min_gap(p_segs[0]["outline"], n_segs[0]["outline"]), 6) \
                if p_segs and n_segs else None
            # routed length approximated by the polygon perimeter / 2 of the P side
            rec["length_mm"] = round(sum(polyline_length(s["outline"] + [s["outline"][0]])
                                         for s in p_segs) / 2.0, 4)
            rec["references"] = REFERENCE_MAP[layer]
        total_len = round(sum(r["length_mm"] for r in recs), 3)
        payload = {
            "units": "mm",
            "kind": "reproducible_snapshot",
            "source": str(args.aedb),
            "reproduce": "stroke each segment outline with width_mm on the signal layer "
                         "to redraw the copper 1:1 (see render_lane_params_svg.py)",
            "widths_mm": sorted({r["width_mm"] for r in recs}),
            "layout_id": f"dsp_{layer.lower()}_lanes_param",
            "signal_layer": layer,
            "reference_layers": REFERENCE_MAP[layer],
            "board_bbox_mm": [round(v * 1e3, 3) for v in frame] if frame else None,
            "pairs": sorted(recs, key=lambda r: r["pair"]),
            "summary": {
                "pairs": len(recs),
                "segments": sum(len(r["segments"]) for r in recs),
                "total_length_mm": total_len,
                "widths_mm": sorted({r["width_mm"] for r in recs}),
            },
            "generator": "tools/layout/extract_lane_parameters.py",
            "reproduce": "stroke each centreline with width_mm on signal_layer to redraw 1:1",
        }
        path = args.out_dir / f"{payload['layout_id']}.json"
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"wrote {path}  pairs={len(recs)} segments={payload['summary']['segments']} "
              f"len={total_len} mm refs={REFERENCE_MAP[layer]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
