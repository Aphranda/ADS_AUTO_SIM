#!/usr/bin/env python3
"""Solve + export one setup in an isolated process.

Why a separate process: ``app.analyze()`` runs inside a C extension that holds the
GIL, so a thread-based timeout cannot interrupt it (R27). Running the whole
solve here lets the parent kill the process on wall-clock time.

Usage (parent normally calls this, but it is runnable by hand):
    python -m simads.hfss.solve_once --project a.aedt --design BL --setup S20 \
        --sweep SwS20 --s4p out.s4p --out result.json
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
from pathlib import Path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", type=Path, required=True)
    ap.add_argument("--design", default="BL")
    ap.add_argument("--setup", default="S20")
    ap.add_argument("--sweep", default="SwS20")
    ap.add_argument("--s4p", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--version", default="2026.1")
    ap.add_argument("--no-export", action="store_true")
    args = ap.parse_args(argv)

    result = {"schema_version": "0.1.0", "kind": "solve_once", "status": "starting",
              "project": str(args.project), "pid": __import__("os").getpid(),
              "started_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}

    def flush() -> None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False, default=str),
                            encoding="utf-8")

    flush()
    from simads.hfss import layout_ops

    try:
        with layout_ops.open_layout(args.project, args.design, version=args.version) as app:
            result["port_list"] = list(app.port_list)
            flush()
            t0 = time.time()
            ok = bool(app.analyze(args.setup))
            result["analyze"] = ok
            result["solve_s"] = round(time.time() - t0, 1)
            result["status"] = "solved" if ok else "solve_failed"
            flush()
            try:
                app.save_project()
            except Exception as exc:
                result["save_error"] = f"{type(exc).__name__}: {exc}"
            if ok and not args.no_export:
                exported = layout_ops.export(app, args.setup, args.sweep, args.s4p)
                result.update(exported)
                result["s4p"] = str(args.s4p) if args.s4p.exists() else None
                result["status"] = "exported" if result["s4p"] else "export_failed"
            flush()
    except BaseException as exc:
        result.update({"status": "failed", "error": f"{type(exc).__name__}: {exc}",
                       "traceback": traceback.format_exc()})
    flush()
    print(json.dumps({k: result.get(k) for k in ("status", "solve_s", "s4p", "error")},
                     ensure_ascii=False))
    return 0 if result["status"] in ("solved", "exported", "solve_failed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
