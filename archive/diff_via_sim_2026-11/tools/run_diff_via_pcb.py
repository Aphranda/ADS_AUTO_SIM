"""Create 4 edge ports on the PCB via channel, solve, and plot 4 S-parameters.

Ports (one per differential conductor end):
    P1a / P1b  -> ETCH_TOP traces at x = 0
    P2a / P2b  -> ETCH_BOTTOM traces at x = 60 mm

Mixed-mode S-parameters are derived from the 4-port single-ended matrix:
    Sdd11 = 0.5 (S11 - S12 - S21 + S22)
    Sdd21 = 0.5 (S31 - S32 - S41 + S42)
    Scc11 = 0.5 (S11 + S12 + S21 + S22)
    Scd21 = 0.5 (S31 - S32 + S41 - S42)
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
import time
import traceback
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from simads.hfss.aedt_startup import apply_grpc_startup_compat  # noqa: E402

apply_grpc_startup_compat()

import numpy as np  # noqa: E402


# ---------------------------------------------------------------------------
# plotting
# ---------------------------------------------------------------------------


def svg_curve(xs: list[float], ys: list[float], path: Path, title: str,
              xlabel: str = "Frequency (GHz)", ylabel: str = "dB",
              width: int = 880, height: int = 500) -> None:
    margin = 78
    x0, x1 = min(xs), max(xs)
    y0, y1 = min(ys), max(ys)
    if y1 - y0 < 1e-9:
        y1 = y0 + 1.0
    pad = (y1 - y0) * 0.08
    y0 -= pad
    y1 += pad

    def px(x: float) -> float:
        return margin + (x - x0) / (x1 - x0) * (width - 2 * margin)

    def py(y: float) -> float:
        return height - margin - (y - y0) / (y1 - y0) * (height - 2 * margin)

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" font-family="Segoe UI, Arial">',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        f'<text x="{width/2}" y="32" text-anchor="middle" font-size="19" fill="#111">{title}</text>',
    ]
    for i in range(6):
        yv = y0 + (y1 - y0) * i / 5
        out.append(f'<line x1="{margin}" y1="{py(yv):.1f}" x2="{width-margin}" y2="{py(yv):.1f}" stroke="#e8e8e8"/>')
        out.append(f'<text x="{margin-10}" y="{py(yv)+4:.1f}" text-anchor="end" font-size="11" fill="#444">{yv:.1f}</text>')
    for i in range(7):
        xv = x0 + (x1 - x0) * i / 6
        out.append(f'<text x="{px(xv):.1f}" y="{height-margin+18}" text-anchor="middle" font-size="11" fill="#444">{xv:.0f}</text>')
    out.append(f'<line x1="{margin}" y1="{height-margin}" x2="{width-margin}" y2="{height-margin}" stroke="#333"/>')
    out.append(f'<line x1="{margin}" y1="{margin}" x2="{margin}" y2="{height-margin}" stroke="#333"/>')
    out.append(f'<text x="{width/2}" y="{height-20}" text-anchor="middle" font-size="13" fill="#222">{xlabel}</text>')
    out.append(f'<text x="20" y="{height/2}" text-anchor="middle" font-size="13" fill="#222" '
               f'transform="rotate(-90 20 {height/2})">{ylabel}</text>')
    pts = " ".join(f"{px(x):.1f},{py(y):.1f}" for x, y in zip(xs, ys))
    out.append(f'<polyline points="{pts}" fill="none" stroke="#c0392b" stroke-width="2.2"/>')
    out.append("</svg>")
    path.write_text("\n".join(out), encoding="utf-8")


def parse_touchstone(path: Path) -> tuple[np.ndarray, np.ndarray, int]:
    freqs: list[float] = []
    rows: list[list[complex]] = []
    nport = 0
    buf: list[float] = []
    for raw in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.split("!")[0].strip()
        if not line:
            continue
        if line.startswith("["):
            if "Number of Ports" in line:
                digits = "".join(ch for ch in line if ch.isdigit())
                nport = int(digits) if digits else 0
            continue
        if line[0].isalpha() and "=" in line:
            continue
        buf.extend(float(v) for v in line.replace(",", " ").split())
        need = 1 + 2 * nport * nport
        while len(buf) >= need:
            chunk, buf = buf[:need], buf[need:]
            freqs.append(chunk[0])
            m = chunk[1:]
            rows.append([complex(m[2 * i], m[2 * i + 1]) for i in range(nport * nport)])
    return np.array(freqs) / 1e9, np.array(rows, dtype=complex), nport


def db(values: np.ndarray) -> np.ndarray:
    return 20.0 * np.log10(np.abs(values) + 1e-15)


# ---------------------------------------------------------------------------
# ports
# ---------------------------------------------------------------------------


def _edge_midpoint(prim: Any, edge_index: int) -> tuple[float, float]:
    edge = prim.edges[edge_index]
    pts = edge.vertices
    xs = [p.position[0] for p in pts.coordinates] if hasattr(pts, "coordinates") else []
    return (0.0, 0.0)


def create_ports(app: Any, desired: list[dict[str, Any]]) -> list[dict[str, Any]]:
    created: list[dict[str, Any]] = []
    for spec in desired:
        name = spec["name"]
        prim_name = spec["primitive"]
        prim = app.modeler[prim_name]
        best_idx, best_delta = None, 1e9
        target_x = spec["x_mm"]
        for idx in range(len(prim.edges)):
            edge = prim.edges[idx]
            try:
                mid = edge.midpoint
                mx = float(mid[0])
            except Exception:
                continue
            delta = abs(mx - target_x)
            if delta < best_delta:
                best_idx, best_delta = idx, delta
        if best_idx is None:
            created.append({"name": name, "ok": False, "reason": "no edge found"})
            continue
        port = app.create_edge_port(
            assignment=prim_name,
            edge_number=best_idx,
            is_circuit_port=False,
            is_wave_port=True,
        )
        created.append({
            "name": name, "primitive": prim_name, "edge": best_idx,
            "edge_x_delta_mm": round(best_delta, 6),
            "ok": bool(port),
            "actual_name": getattr(port, "name", None),
        })
    return created


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project", type=Path, required=True)
    ap.add_argument("--design", default="DiffViaPCB")
    ap.add_argument("--setup", default="Setup_0to38G")
    ap.add_argument("--sweep", default="Sweep_0to38G_401pt")
    ap.add_argument("--version", default="2026.1")
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--max-passes", type=int, default=6)
    ap.add_argument("--delta-s", type=float, default=0.02)
    ap.add_argument("--points", type=int, default=201)
    ap.add_argument("--skip-solve", action="store_true")
    args = ap.parse_args(argv)

    from ansys.aedt.core import Hfss3dLayout, settings

    settings.use_grpc_apiexec = False
    settings.desktop_launch_timeout = 600

    out_dir = args.out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    result: dict[str, Any] = {"status": "starting"}
    started = time.monotonic()
    app = None
    try:
        app = Hfss3dLayout(project=str(args.project.resolve()), design=args.design,
                           version=args.version, non_graphical=True, new_desktop=True,
                           close_on_exit=False, remove_lock=True)
        result["existing_ports"] = list(app.port_list)

        if not app.port_list:
            # AEDT 3D Layout rectangle edge order: 0=bottom, 1=right, 2=top, 3=left
            desired = [
                ("P1a", "trace_top_a", 3),
                ("P1b", "trace_top_b", 3),
                ("P2a", "trace_bottom_a", 1),
                ("P2b", "trace_bottom_b", 1),
            ]
            made = []
            for name, prim, edge in desired:
                before = set(app.port_list)
                app.modeler.oeditor.CreateEdgePort([
                    "NAME:Contents",
                    "edge:=", ["et:=", "pe", "prim:=", prim, "edge:=", edge],
                    "circuit:=", False, "btype:=", 0,
                ])
                new = list(set(app.port_list) - before)
                if new:
                    try:
                        app.modeler.oeditor.ChangeProperty([
                            "NAME:AllTabs",
                            ["NAME:Geometry3DAttributeTab", ["NAME:PropServers", f"Excitations:{new[0]}"],
                             ["NAME:ChangedProps", ["NAME:Name", "Value:=", name]]],
                        ])
                    except Exception:
                        pass
                made.append({"name": name, "primitive": prim, "edge": edge, "port": new})
            result["ports_created"] = made
        result["ports_after"] = list(app.port_list)

        app.save_project()

        if not args.skip_solve:
            try:
                setup = app.get_setup(args.setup)
                setup.props["MaximumPasses"] = args.max_passes
                setup.props["MaxDeltaS"] = args.delta_s
                setup.update()
                result["setup_override"] = {"max_passes": args.max_passes, "delta_s": args.delta_s}
            except Exception as exc:
                result["setup_override"] = f"error: {exc}"
            t0 = time.monotonic()
            ok = app.analyze_setup(args.setup)
            result["solve_ok"] = bool(ok)
            result["solve_seconds"] = round(time.monotonic() - t0, 1)

        ts = out_dir / "diff_via_pcb.s4p"
        app.export_touchstone(args.setup, args.sweep, str(ts))
        result["touchstone"] = str(ts)

        f_ghz, s, nport = parse_touchstone(ts)
        result["nports"] = nport
        result["points"] = int(len(f_ghz))
        if nport == 4:
            s11, s12, s13, s14 = s[:, 0], s[:, 1], s[:, 2], s[:, 3]
            s21, s22, s31, s32 = s[:, 4], s[:, 5], s[:, 8], s[:, 9]
            s41, s42 = s[:, 12], s[:, 13]
            curves = {
                "Sdd11": 0.5 * (s11 - s12 - s21 + s22),
                "Sdd21": 0.5 * (s31 - s32 - s41 + s42),
                "Scc11": 0.5 * (s11 + s12 + s21 + s22),
                "Scd21": 0.5 * (s31 - s32 + s41 - s42),
            }
            with (out_dir / "mixed_mode.csv").open("w", newline="", encoding="utf-8") as fp:
                w = csv.writer(fp)
                w.writerow(["freq_GHz"] + list(curves))
                for i, fv in enumerate(f_ghz):
                    w.writerow([f"{fv:.4f}"] + [f"{db(v[i]):.4f}" for v in curves.values()])
            for name, data in curves.items():
                svg_curve(list(f_ghz), list(db(data)), out_dir / f"{name.lower()}.svg",
                          f"{name} — 60 mm differential via channel")
            result["summary"] = {
                name: {
                    "min_db": round(float(db(v).min()), 2),
                    "at_19ghz_db": round(float(np.interp(19.0, f_ghz, db(v))), 2),
                }
                for name, v in curves.items()
            }
        result["status"] = "ok"
    except BaseException as exc:
        result.update({"status": "failed", "error_type": type(exc).__name__,
                       "error": str(exc), "traceback": traceback.format_exc()})
    finally:
        result["elapsed_s"] = round(time.monotonic() - started, 1)
        (out_dir / "run_result.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        try:
            if app is not None:
                app.save_project()
                app.release_desktop(close_projects=True, close_desktop=True)
        except Exception:
            pass
        print(json.dumps({k: result.get(k) for k in
                          ("status", "existing_ports", "ports_created", "ports_after",
                           "solve_ok", "solve_seconds", "nports", "points", "summary",
                           "elapsed_s", "error")}, ensure_ascii=False, indent=2, default=str))
    return 0 if result.get("status") == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
