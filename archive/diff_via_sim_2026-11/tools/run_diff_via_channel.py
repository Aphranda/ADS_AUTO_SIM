"""Run the differential via-channel solve and export S-parameters / TDR.

Stages
------
1. open the built project (non-graphical), relock-free
2. analyse the adaptive setup (and its interpolating sweep)
3. export the terminal Touchstone + a CSV of the differential S-parameters
4. compute TDR from Sdd11 (10 ps rise time) and write an SVG plot

The solve is long (60 mm line, 1.4 mil copper, 0-38 GHz), so every stage writes
its artefact as soon as it is available.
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

C0 = 299792458.0


# ---------------------------------------------------------------------------
# TDR
# ---------------------------------------------------------------------------


def tdr_from_s11(freq_ghz: np.ndarray, s11: np.ndarray, z0: float = 100.0,
                 rise_ps: float = 10.0, window: str = "hann") -> tuple[np.ndarray, np.ndarray]:
    """Step-response impedance from S11 (frequency domain -> time domain)."""
    f = freq_ghz * 1e9
    df = f[1] - f[0]
    n = 2 * (len(f) - 1)
    h = np.fft.irfft(s11, n=n)
    t = np.arange(n) / (n * df) * 1e9  # ns
    # impulse response -> step response, then apply rise-time filter
    step = np.cumsum(h)
    step = step / max(step[-1], 1e-30)
    sigma = rise_ps / 2.355
    dt_ns = t[1] - t[0]
    n_sig = max(1, int(8 * sigma / dt_ns))
    k = np.arange(-n_sig, n_sig + 1) * dt_ns
    kernel = np.exp(-0.5 * (k / sigma) ** 2)
    kernel /= kernel.sum()
    step_f = np.convolve(step, kernel, mode="same")
    z = z0 * (1.0 + step_f) / (1.0 - step_f + 1e-12)
    return t, z


def svg_plot(series: list[dict[str, Any]], path: Path, title: str,
             xlabel: str, ylabel: str, width: int = 900, height: int = 520) -> None:
    """Minimal dependency-free SVG line plot."""
    margin = 70
    xs = [x for s in series for x in s["x"]]
    ys = [y for s in series for y in s["y"]]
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

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" font-family="Segoe UI, Arial">',
        f'<rect width="{width}" height="{height}" fill="white"/>',
        f'<text x="{width/2}" y="30" text-anchor="middle" font-size="18">{title}</text>',
    ]
    for i in range(6):
        yv = y0 + (y1 - y0) * i / 5
        parts.append(f'<line x1="{margin}" y1="{py(yv):.1f}" x2="{width-margin}" y2="{py(yv):.1f}" '
                     f'stroke="#e6e6e6" stroke-width="1"/>')
        parts.append(f'<text x="{margin-8}" y="{py(yv)+4:.1f}" text-anchor="end" font-size="11">{yv:.2f}</text>')
    for i in range(6):
        xv = x0 + (x1 - x0) * i / 5
        parts.append(f'<text x="{px(xv):.1f}" y="{height-margin+18}" text-anchor="middle" font-size="11">{xv:.2f}</text>')
    parts.append(f'<line x1="{margin}" y1="{height-margin}" x2="{width-margin}" y2="{height-margin}" stroke="#333"/>')
    parts.append(f'<line x1="{margin}" y1="{margin}" x2="{margin}" y2="{height-margin}" stroke="#333"/>')
    parts.append(f'<text x="{width/2}" y="{height-18}" text-anchor="middle" font-size="13">{xlabel}</text>')
    parts.append(f'<text x="18" y="{height/2}" text-anchor="middle" font-size="13" '
                 f'transform="rotate(-90 18 {height/2})">{ylabel}</text>')
    colours = ["#c0392b", "#2471a3", "#1e8449", "#7d3c98"]
    for idx, s in enumerate(series):
        pts = " ".join(f"{px(x):.1f},{py(y):.1f}" for x, y in zip(s["x"], s["y"]))
        parts.append(f'<polyline points="{pts}" fill="none" stroke="{colours[idx % len(colours)]}" stroke-width="2"/>')
        lx = width - margin - 180
        ly = margin + 18 * (idx + 1)
        parts.append(f'<line x1="{lx}" y1="{ly}" x2="{lx+26}" y2="{ly}" stroke="{colours[idx % len(colours)]}" stroke-width="2"/>')
        parts.append(f'<text x="{lx+32}" y="{ly+4}" font-size="11">{s["label"]}</text>')
    parts.append("</svg>")
    path.write_text("\n".join(parts), encoding="utf-8")


# ---------------------------------------------------------------------------
# Touchstone / CSV
# ---------------------------------------------------------------------------


def parse_touchstone(path: Path) -> tuple[list[float], list[list[complex]]]:
    freqs: list[float] = []
    rows: list[list[complex]] = []
    nport = 0
    buf: list[float] = []
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.split("!")[0].strip()
        if not line:
            continue
        if line.startswith("["):
            if "Number of Ports" in line:
                nport = int("".join(ch for ch in line if ch.isdigit()) or 0)
                nport = max(nport, 1)
            continue
        if line[0].isalpha() and "=" in line:
            continue
        vals = [float(v) for v in line.replace(",", " ").split()]
        buf.extend(vals)
        need = 1 + 2 * nport * nport
        while len(buf) >= need:
            chunk, buf = buf[:need], buf[need:]
            freqs.append(chunk[0])
            m = chunk[1:]
            rows.append([complex(m[2 * i], m[2 * i + 1]) for i in range(nport * nport)])
    return freqs, rows


def sdd_from_4port(s: list[complex]) -> tuple[complex, complex]:
    """Sdd11 and Sdd21 from a 4-port single-ended (terminal) matrix."""
    # terminal order: 1=port1_T1, 2=port1_T2, 3=port2_T1, 4=port2_T2  (0-based below)
    s11, s12, s13, s14 = s[0], s[1], s[2], s[3]
    s21, s22, s23, s24 = s[4], s[5], s[6], s[7]
    s31, s32, s33, s34 = s[8], s[9], s[10], s[11]
    _ = (s13, s14, s23, s24, s33, s34)
    sdd11 = 0.5 * (s11 - s12 - s21 + s22)
    sdd21 = 0.5 * (s31 - s32 - s41 + s42)
    return sdd11, sdd21


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project", required=True, type=Path)
    ap.add_argument("--design", default="DiffViaChannel")
    ap.add_argument("--setup", default="Setup_0to38G")
    ap.add_argument("--sweep", default="Sweep_0to38G_401pt")
    ap.add_argument("--version", default="2026.1")
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--max-passes", type=int, default=None, help="override for a quick pass")
    ap.add_argument("--delta-s", type=float, default=None)
    ap.add_argument("--skip-solve", action="store_true")
    args = ap.parse_args(argv)

    from ansys.aedt.core import Hfss, settings

    settings.use_grpc_apiexec = False
    settings.desktop_launch_timeout = 600

    out_dir = args.out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    result: dict[str, Any] = {"status": "starting", "project": str(args.project)}
    started = time.monotonic()

    hfss = None
    try:
        hfss = Hfss(project=str(args.project.resolve()), design=args.design, version=args.version,
                    solution_type="Terminal", non_graphical=True, new_desktop=True,
                    close_on_exit=False, remove_lock=True)
        hfss.modeler.model_units = "mm"
        result["solution_type"] = hfss.solution_type

        if args.max_passes or args.delta_s:
            setup = hfss.get_setup(args.setup)
            if args.max_passes:
                setup.props["MaximumPasses"] = args.max_passes
            if args.delta_s:
                setup.props["MaxDeltaS"] = args.delta_s
            setup.update()
            result["setup_override"] = {"max_passes": args.max_passes, "delta_s": args.delta_s}

        if not args.skip_solve:
            t0 = time.monotonic()
            ok = hfss.analyze_setup(args.setup, use_auto_settings=False)
            result["solve_ok"] = bool(ok)
            result["solve_seconds"] = round(time.monotonic() - t0, 1)
            result["converged"] = bool(getattr(hfss, "convergence", False))
            result["passes"] = getattr(hfss, "last_adaptive_passes", None)

        # --- S-parameters ---------------------------------------------------
        try:
            quantities = hfss.post.available_report_quantities(
                solution=args.setup, report_category="Standard", context=""
            )
            result["available_quantities"] = [str(q) for q in (quantities or [])][:60]
        except Exception as exc:
            result["available_quantities"] = f"error: {exc}"

        ts_path = out_dir / "diff_via_channel.s4p"
        try:
            hfss.export_touchstone(
                setup=args.setup, sweep=args.sweep, output_file=str(ts_path),
                renorm=True, impedance=50,
            )
            result["touchstone"] = str(ts_path)
        except Exception as exc:
            result["touchstone"] = f"error: {type(exc).__name__}: {exc}"

        if Path(result.get("touchstone", "")).exists():
            freqs, rows = parse_touchstone(Path(result["touchstone"]))
            result["touchstone_points"] = len(freqs)
            result["touchstone_nports"] = int(round(math.sqrt(len(rows[0])))) if rows else 0
            if rows and len(rows[0]) >= 16:
                f_ghz = np.array(freqs) / 1e9
                sdd11, sdd21 = [], []
                for r in rows:
                    a, b = sdd_from_4port(r)
                    sdd11.append(a)
                    sdd21.append(b)
                sdd11_a = np.array(sdd11)
                sdd21_a = np.array(sdd21)
                with (out_dir / "sdd.csv").open("w", newline="", encoding="utf-8") as fp:
                    w = csv.writer(fp)
                    w.writerow(["freq_GHz", "Sdd11_dB", "Sdd21_dB"])
                    for fv, a, b in zip(f_ghz, sdd11_a, sdd21_a):
                        w.writerow([f"{fv:.4f}", f"{20*math.log10(abs(a)+1e-15):.4f}",
                                    f"{20*math.log10(abs(b)+1e-15):.4f}"])
                svg_plot(
                    [{"x": list(f_ghz), "y": [20 * math.log10(abs(v) + 1e-15) for v in sdd11_a], "label": "Sdd11"},
                     {"x": list(f_ghz), "y": [20 * math.log10(abs(v) + 1e-15) for v in sdd21_a], "label": "Sdd21"}],
                    out_dir / "sdd.svg", "Differential S-parameters", "Frequency (GHz)", "dB",
                )
                t_ns, z = tdr_from_s11(f_ghz, sdd11_a, z0=100.0)
                mask = (t_ns >= 0) & (t_ns <= 1.0)
                svg_plot([{"x": list(t_ns[mask]), "y": list(z[mask]), "label": "TDR @10 ps"}],
                         out_dir / "tdr.svg", "Differential TDR (100 ohm reference)",
                         "Time (ns)", "Impedance (ohm)")
                band = t_ns[(t_ns > 0.05) & (t_ns < 0.6)]
                zb = z[(t_ns > 0.05) & (t_ns < 0.6)]
                result["tdr"] = {
                    "z_min": round(float(zb.min()), 2),
                    "z_max": round(float(zb.max()), 2),
                    "z_mean": round(float(zb.mean()), 2),
                }
                result["sdd11_min_db"] = round(float(20 * np.log10(np.abs(sdd11_a).min() + 1e-15)), 2)
                result["sdd21_at_19ghz_db"] = round(
                    float(20 * math.log10(abs(np.interp(19.0, f_ghz, np.abs(sdd21_a))) + 1e-15)), 2
                )

        result["status"] = "ok"
    except BaseException as exc:
        result.update({"status": "failed", "error_type": type(exc).__name__, "error": str(exc),
                       "traceback": traceback.format_exc()})
    finally:
        result["elapsed_s"] = round(time.monotonic() - started, 1)
        (out_dir / "run_result.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        try:
            if hfss is not None:
                hfss.save_project()
                hfss.release_desktop(close_projects=True, close_desktop=True)
        except Exception:
            pass
        print(json.dumps({k: result.get(k) for k in (
            "status", "solve_ok", "converged", "passes", "touchstone", "tdr",
            "sdd11_min_db", "sdd21_at_19ghz_db", "elapsed_s", "error")},
            ensure_ascii=False, indent=2, default=str))
    return 0 if result.get("status") == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
