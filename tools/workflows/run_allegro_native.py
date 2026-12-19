"""Select native Allegro objects by full identity, preview, edit a copy, reopen and diff."""
import argparse
from collections import Counter
from datetime import datetime
import json
import math
import re
from pathlib import Path
import shutil
import sys

from run_allegro_gnd import CORE, TOOLS, check, drc_review, execute, read_csv
from run_allegro_gnd import audit_planes, geometry, sh, vias


def review_copper(work, base, drc):
    after = work/"reopen"
    for directory in (work, after):
        shutil.copyfile(TOOLS/"geometry.txt", directory/"geometry.txt")
    _, original, _, _ = geometry(work, "model", True)
    signals, records, rings, _ = geometry(after, "variant", True)
    def centerlines(items):
        result = Counter()
        for (layer, net, a, b, width, params, direction), count in items.items():
            result[layer,net,a,b,params if direction is not None else (),direction] += count
        return result
    check(centerlines(original) == centerlines(records), "Extracta centerline changed")
    # Newly copied padstacks retain the source pad sizes. Only drill diameter is editable.
    originals = {(v[0], *v[2:6]): v[1] for v in vias(work/"readback.csv")}
    pads = [(v[0], originals[(v[0], *v[2:6])], *v[2:]) for v in vias(after/"readback.csv")]
    outline = sh.from_geojson((base/"outline.geojson").read_text())
    return audit_planes(outline, read_csv(after/"stackup.csv"), pads, signals, records, rings, drc)


def key(row):
    xy = tuple(float(row[c]) for c in ("x1","y1","x2","y2") if row[c])
    if row["kind"] == "via":
        return (row["net"], "via", row["start"], row["end"], xy)
    return (row["net"], row["kind"], row["layer"], min(xy, xy[2:] + xy[:2]))


def match(rows, rule):
    via = rule["kind"] == "via"
    fields = {"net","kind","xy","from_mil","to_mil"} | ({"padstack","start","end"} if via else {"layer"})
    check(set(rule) == fields and rule["kind"] in ("via","line","arc"), "Unexpected rule fields")
    xy = tuple(rule["xy"])
    check(len(xy) == (2 if via else 4), "Wrong coordinate count")
    target = float(rule["to_mil"])
    check(math.isfinite(target) and target > 0 and round(target,2) == target, "Use positive 0.01 mil increments")
    hits = [r for r in rows if all(r[k] == rule[k] for k in fields - {"xy","from_mil","to_mil"})
            and float(r["size_mil"]) == rule["from_mil"]
            and key(r)[-1] == (xy if via else min(xy, xy[2:] + xy[:2]))]
    check(len(hits) == 1, f"Expected one hit, got {len(hits)} for {rule}")
    return hits[0], target


