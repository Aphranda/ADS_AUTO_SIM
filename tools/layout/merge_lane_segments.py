#!/usr/bin/env python3
"""Merge the per-primitive segments of one net into a continuous polyline.

The EDB hands back one primitive per routed fragment; modelling each fragment on
its own puts a round cap at every junction (R26 finding), which is the L4 tail.
Here the fragments of a net are chained into a single polyline (endpoint distance
<= tol) so the feature unit is a real net-level route (PM-02/PM-03).

Usage:
    python tools/layout/merge_lane_segments.py --param <in.json> [--out <out.json>]
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))


def dist(a, b) -> float:
    return math.dist(a, b)


def merge(segments: list[dict], tol: float = 0.05) -> list[dict]:
    by_net: dict[str, list[dict]] = {}
    for s in segments:
        by_net.setdefault(s.get("net") or s["pair"], []).append(s)
    out: list[dict] = []
    for net, parts in by_net.items():
        parts = [p for p in parts if len(p.get("centerline") or []) >= 2]
        if not parts:
            continue
        used = [False] * len(parts)
        chains: list[dict] = []
        for i in range(len(parts)):
            if used[i]:
                continue
            used[i] = True
            cl = [list(map(float, q)) for q in parts[i]["centerline"]]
            members = [i]
            changed = True
            while changed:
                changed = False
                for j, p in enumerate(parts):
                    if used[j]:
                        continue
                    c = [list(map(float, q)) for q in p["centerline"]]
                    def _bridge(a, b, n=3):
                        """Smooth bridge points between two fragments' ends."""
                        return [[a[0] + (b[0] - a[0]) * k / (n + 1),
                                 a[1] + (b[1] - a[1]) * k / (n + 1)] for k in range(1, n + 1)]

                    if dist(cl[-1], c[0]) <= tol:
                        gap = dist(cl[-1], c[0])
                        br = _bridge(cl[-1], c[0]) if gap > 0.01 else []
                        cl += br + c
                    elif dist(cl[-1], c[-1]) <= tol:
                        gap = dist(cl[-1], c[-1])
                        br = _bridge(cl[-1], c[-1]) if gap > 0.01 else []
                        cl += br + c[::-1]
                    elif dist(cl[0], c[-1]) <= tol:
                        gap = dist(cl[0], c[-1])
                        br = _bridge(c[-1], cl[0]) if gap > 0.01 else []
                        cl = c + br + cl
                    elif dist(cl[0], c[0]) <= tol:
                        gap = dist(cl[0], c[0])
                        br = _bridge(c[0], cl[0]) if gap > 0.01 else []
                        cl = c[::-1] + br + cl
                    else:
                        continue
                    used[j] = True
                    members.append(j)
                    changed = True
            widths = [parts[m].get("width_mm") or 0.0 for m in members]
            base = []
            for m in members:
                base += parts[m].get("baseline_outline") or []
            chains.append({
                "pair": parts[0].get("pair"), "net": net,
                "side": parts[0].get("side"),
                "width_mm": round(sorted(widths)[len(widths) // 2], 6),
                "width_edb_mm": round(sorted(widths)[len(widths) // 2], 6),
                "centerline": cl,
                "baseline_outline": base,
                "merged_from": len(members),
                "role": "trace",
                "centreline_source": "merged",
            })
        out += chains
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--param", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--tol-mm", type=float, default=0.05)
    args = ap.parse_args(argv)
    d = json.loads(args.param.read_text(encoding="utf-8"))
    before = len(d.get("segments") or [])
    d["segments"] = merge(d.get("segments") or [], args.tol_mm)
    d["merged"] = {"from": before, "to": len(d["segments"])}
    out = args.out or args.param
    out.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"merged {before} -> {len(d['segments'])} segments -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
