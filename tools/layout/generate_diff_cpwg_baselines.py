#!/usr/bin/env python3
"""Generate uniform-line simulation coupons using V7 transition dimensions."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from generate_diff_cpwg_layout import write_layout_svg


def build(source: dict, differential: bool, width_override: float | None = None) -> dict:
    metadata = source["metadata"]
    p = metadata["params"]
    length, half_board = p["l_diff"], p["board_w"] / 2
    width = width_override if width_override is not None else (p["w_diff"] if differential else p["w50"])
    pair_gap = p["s_diff"] if differential else None
    gap = p["g_diff"] if differential else p["g50"]
    drawn_gap = gap
    y = (width + pair_gap) / 2 if differential else 0.0
    ground_edge = y + width / 2 + drawn_gap
    topology = "differential" if differential else "single_ended"
    layout_id = f"{metadata['layout_id'].removesuffix('_taper')}_baseline_{topology}"
    bounds = {"x": -2.0, "y": -half_board, "w": length + 4, "h": 2 * half_board}
    shapes = [
        {"kind": "boundary", "layer": "EM_BOUNDARY", "name": "board_outline", **bounds},
        {"kind": "reference_ground_plane", "layer": "GND_L2", "name": "gnd_l2",
         "metadata": {"net": "GND"}, **bounds},
    ]

    def strip(name: str, low: float, high: float, net: str) -> None:
        shapes.append({"kind": "polygon", "layer": "cond", "name": name,
                       "points": [[0, low], [length, low], [length, high], [0, high]],
                       "metadata": {"net": net}})

    strip("gnd_top_p", ground_edge, half_board, "GND")
    strip("gnd_top_n", -half_board, -ground_edge, "GND")
    traces = [("p", y), ("n", -y)] if differential else [("se", 0.0)]
    for tag, center in traces:
        strip(f"trace_{tag}", center - width / 2, center + width / 2, f"SIG_{tag}")

    # Both rows terminate symmetrically and are staggered by half a pitch.
    pitch = p["via_pitch"]
    via_radius = p["via_pad_d"] / 2
    for row in range(2):
        via_y = y + width / 2 + gap + via_radius + p["via_edge_margin"] + row * p["via_row_spacing"]
        x0 = length / 2 - (int((length / 2 - via_radius) / pitch - row / 2) + row / 2) * pitch
        count = round((length - 2 * x0) / pitch) + 1
        for tag, sign in (("p", 1), ("n", -1)):
            path = f"outer_{tag}" + ("_row2" if row else "")
            for i in range(count):
                shapes.append({"kind": "via", "layer": "cond", "name": f"{path}_{i + 1}",
                               "x": round(x0 + i * pitch, 4), "y": round(sign * via_y, 4),
                               "diameter": p["via_d"], "pad_diameter": p["via_pad_d"],
                               "metadata": {"net": "GND", "fence_paths": [path]}})

    ports, pairs = [], []
    for end, x, edge, rotation in ((1, 0.0, 3, 180.0), (2, length, 1, 0.0)):
        names = [f"P{end}_T{i}" if differential else f"P{end}" for i in range(1, len(traces) + 1)]
        for name, (tag, center) in zip(names, traces):
            ports.append({"kind": "port", "layer": "cond", "name": name, "number": len(ports) + 1,
                          "x": x, "y": center, "width": width, "orientation_deg": rotation,
                          "reference": None, "metadata": {"hfss": {"type": "edge-gap",
                              "primitive": f"trace_{tag}", "edge": edge}}})
        if differential:
            pairs.append({"name": f"DIFF_P{end}", "common_name": f"COMMON_P{end}",
                          "positive": names[0], "negative": names[1],
                          "differential_reference_ohm": 100, "common_reference_ohm": 25})

    return {"units": "mm", "layout_id": layout_id, "shapes": shapes, "ports": ports,
            "metadata": {"layout_id": layout_id, "stackup_id": metadata["stackup_id"],
                         "source_layout_id": metadata["layout_id"],
                         "generator": "tools/layout/generate_diff_cpwg_baselines.py",
                         "intended_use": "electromagnetic_simulation", "topology": f"uniform_{topology}_cpwg",
                         "suppress_default_reference_ground_plane": True,
                         "hfss": {"differential_pairs": pairs}, "feature_parameters": {
                             "uniform_line": {"length_mm": length, "width_mm": width,
                                              "pair_gap_mm": pair_gap, "drawn_ground_gap_mm": drawn_gap},
                             "ground_via_fence": {"row_count": 2, "row_spacing_mm": p["via_row_spacing"],
                                                  "pitch_mm": pitch, "stagger_fraction": 0.5},
                         }}}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="Source V7 taper layout JSON")
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--diff-width-mm", type=float, default=None, help="Override differential trace width")
    parser.add_argument("--single-ended-width-mm", type=float, default=None, help="Override single-ended trace width")
    args = parser.parse_args()
    source = json.loads(args.source.read_text(encoding="utf-8"))
    args.out_dir.mkdir(parents=True, exist_ok=True)
    for differential, width in ((True, args.diff_width_mm), (False, args.single_ended_width_mm)):
        layout = build(source, differential, width)
        path = args.out_dir / f"{layout['layout_id']}_layout.json"
        path.write_text(json.dumps(layout, indent=2) + "\n", encoding="utf-8")
        write_layout_svg(layout, path.with_suffix(".svg"))
        print(path)


if __name__ == "__main__":
    main()
