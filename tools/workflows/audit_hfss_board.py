"""Replay checks on the DSP board, portable HFSS inputs or a finished RX1 run."""
import argparse
import ast
import csv
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT = ROOT / "projects/dsp_cpwg_baseline/allegro_core/hfss_connectors"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(stream):
    return hashlib.file_digest(stream, "sha256").hexdigest()


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def geometry(base, out):
    with (base / "PCB.brd").open("rb") as f:
        board_hash = digest(f)
    for model in sorted((base.parent / "workflows").glob("*/rect/model.brd"), reverse=True):
        with model.open("rb") as f:
            if digest(f) == board_hash:
                break
    else:
        raise ValueError("No matching rectangular BRD in workflows")
    report = json.loads((model.parents[1] / "summary.json").read_text(encoding="utf-8"))
    rect = report["results"]["rect"]
    out.update(source=str(model), sha256=board_hash, drc=rect["drc"])
    require(rect["status"] in ("PASS", "REVIEW") and not rect["drc"]["new"], "DRC regression")
    require((rect["copper_layers"], rect["thickness_um"], rect["signal_vias"],
             rect["native_nets"]) == (5, 1037, 80, 96), "Stack or signal inventory")
    pads = rows(base / "overlap.csv")
    require(len({p["node"] for p in pads}) == len(pads) == 160, "Pad inventory")
    for p in pads:
        require(0 < float(p["overlap_mm2"]) <= float(p["pad_mm2"]) + 1e-8
                and float(p["GND_gap_mm"]) > 0, p["node"])
    out["min_overlap_mm2"] = min(float(p["overlap_mm2"]) for p in pads)
    out["min_gap_mm"] = min(float(p["GND_gap_mm"]) for p in pads)
    paths, vias = rows(base / "HFSS_paths.csv"), rows(base / "hfss_vias.csv")
    require(len({p["net"] for p in paths}) == len(paths) == 96 and
            all(p["conductor_match"] == "True" for p in paths), "Path mismatch")
    require(len({v["via"] for v in vias}) == len(vias) == 80 and
            all(v["span"] == v["pair_same_trace"] == "True" for v in vias), "Via mismatch")
    contacts = [ast.literal_eval(s) for s in (base / "board_ports.txt").read_text().splitlines()
                if s.startswith("('contact',")]
    require(len(contacts) == 32 and {v[1] for v in contacts if v[2] is True} ==
            {f"J{j}_RF_{i:02d}" for j in (20, 21) for i in range(1, 17)}, "RF contact")
    log = (base / "readbase.txt").read_text()
    entries = [ast.literal_eval(s) for s in log.splitlines()]
    board = entries[0]
    require(board[:3] == ("board", 4498, 1) and board[-2:] == (32, 3317)
            and len(set(board[3][::2])) == 128, "Master inventory")
    flags = dict(entries[1][1])
    require(flags["MaterialOverride"] and not flags["SkipIntersection"] and
            flags["EntityChecks"] == "Strict", "Validation settings")
    for item in [("balls", 384), ("mcb", 122, "hcb", 0), ("transform_errors", []),
                 ("hits", 52), ("U5done",), ("ports checked",)]:
        require(item in entries, str(item))
    require("issue" not in log and "Traceback" not in log, "Inspect readbase.txt")
    dsp = [p for p in json.loads((base / "launch.json").read_text()) if p[0].startswith("U5_")]
    require(len({p[0] for p in dsp}) == len(dsp) == 64 and
            all(abs(v[2]-1.2495) < 1e-6 for p in dsp for v in p[1:3]), "DSP launch height")
    refs = {p[0]: p[-1] for p in dsp}
    require(refs["U5_D2"] == "D3" and refs["U5_D1"] == "C1", "RX1 reference")
    out.update(flags=flags, balls=384, dsp_ports=len(dsp), paths=len(paths), vias=len(vias),
               scope="Recorded geometry checks only. No electrical sign-off.")


