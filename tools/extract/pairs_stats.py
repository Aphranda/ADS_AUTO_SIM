#!/usr/bin/env python3
"""Per-layer statistics for the extracted differential pairs + impedance-table peek."""
from __future__ import annotations

import json
import statistics
from pathlib import Path

REPO = Path(r"D:\Work\ADS_AUTO_SIM")
PARAMS = REPO / "projects/dsp_cpwg_baseline/evidence/diff_pairs_params.json"
OUT = REPO / "projects/dsp_cpwg_baseline/evidence/diff_pairs_stats.json"
XLSX = Path(r"D:\Work\DSP\Data\800G_V21_差分阻抗匹配表.xlsx")


def pct(values, p):
    if not values:
        return None
    values = sorted(values)
    k = max(0, min(len(values) - 1, int(round((len(values) - 1) * p))))
    return values[k]


def main() -> int:
    data = json.loads(PARAMS.read_text(encoding="utf-8"))
    pairs = data["pairs"]

    # outliers: absurd pitch or absurd length mismatch
    clean, dropped = [], []
    for p in pairs:
        pitch = p.get("pitch_mil")
        mismatch = p.get("length_mismatch_mm")
        if pitch is not None and not (8.0 <= pitch <= 40.0):
            dropped.append({"pair": p["pair_id"], "reason": f"pitch={pitch}"})
            continue
        if mismatch is not None and mismatch > 5.0:
            dropped.append({"pair": p["pair_id"], "reason": f"mismatch={mismatch}"})
            continue
        clean.append(p)

    def layer_key(p):
        layers = p.get("layers") or []
        if "L4_ART" in layers:
            return "L4_ART"
        if "TOP" in layers:
            return "TOP"
        return "other"

    stats = {}
    for key in ("TOP", "L4_ART", "other"):
        subset = [p for p in clean if layer_key(p) == key]
        if not subset:
            continue
        widths = [p["width_mil"]["p"] for p in subset if p.get("width_mil", {}).get("p")]
        pitches = [p["pitch_mil"] for p in subset if p.get("pitch_mil")]
        lengths = [p["length_p_mm"] for p in subset if p.get("length_p_mm")]
        mism = [p["length_mismatch_mm"] for p in subset if p.get("length_mismatch_mm") is not None]

        def stat(vals):
            if not vals:
                return None
            return {"n": len(vals), "median": round(statistics.median(vals), 2),
                    "p10": round(pct(vals, 0.10), 2), "p90": round(pct(vals, 0.90), 2),
                    "min": round(min(vals), 2), "max": round(max(vals), 2)}

        stats[key] = {"width_mil": stat(widths), "pitch_mil": stat(pitches),
                      "length_mm": stat(lengths), "mismatch_mm": stat(mism)}

    payload = {"schema_version": "0.1.0", "kind": "diff_pairs_stats",
               "source": str(PARAMS), "total_pairs": len(pairs),
               "clean_pairs": len(clean), "dropped": dropped, "by_layer": stats}

    # impedance table peek
    try:
        import pandas as pd

        xl = pd.ExcelFile(XLSX)
        sheets = {}
        for name in xl.sheet_names:
            df = xl.parse(name, header=None)
            sheets[name] = df.head(12).to_string(max_colwidth=30)
        payload["impedance_table"] = {"path": str(XLSX), "sheets": list(sheets)}
        (REPO / "projects/dsp_cpwg_baseline/evidence/impedance_table_head.txt").write_text(
            "\n\n".join(f"### {k}\n{v}" for k, v in sheets.items()), encoding="utf-8")
    except Exception as exc:
        payload["impedance_table"] = {"error": f"{type(exc).__name__}: {exc}"}

    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"clean {len(clean)}/{len(pairs)}, dropped {len(dropped)} -> {OUT}")
    for key, s in stats.items():
        print(f"[{key}] n={s['width_mil']['n'] if s['width_mil'] else 0}")
        for f in ("width_mil", "pitch_mil", "length_mm", "mismatch_mm"):
            v = s.get(f)
            if v:
                print(f"   {f:12} median={v['median']:8} p10={v['p10']:8} p90={v['p90']:8}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
