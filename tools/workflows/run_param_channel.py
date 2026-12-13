#!/usr/bin/env python3
"""W12: parametric rebuild of the differential via channel (spec -> model -> s4p).

One variant = one spec override set. For every variant the workflow
  1. copies the base spec and applies `section.key=value` overrides,
  2. rebuilds the HFSS 3D model from those parameters
     (tools/hfss/build_diff_via_channel.py, 33 design variables),
  3. solves and exports Touchstone (tools/hfss/solve_param_channel.py),
  4. records variables, solve time and s4p in one sweep table.

Usage:
    python tools/workflows/run_param_channel.py \
        --variants "base:,anti30:via.anti_pad_radius_mil=30,pitch35:via.pair_pitch_mil=35" \
        --cores 10
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(r"D:\Work\ADS_AUTO_SIM")
PY = sys.executable
BASE_SPEC = REPO / "projects/Diff_Via_Sim/model/diff_via_channel_spec.json"
ROOT = REPO / "projects/Diff_Via_Sim/rebuild"
OUT = REPO / "projects/dsp_cpwg_baseline/runs/param_channel_sweep.json"
RUNS = REPO / "projects/Diff_Via_Sim/runs"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def env_snapshot(cores: int) -> dict:
    """Environment block required by §8.3 (versions are part of the record)."""
    env = {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "aedt_root": os.environ.get("ANSYSEM_ROOT261", ""),
        "pyaedt": None,
        "cores_requested": cores,
        "license": os.environ.get("ANSYSLMD_LICENSE_FILE") or os.environ.get("ANSYSLIC_DIR") or "1055@localhost",
    }
    try:
        from importlib.metadata import version  # noqa: PLC0415
        env["pyaedt"] = version("ansys-aedt-core")
    except Exception:  # noqa: BLE001
        try:
            import ansys.aedt.core as core  # noqa: PLC0415
            env["pyaedt"] = getattr(core, "__version__", None)
        except Exception:  # noqa: BLE001
            env["pyaedt"] = "unknown"
    return env


def apply_overrides(spec: dict, overrides: str) -> dict:
    out = json.loads(json.dumps(spec))
    for item in filter(None, overrides.split(",")):
        path, _, value = item.partition("=")
        node = out
        keys = path.split(".")
        for key in keys[:-1]:
            node = node.setdefault(key, {})
        try:
            node[keys[-1]] = float(value)
        except ValueError:
            node[keys[-1]] = value
    return out


def run(cmd: list[str]) -> tuple[int, str]:
    proc = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True)
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", type=Path, default=BASE_SPEC)
    ap.add_argument("--variants", default="base:",
                    help="tag:section.key=value,... separated by ';' or newlines")
    ap.add_argument("--cores", type=int, default=0)
    ap.add_argument("--preclean", action="store_true",
                    help="kill stale ansysedt sessions first (each one holds a licence "
                         "and steals solver cores; failed builds left five behind once)")
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args(argv)

    if args.preclean:
        r = subprocess.run(["taskkill", "/F", "/IM", "ansysedt.exe"],
                           capture_output=True, text=True)
        print(f"preclean: taskkill rc={r.returncode}", flush=True)

    base = json.loads(args.spec.read_text(encoding="utf-8"))
    rows, started = [], time.time()
    for chunk in args.variants.replace("\n", ";").split(";"):
        chunk = chunk.strip()
        if not chunk:
            continue
        tag, _, overrides = chunk.partition(":")
        tag = tag.strip() or f"v{len(rows)}"
        work = ROOT / tag
        work.mkdir(parents=True, exist_ok=True)
        spec = apply_overrides(base, overrides)
        spec_path = work / "spec.json"
        spec_path.write_text(json.dumps(spec, indent=2, ensure_ascii=False), encoding="utf-8")

        row = {"tag": tag, "overrides": overrides, "status": "building"}
        print(f"== {tag} ({overrides or 'base spec'})", flush=True)
        # §10.4 run_id + per-run directory with manifest and stage logs
        route = str(spec.get("ports", {}).get("scheme", "diff-diff")).replace("-", "")
        run_id = (f"hfss_paramchannel_{tag}_{route}_"
                  f"{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}")
        run_dir = RUNS / run_id
        (run_dir / "logs").mkdir(parents=True, exist_ok=True)
        row["run_id"] = run_id
        started_variant = time.time()
        rc, out = run([PY, str(REPO / "tools/hfss/build_diff_via_channel.py"),
                       "--spec", str(spec_path),
                       "--project", str(work / "diff_via_channel.aedt"),
                       "--out", str(work / "build.json")])
        (run_dir / "logs/build.log").write_text(out, encoding="utf-8")
        build = work / "build.json"
        if rc != 0 or not build.exists():
            row.update(status="build_failed", detail=out[-300:])
            rows.append(row)
            continue
        b = json.loads(build.read_text(encoding="utf-8"))
        # lifecycle events are also part of the run record (§8.3 "每阶段")
        events = work / "diff_via_channel.events.jsonl"
        if events.exists():
            (run_dir / "logs/events.jsonl").write_text(events.read_text(encoding="utf-8"),
                                                       encoding="utf-8")
        row["build_status"] = b.get("status")
        row["variables_count"] = len(b.get("design_variables") or {})
        row["variables"] = {k: v for k, v in list((b.get("design_variables") or {}).items())[:40]}
        if b.get("status") != "ok":
            row.update(status="build_not_ok", detail=str(b.get("error"))[:200])
            rows.append(row)
            continue

        cmd = [PY, str(REPO / "tools/hfss/solve_param_channel.py"),
               "--project", str(work / "diff_via_channel.aedt"),
               "--setup", "Setup_0to38G",
               "--s4p", str(work / "channel.s4p"),
               "--out", str(work / "run.json")]
        if args.cores:
            cmd += ["--cores", str(args.cores)]
        rc, out = run(cmd)
        (run_dir / "logs/solve.log").write_text(out, encoding="utf-8")
        run_json = work / "run.json"
        if run_json.exists():
            r = json.loads(run_json.read_text(encoding="utf-8"))
            row.update(status=r.get("status"), analyze=r.get("analyze"),
                       solve_s=r.get("solve_s"), s4p=r.get("s4p"),
                       s4p_bytes=r.get("s4p_bytes"), wall_s=r.get("wall_s"))
        else:
            row.update(status="solve_no_record", detail=out[-300:])
        # mixed-mode score: the corner table is Zdiff / SCD21 per variant, not a
        # bare s4p path. Pairs come from the spec's port scheme.
        s4p = row.get("s4p")
        if row.get("status") == "solved" and s4p and Path(s4p).exists():
            pairs = "1,2;3;4" if spec["ports"].get("scheme") == "diff-se" else "1,2;3,4"
            score = work / "score.json"
            rc_s, out_s = run([PY, str(REPO / "tools/score_channel_mixed_mode.py"),
                               "--s4p", str(s4p), "--pairs", pairs, "--out", str(score),
                               "--fcheck", str(min(20.0, float(spec["solve"]["sweep"]["stop_ghz"]))),
                               "--length-mm", str(float(spec["stackup"]["line_length_top_mm"])
                                                  + float(spec["stackup"]["line_length_bottom_mm"]))])
            (run_dir / "logs/score.log").write_text(out_s, encoding="utf-8")
            if score.exists():
                sc = json.loads(score.read_text(encoding="utf-8"))
                m = sc.get("metrics") or {}
                row.update(pairs=pairs, score=str(score), metrics=m,
                           gates=sc.get("gates"), score_verdict=sc.get("verdict"))
        # ---- §8.3 / §10.4 run manifest: status, artifacts (+sha256), metrics, env
        artifacts = []
        for rel in ("spec.json", "build.json", "run.json", "score.json", "channel.s4p"):
            p = work / rel
            if p.exists():
                artifacts.append({"path": str(p.relative_to(REPO)), "bytes": p.stat().st_size,
                                  "sha256": sha256(p)})
        manifest = {
            "schema_version": "0.1.0",
            "kind": "param_channel_run",
            "run_id": run_id,
            "timestamp": datetime.datetime.now().isoformat(timespec="seconds"),
            "backend": "hfss",
            "project": "Diff_Via_Sim",
            "route": route,
            "command": f"run_param_channel --spec {args.spec.name} --variants '{chunk}'",
            "env": env_snapshot(args.cores),
            "status": row.get("status"),
            "exit_code": 0 if row.get("status") == "solved" else 1,
            "duration_s": round(time.time() - started_variant, 1),
            "artifacts": artifacts,
            "metrics": row.get("metrics") or {},
            "gates": row.get("gates") or {},
            "notes": "logs under logs/{build,solve,score}.log; variant work dir = " + str(work.relative_to(REPO)),
        }
        (run_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2),
                                               encoding="utf-8")
        row["manifest"] = str((run_dir / "manifest.json").relative_to(REPO))
        rows.append(row)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps({"spec": str(args.spec), "cores": args.cores,
                                        "elapsed_s": round(time.time() - started, 1),
                                        "rows": rows}, indent=2, ensure_ascii=False),
                            encoding="utf-8")
        print(f"   -> {row.get('status')} s4p={row.get('s4p_bytes')} B", flush=True)

    solved = [r for r in rows if r.get("status") == "solved"]
    summary = {"schema_version": "0.1.0", "kind": "param_channel_sweep",
               "spec": str(args.spec), "cores": args.cores,
               "variants": len(rows), "solved": len(solved),
               "elapsed_s": round(time.time() - started, 1),
               "verdict": "PASS" if solved and len(solved) == len(rows) else "FAIL",
               "rows": rows}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {args.out}: {len(solved)}/{len(rows)} solved")
    return 0 if summary["verdict"] == "PASS" else 4


if __name__ == "__main__":
    raise SystemExit(main())
