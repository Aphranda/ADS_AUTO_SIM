"""Read Allegro ETCH CONNECT records using Cadence Extracta on a temporary board copy."""
import argparse
import json
import math
from pathlib import Path
import shutil
import subprocess
import tempfile


def centerline(start, route, tolerance=0.0002):
    """Tessellate native arcs with bounded chord error. Retain exact shared endpoints."""
    points = [start]
    for part in route:
        end = part["end_mm"]
        if "center_mm" in part:
            x, y = part["center_mm"]
            radius = part["radius_mm"]
            a, b = points[-1], end
            if radius <= 0 or max(abs(math.dist(p, (x, y))-radius) for p in (a, b)) > 0.001:
                raise ValueError(f"Arc inconsistent with endpoints: {part}")
            angle = math.atan2(a[1]-y, a[0]-x)
            sign = -1 if part["clockwise"] else 1
            sweep = sign * ((sign*(math.atan2(b[1]-y, b[0]-x)-angle)) % math.tau)
            count = max(1, math.ceil(abs(sweep)/(2*math.acos(max(0, 1-tolerance/radius)))))
            for j in range(1, count):
                theta = angle + sweep*j/count
                points.append([x+radius*math.cos(theta), y+radius*math.sin(theta)])
        points.append(end)
    return points


def width_changes(segments, scale=1.0):
    """List actual width transitions without assuming each one is a pad neck."""
    changes = []
    ends = {}
    for seg in segments:
        key = seg["net"], seg["path_id"]
        w = round(seg["width_mm"] * scale, 9)
        if w <= 0 or not math.isfinite(w):
            raise ValueError(f"Invalid trace width for {key}")
        if key in ends:
            point, old = ends[key]
            if point != seg["start_mm"]:
                raise ValueError(f"Disconnected width change for {key}")
            if w != old:
                changes.append(dict(net=key[0], path_id=key[1], xy_mm=point,
                                    from_mm=old, to_mm=w))
        ends[key] = seg["route"][-1]["end_mm"], w
    return changes


def convert(lines, template):
    layer = template["signal_layer"]
    nets = {s["net"]: (s["pair"], s["side"]) for s in template["segments"]}
    paths = {}
    for line in lines:
        r = line.rstrip().split("!")
        if len(r) < 18 or r[0] != "S" or r[2:4] != ["ETCH", layer] or r[4] not in nets or r[17] != "CONNECT":
            continue
        scale = {"mils": 0.0254, "mm": 1.0}[r[1].lower()]
        def mm(i):
            return round(float(r[i])*scale, 9)
        tag, order = r[5].split()
        part = {"end_mm": [mm(10), mm(11)]}
        if r[6] == "ARC" and r[16] in ("CLOCKWISE", "COUNTERCLOCKWISE"):
            part.update(center_mm=[mm(12), mm(13)], radius_mm=mm(14), clockwise=r[16]=="CLOCKWISE")
            width = mm(15)
        elif r[6] == "LINE":
            width = mm(12)
        else:
            raise ValueError(f"Unsupported graphic: {r[5:8]}")
        paths.setdefault((r[4], tag), []).append((int(order), [mm(8), mm(9)], width, part))

    segments = []
    for (net, tag), rows in sorted(paths.items()):
        pair, side = nets[net]
        previous = None
        for number, start, width, part in sorted(rows):
            if previous and (start != previous["end_mm"] or number != last+1):
                raise ValueError(f"Discontinuous Allegro path {net} {tag} at {number}")
            if not previous or width != segments[-1]["width_mm"]:
                segments.append(dict(net=net, pair=pair, side=side, path_id=tag,
                                     start_mm=start, width_mm=width, route=[]))
            segments[-1]["route"].append(part)
            previous, last = part, number
    missing = nets.keys() - {s["net"] for s in segments}
    if missing or not segments:
        raise ValueError(f"Missing ETCH paths on {layer}: {sorted(missing)}")
    return dict(kind="allegro_routes", units="mm", signal_layer=layer,
                reference_layers=template["reference_layers"], layout_id=template["layout_id"]+"_native",
                segments=segments)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--board", type=Path, required=True)
    parser.add_argument("--template", type=Path, action="append", required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        shutil.copyfile(args.board, Path(folder)/"board.brd")
        shutil.copyfile(Path(__file__).with_name("allegro_geometry.txt"), Path(folder)/"geom.txt")
        subprocess.run(["extracta", "-q", "board.brd", "geom.txt", "geo.out"], cwd=folder, check=True)
        for path in args.template:
            with (Path(folder)/"geo.out").open(encoding="latin1") as lines:
                data = convert(lines, json.loads(path.read_text(encoding="utf-8")))
            data["source"] = str(args.board)
            target = args.out_dir / (data["signal_layer"].lower()+"_routes.json")
            target.write_text(json.dumps(data, indent=2), encoding="utf-8")
            print(target, len(data["segments"]), "constant-width runs")


if __name__ == "__main__":
    main()