def archive(base, out):
    with zipfile.ZipFile(base / "HFSS_Server_35.zip") as z:
        files = z.namelist()
        hashes = {name: h for h, name in (s.split("  ", 1) for s in
                  z.read("SHA256SUMS.txt").decode().splitlines())}
        require(len(files) == len(set(files)) and set(files) == set(hashes) | {"SHA256SUMS.txt"},
                "Manifest differs from archive")
        data = json.loads(z.read("ports.json"))
        pairs = list(csv.reader(z.read("pairs.csv").decode("utf-8-sig").splitlines()))[1:]
        expected = {"All128", "NEXT", "FEXT"}
        ports, caps = [], []
        for i, (name, a, b, c, d, cp, cn) in enumerate(pairs, 1):
            require(data["pairs"][name] == [[a, b], [c, d]], name)
            expected.add(f"Pair_{i:02d}_{name}")
            ports.extend([a, b, c, d])
            caps.extend(x for x in (cp, cn) if x)
        require(len(ports) == len(set(ports)) == 128 and set(ports) == set(data["settings"]), "Ports")
        require(sorted(caps) == [f"C{i}" for i in range(152,184)], "Capacitors")
        require(len(expected) == 35 and {p[:-5] for p in files if p.endswith(".aedt")} == expected,
                "Project inventory")
        for name, h in hashes.items():
            with z.open(name) as stream:
                require(digest(stream) == h, name)
        out.update(projects=len(expected), sha256_checked=len(hashes), mapping_verified=data["verified"],
                   scope="Archive and mapping consistency only. No solver results.")
    with zipfile.ZipFile(base / "RX1_1GHz_4port.zip") as pilot:
        require(pilot.testzip() is None and {"RX1_1GHz.aedt", "Run.ps1", "solve_template.py",
                "check_rx.py", "README.md"} <= set(pilot.namelist()), "Pilot archive")
    if (base / "portability.txt").exists():
        passed = {ast.literal_eval(line)[0] for line in (base / "portability.txt").read_text().splitlines()
                  if ", 'OK'," in line and line.endswith(")")}
        out["reopen_pending"] = sorted(expected - passed)


def result(base, out):
    import numpy as np
    import skrf as rf
    path = base / "RX1_1GHz.s4p"
    files = list((base / "RX1_1GHz.aedtresults").rglob("*.EMConvData"))
    require(path.is_file() and len(files) == 1, "Need RX1 S4P and one matching convergence file")
    log = files[0].read_text(errors="replace")
    delta = float(re.findall(r"MaxMagDeltaS\(([^,]+)", log)[-1])
    passes = int(re.findall(r"PassNo=(\d+)", log)[-1])
    frequencies = re.findall(r"Freq=.?'([0-9.eE+-]+)", log)
    require(frequencies and all(abs(float(f)-1e9) < 1 for f in frequencies)
            and path.stat().st_mtime + 2 >= files[0].stat().st_mtime,
            "Check result frequency and age")
    n = rf.Network(str(path))
    require(n.s.shape == (1,4,4) and abs(n.f[0]-1e9) < 1 and np.allclose(n.z0, 50)
            and np.isfinite(n.s).all(), "S4P format")
    names = {s.split(":")[0]: int(i)-1 for i,s in re.findall(
        r"!\s*Port\[(\d+)\]\s*=\s*(\S+)", path.read_text(errors="replace"))}
    order = ["MCB_TX1N", "MCB_TX1P", "DSPPORT_D2", "DSPPORT_D1"]
    ix = [names[k] for k in order]
    require(sorted(ix) == list(range(4)), "Port indices")
    s = n.s[0][np.ix_(ix, ix)]
    t = np.array([[1,-1,0,0],[0,0,1,-1]]) / np.sqrt(2)
    dd = t @ s @ t.T
    out.update(port_order=order, passes=passes, delta_s=delta,
               sigma_max=float(np.linalg.norm(s,2)), reciprocity=float(np.max(abs(s-s.T))),
               sdd_db=(20*np.log10(np.maximum(abs(dd),1e-16))).tolist(),
               scope="1 GHz smoke test only. Inspect polarity and high-frequency performance separately.")
    require("IsConverged=true" in log and passes >= 2 and 0 <= delta <= .035, "Unconverged")
    require(out["sigma_max"] <= 1.01 and out["reciprocity"] <= .01, "Review passivity/reciprocity")
    require(min(abs(dd[0,1]),abs(dd[1,0])) > .1, "Review transmission below -20 dB")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["geometry", "archive", "result"])
    parser.add_argument("output", type=Path)
    parser.add_argument("--base", type=Path, default=DEFAULT)
    args = parser.parse_args()
    report = dict(schema_version="1.0", kind="hfss_audit", stage=args.stage, verdict="FAIL")
    try:
        {"geometry": geometry, "archive": archive, "result": result}[args.stage](args.base, report)
        report["verdict"] = "PASS"
    except Exception as exc:
        report["error"] = f"{type(exc).__name__}: {exc}"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")
    print(report)
    sys.exit(0 if report["verdict"] == "PASS" else 4)
