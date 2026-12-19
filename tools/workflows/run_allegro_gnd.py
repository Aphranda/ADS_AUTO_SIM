"""Build and audit rectangular and conformal GND cutouts of the DSP Allegro core."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / ".deps"))
import shapely as sh
from tools.layout.allegro_routes import centerline

CORE = ROOT / "projects/dsp_cpwg_baseline/allegro_core"
TOOLS = ROOT / "tools/layout/allegro_gnd"
SOURCE = CORE / "core_TU933P_1oz_GND.brd"
MIL = 0.0254
PAD_MM = {"VIA12D6": .3048, "VIA16D8": .4064, "VIA20D10": .508, "VIA0_25D0_5": .508,
          "VIA_HDI-12D6-1-2": .3048, "VIA_HDI-12D6-1-4": .3048}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as src:
        return list(csv.DictReader(src))


def vias(path):
    return [(r["net"], r["padstack"], float(r["x_mm"]), float(r["y_mm"]),
             r["start"].removeprefix("ETCH/"), r["end"].removeprefix("ETCH/"),
             float(r["drill_mm"])) for r in read_csv(path)]


def pad(v):
    return sh.Point(v[2:4]).buffer(PAD_MM[v[1]]/2, quad_segs=32)


def execute(work, *args):
    with (work/"cadence.log").open("ab") as log:
        subprocess.run(args, cwd=work, check=True, timeout=180, stdout=log, stderr=subprocess.STDOUT,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def replay(work, name, board):
    shutil.copyfile(TOOLS/f"{name}.il", work/f"{name}.il")
    script = f'version 17.4\nskill load("{name}.il")\nexit\n'
    (work/f"{name}.scr").write_text(script, encoding="ascii")
    execute(work, "allegro.exe", "-nograph", "-s", f"{name}.scr", board)


def geometry(work, board, output=False):
    execute(work, "extracta", "-q", board+".brd", "geometry.txt", board+".out")
    traces, rings, anchors, floating = defaultdict(list), defaultdict(list), [], []
    records = Counter()
    for line in (work/(board+".out")).read_text(encoding="latin1").splitlines():
        r = line.split("!")
        if len(r) < 19 or r[0] != "S" or r[2] != "ETCH":
            continue
        layer, net, kind = r[3], r[4] or r[5], r[18]
        if not output and r[4] == "GND":
            continue
        check(r[1] == "mils", "Unexpected board units")
        def mm(i):
            return float(r[i])*MIL
        if r[7] == "RECTANGLE":
            check(output and r[4] and r[4] != "GND", "Unexpected rectangle")
            anchors.append(((layer, net), sh.box(*(mm(i) for i in range(9, 13)))))
            continue
        check(r[7] in ("LINE", "ARC"), f"Unsupported graphic {r[7]}")
        part = dict(end_mm=[mm(11), mm(12)])
        if r[7] == "ARC":
            part.update(center_mm=[mm(13), mm(14)], radius_mm=mm(15), clockwise=r[17]=="CLOCKWISE")
        pts = centerline([mm(9), mm(10)], [part])
        if pts[0] == pts[-1] and r[7] == "ARC":
            pts = list(sh.Point(part["center_mm"]).buffer(part["radius_mm"], quad_segs=64).exterior.coords)
        if kind == "CONNECT":
            check(net and net != "GND" and (not output or r[4]), "Lost signal net or stray ground trace")
            width = mm(16 if r[7] == "ARC" else 13)
            poly = sh.LineString(pts).buffer(width/2, quad_segs=24)
            traces[layer, net].append(poly)
            if not r[4]:
                check(layer == "TOP", "Unexpected unassigned inner layer")
                floating.append(poly)
            # Allegro may reverse a path when saving. Match endpoints and arc direction together.
            a, b = tuple(r[9:11]), tuple(r[11:13])
            direction = part.get("clockwise")
            if b < a:
                a, b = b, a
                if direction is not None:
                    direction = not direction
            records[layer, net, a, b, width, tuple(r[13:16]), direction] += 1
        else:
            check(net == "GND" and kind in ("SHAPE", "VOID"), "Unexpected copper")
            rings[layer, kind, r[6].split()[-1]].extend(pts[:-1])
    signals = {k: sh.union_all(v) for k, v in traces.items()}
    for key, box in anchors:
        check(signals[key].covers(box), f"Net marker outside trace {key}")
    return signals, records, rings, floating


def boundary(copper, mode, margin):
    if mode == "rect":
        a, b, c, d = copper.bounds
        m = margin + .0002
        shape = sh.box(a-m, b-m, c+m, d+m)
    else:
        shape = copper.buffer(margin+.002, quad_segs=96).simplify(.001)
    check(shape.geom_type == "Polygon", "Disconnected outline, increase margin")
    points = [(round(x/MIL, 2), round(y/MIL, 2)) for x, y in shape.exterior.coords]
    result = sh.Polygon([(x*MIL, y*MIL) for x, y in points])
    check(result.is_valid and result.contains(copper) and result.boundary.distance(copper) >= margin,
          "Rounded outline violates requested margin")
    return result


def skill_points(ring):
    return "list(\n" + "".join(f"{x/MIL:.2f}:{y/MIL:.2f}\n" for x, y in ring.coords) + ")\n"


def prepare(work, signals, floating, mode, margin):
    all_vias = vias(CORE/"all_vias.csv")
    nets = sorted({n for layer, n in signals})
    check(set(nets) == {r["net"] for r in read_csv(CORE/"routes.csv")}, "Unexpected signal selection")
    copper = sh.union_all(list(signals.values())+[pad(v) for v in all_vias if v[0] != "GND"])
    outline = boundary(copper, mode, margin)
    # Stacked vias share a location. Keep the stack only if every landing fits.
    drop = {v[2:4] for v in all_vias if v[0] == "GND" and not outline.contains(pad(v))}
    keep = [v for v in all_vias if v[0] != "GND" or v[2:4] not in drop]
    (work/"outline.geojson").write_text(sh.to_geojson(outline))
    (work/"nets.il").write_text("simNets=list("+" ".join(map(json.dumps,nets))+")\n", encoding="ascii")
    with (work/"margin.il").open("w", encoding="ascii") as f:
        f.write("simOutline="+skill_points(outline.exterior)+'simDrop=makeTable("simDrop" nil)\n')
        for x, y in sorted(drop):
            f.write(f'simDrop["{x/MIL:.2f},{y/MIL:.2f}"]=t\n')
    cuts = sh.union_all(floating).buffer(.2545, quad_segs=32).simplify(.00035)
    (work/"clear.il").write_text("simClear=list(\n"+"".join(
        skill_points(p.exterior) for p in sh.get_parts(cuts) if not p.is_empty)+")\n", encoding="ascii")
    return outline, keep


def drc_review(lines, reference):
    def key(line):
        fields = line.split("|")
        # Rule, layer, marker position, target, actual and object/net. Endpoints may reverse.
        return (*fields[:5], fields[5].split(" nil ")[0])
    inherited = Counter(map(key, reference))
    new = []
    for line in lines:
        if inherited[key(line)]:
            inherited[key(line)] -= 1
        else:
            new.append(line)
    return dict(total=len(lines), inherited=len(lines)-len(new), new=new,
                counts=dict(Counter(line.split("|")[0].strip('"') for line in lines)))

def five_layer_stack(source):
    copper = [r["name"] for r in source if r["material"] == "COPPER"]
    check(copper == ["TOP", "L2_GND", "L3_GND", "L4_ART", "L5_GND", "L6_SIG", "L7_GND", "BOTTOM"]
          and len(source) == 15 and source[8]["name"] == "L5_GND", "Unexpected source stack")
    return source[:8] + [dict(source[8], name="BOTTOM")]


def validate(work, outline, expected, records):
    log = (work/"pour.log").read_text().splitlines()
    check("Failed updates 0" in log and "Out of date 0" in log, "Dynamic GND update failed")
    stack = five_layer_stack(read_csv(CORE/"stackup.csv"))
    check(read_csv(work/"stackup.csv") == stack, "Expected L1-L5 with BOTTOM at L5")
    actual = vias(work/"readback.csv")
    check(Counter(actual) == Counter(expected), "Via coordinate, span, drill or padstack mismatch")
    lines = (work/"details.txt").read_text().splitlines()
    check(lines[0] == f"count {len(lines)-1}", "Incomplete Allegro DRC")
    drc = drc_review(lines[1:], (CORE/"original_neck_drc.txt").read_text().splitlines())
    signals, result, rings, _ = geometry(work, "model", True)
    check(records == result, "Signal net, width or geometry changed")
    return audit_planes(outline, stack, actual, signals, result, rings, drc)


def audit_planes(outline, stack, actual, signals, result, rings, drc):
    layers = [r["name"] for r in stack if r["material"] == "COPPER"]
    check(set(l for l, _ in signals) <= set(layers), "Signal outside retained stack")
    check(all(v[0] == "GND" or v[5] in layers[:-1] for v in actual), "Truncated signal via")
    check(sum(k[1] == "SHAPE" for k in rings) == len(layers), "Expected one ground plane per layer")
    report = {}
    for layer in layers:
        plane = sh.Polygon(rings[layer, "SHAPE", "0"])
        # Allegro sometimes inserts a vertex rounded to the 0.01 mil board grid.
        check(plane.is_valid and plane.boundary.hausdorff_distance(outline.boundary) <= MIL*.005,
              f"Wrong outline on {layer}")
        holes = [sh.Polygon(pts).buffer(0) for (l, kind, _), pts in rings.items()
                 if l == layer and kind == "VOID"]
        gnd = plane.difference(sh.union_all(holes))
        sig = [poly for (l, _), poly in signals.items() if l == layer]
        ground_pads = []
        for v in actual:
            if layers.index(v[4]) <= layers.index(layer) <= layers.index(v[5]):
                (ground_pads if v[0]=="GND" else sig).append(pad(v))
        signal = sh.union_all(sig)
        ground = gnd.union(sh.union_all(ground_pads))
        check(not signal.intersects(ground) and plane.covers(ground), f"Ground conflict on {layer}")
        report[layer] = dict(voids=len(holes), ground_mm2=gnd.area,
                             gap_mm=None if signal.is_empty else signal.distance(ground))
    return dict(drc=drc, layers=report, copper_layers=len(layers), bottom_role="L5_GND",
                thickness_um=sum(float(r["thickness_um"]) for r in stack),
                signal_graphics=sum(result.values()),
                native_nets=len({net for _, net in signals}), area_mm2=outline.area,
                ground_vias=sum(v[0]=="GND" for v in actual), signal_vias=sum(v[0]!="GND" for v in actual))


def run(work, mode, margin):
    work.mkdir(parents=True)
    shutil.copyfile(SOURCE, work/"source.brd")
    shutil.copyfile(TOOLS/"geometry.txt", work/"geometry.txt")
    signals, records, _, floating = geometry(work, "source")
    outline, keep = prepare(work, signals, floating, mode, margin)
    replay(work, "pour", "source.brd")
    check((work/"model.brd").is_file(), "Allegro did not save model.brd")
    replay(work, "audit", "model.brd")
    return validate(work, outline, keep, records)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--mode", choices=["rect","conformal","both"], default="both")
    p.add_argument("--margin-mm", type=float, default=10)
    p.add_argument("--summary", type=Path)
    args = p.parse_args()
    if not math.isfinite(args.margin_mm) or args.margin_mm <= 0:
        p.error("A positive finite margin is required")
    folder = CORE/"workflows"/datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    modes = ["rect","conformal"] if args.mode == "both" else [args.mode]
    summary = dict(margin_mm=args.margin_mm, source=SOURCE.name,
                   source_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(), results={})
    for mode in modes:
        work = folder/mode
        try:
            entry = run(work, mode, args.margin_mm)
            entry["status"] = "FAIL" if entry["drc"]["new"] else (
                "REVIEW" if entry["drc"]["total"] else "PASS")
        except Exception as exc:
            entry = dict(status="FAIL", error=str(exc))
        summary["results"][mode] = entry
        (work/"audit.json").write_text(json.dumps(entry, indent=2))
        print(mode, entry["status"], work, entry.get("error",entry.get("drc",{}).get("counts")))
    summary["directory"] = str(folder.relative_to(ROOT))
    summary["no_regressions"] = all(x["status"] != "FAIL" for x in summary["results"].values())
    for target in [folder/"summary.json", args.summary]:
        if target:
            target.parent.mkdir(exist_ok=True, parents=True)
            target.write_text(json.dumps(summary, indent=2))
    return 0 if summary["no_regressions"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