def neck_candidates(rows, drc):
    """Convert unambiguous native minimum-width markers to proposed edits only."""
    rules, skipped = [], []
    for line in drc:
        if not line.startswith('"Minimum Neck Width"|'):
            continue
        fields = line.split("|")
        try:
            _, layer, _, target, actual, obj = fields
            kind, net = re.findall(r'"([^"]+)"', obj)
            xy = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", obj.split("((", 1)[1])]
            rule = dict(net=net, kind=kind, layer=layer.strip('"').replace("DRC ERROR CLASS/", "ETCH/"),
                        xy=xy, from_mil=float(actual.split()[0].strip('"')),
                        to_mil=float(target.split()[0].strip('"')))
            match(rows, rule)
            rules.append(rule)
        except (IndexError, ValueError, KeyError):
            skipped.append(line)
    return rules, skipped


def native(work, board, action):
    audit = (TOOLS / "audit.il").read_text(encoding="ascii")
    source = audit.split("let((fp)")[0] + (TOOLS/"params.il").read_text(encoding="ascii")
    if action == "inspect":
        source += "\nparamRead()\n" + audit[audit.index("let((fp)"):]
    else:
        source += "\nparamApply(list(\n" + action + "\n))\n"
    (work/"params.il").write_text(source, encoding="ascii")
    (work/"params.scr").write_text('version 17.4\nskill load("params.il")\nexit\n', encoding="ascii")
    execute(work, "allegro.exe", "-nograph", "-s", "params.scr", board)


def inspect(work, board):
    native(work, board, "inspect")
    rows = read_csv(work/"objects.csv")
    counts = Counter(r["kind"] for r in rows)
    check(counts["line"] + counts["arc"] == 823 and counts["via"] >= 80, "Unexpected inventory")
    drc = (work/"details.txt").read_text().splitlines()
    check(drc[0] == f"count {len(drc)-1}", "Incomplete Allegro DRC")
    return rows, drc[1:]


def run(config, apply, report):
    data = json.loads(config.read_text(encoding="utf-8-sig"))
    check(data["mode"] in ("rect","conformal"), "Invalid mode")
    base = (CORE/"workflows"/data["run_id"]/data["mode"]).resolve()
    check(base.parent.parent == (CORE/"workflows").resolve(), "Invalid input path")
    check(json.loads((base/"audit.json").read_text())["status"] in ("PASS","REVIEW"), "Unchecked board")
    work = CORE/"param_runs"/datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    work.mkdir(parents=True)
    report.update(directory=str(work), source=str(base), apply=apply)
    shutil.copyfile(config, work/"rules.json")
    shutil.copyfile(base/"model.brd", work/"model.brd")
    before, original = inspect(work,"model.brd")
    candidates, skipped = neck_candidates(before, original)
    (work/"neck_candidates.json").write_text(json.dumps(dict(data, edits=candidates), indent=2), encoding="utf-8")
    report.update(neck_candidates=len(candidates), unresolved_neck=skipped)
    report.update(counts=dict(Counter(r["kind"] for r in before)), before_drc=len(original), hits=[])
    selected = {}
    actions = []
    for rule in data["edits"]:
        row, target = match(before, rule)
        check(key(row) not in selected, "Overlapping edits")
        selected[key(row)] = target
        report["hits"].append(dict(row, to_mil=target))
        text = ",".join(row.values())
        check(not any(c in text for c in '"\\\r\n'), "Unexpected object identifier")
        actions.append('list("%s" %.2f %s)' % (text,target,"t" if row["kind"]=="via" else "nil"))
    if not apply:
        return
    check(actions, "Empty edit list")
    native(work, "model.brd", "\n".join(actions))
    check((work/"variant.brd").is_file(), "No variant; see allegro.jrl")
    after = work/"reopen"
    after.mkdir()
    shutil.copyfile(work/"variant.brd", after/"variant.brd")
    actual, drc = inspect(after, "variant.brd")
    report["drc"] = drc_review(drc, original)
    check((work/"stackup.csv").read_bytes() == (after/"stackup.csv").read_bytes(), "Stack changed")
    def signature(r, planned):
        k = key(r)
        size = selected[k] if planned and k in selected else float(r["size_mil"])
        return k, size, "" if k in selected else r["padstack"]
    expected = Counter(signature(r, True) for r in before)
    observed = Counter(signature(r, False) for r in actual)
    check(expected == observed, f"Missing {list((expected-observed).items())[:3]} extra {list((observed-expected).items())[:3]}")
    report["readback_match"] = True
    check(not report["drc"]["new"], "New DRC, quarantine variant")
    report["copper"] = review_copper(work, base, report["drc"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("config", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    report = {"schema_version":"1.0", "kind":"allegro_native", "verdict":"FAIL"}
    try:
        run(args.config, args.apply, report)
        report["verdict"] = "PASS"
    except Exception as error:
        report["error"] = str(error)
    result = json.dumps(report, indent=2, ensure_ascii=False)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(result, encoding="utf-8")
    if "directory" in report:
        (Path(report["directory"])/"result.json").write_text(result, encoding="utf-8")
    print(result)
    sys.exit(0 if report["verdict"] == "PASS" else 4)
