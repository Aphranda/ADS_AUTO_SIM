"""Audit exported trace polygons against per-net snapshot outlines in mm."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

from shapely import Polygon, make_valid, union_all


if __package__:
    from .lane_necks import neck_review
else:
    from lane_necks import neck_review


def group(rows):
    parts = defaultdict(list)
    for net, points in rows:
        if not net or not points:
            raise ValueError("Missing trace net or outline")
        poly = Polygon(points)
        if not poly.is_valid:
            poly = make_valid(poly)
        if not poly.area:
            raise ValueError(f"Zero area outline for {net}")
        parts[net].append(poly)
    return {net: union_all(items) for net, items in parts.items()}


def audit(snapshot, layout, min_iou=None):
    layer = snapshot["signal_layer"]
    if snapshot["units"] != "mm" or layout["units"] != "mm" or layout["metadata"]["signal_layer"] != layer:
        raise ValueError("Expected matching signal layers and mm units")
    base = group((s["net"], s["baseline_outline"]) for s in snapshot["segments"])
    if not base:
        raise ValueError("Empty baseline")
    rows = []
    for shape in layout["shapes"]:
        if shape["kind"] == "polygon":
            meta = shape["metadata"]
            if meta["copper_layer"] != layer:
                raise ValueError("Unexpected polygon layer")
            rows.append((meta["net"], shape["points"]))
    gen = group(rows)
    nets = []
    for net in sorted(base.keys() | gen.keys()):
        a, b = base.get(net, Polygon()), gen.get(net, Polygon())
        common = a.intersection(b).area
        union = a.area + b.area - common
        nets.append(dict(net=net, intersection_mm2=common, union_mm2=union,
                         missing_mm2=max(0, a.area-common), extra_mm2=max(0, b.area-common),
                         iou=common/union))
    conflicts = []
    overlaps = []
    for name, a in gen.items():
        for other, b in gen.items():
            if name < other and a.intersects(b):
                hit = a.intersection(b)
                overlaps.append(hit)
                conflicts.append(dict(nets=[name, other], area_mm2=hit.area, bounds_mm=hit.bounds))
    totals = {k: sum(n[k] for n in nets) for k in nets[0] if k.endswith("_mm2")}
    totals["iou"] = totals["intersection_mm2"] / totals["union_mm2"]
    failed = [n["net"] for n in nets if not n["iou"] or (min_iou is not None and n["iou"] < min_iou)]
    return dict(layer=layer, necks=neck_review(snapshot["segments"], base, gen), totals=totals, conflicts=conflicts, overlap_mm2=union_all(overlaps).area,
                min_iou=min_iou, failed_nets=failed, passed=not conflicts and not failed,
                nets=sorted(nets, key=lambda n: n["iou"]))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for arg in ("snapshot", "layout", "out"):
        ap.add_argument("--"+arg, required=True, type=Path)
    ap.add_argument("--min-iou", type=float, help="minimum per-net intersection over union")
    args = ap.parse_args()
    if args.min_iou is not None and not 0 <= args.min_iou <= 1:
        ap.error("--min-iou must be between 0 and 1")
    result = audit(json.loads(args.snapshot.read_text(encoding="utf-8")),
                   json.loads(args.layout.read_text(encoding="utf-8")), args.min_iou)
    result.update(snapshot=str(args.snapshot), layout=str(args.layout))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(args.layout, result["totals"], len(result["conflicts"]), result["overlap_mm2"],
          "failed nets", len(result["failed_nets"]))
    return int(not result["passed"])


if __name__ == "__main__":
    raise SystemExit(main())
