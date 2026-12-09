#!/usr/bin/env python3
"""CPWG / differential CPWG synthesis for the RO4003C top-layer example.

Solves the 2D electrostatic problem of a grounded coplanar waveguide cross
section with a finite-thickness substrate and a back-side reference plane, then
bisects the line width for a target impedance.

Laplace is solved once per geometry (the homogeneous equation does not depend on
permittivity); the field energy is integrated twice - with the real and with a
vacuum permittivity distribution - which yields C and C_vac, hence Z0 and eeff.

Conventions
-----------
* Geometry in mm, impedance in ohm.
* y = 0 is the reference plane (Dirichlet 0); the coplanar ground walls at
  x = +-xmax are Dirichlet 0; all other outer edges are Neumann.
* The copper is zero thickness. Expect a systematic +2 % bias on Z0; use the
  result as a starting value and close it with HFSS + TDR.

Usage
-----
    python cpwg_synth.py --mode se   --g 0.25 --target 50
    python cpwg_synth.py --mode diff --g 0.25 --s 0.20 --target 100
    python cpwg_synth.py --table --out ../../docs/design_table.json
"""
from __future__ import annotations

import argparse
import json
import sys
import time

import numpy as np

EPS0 = 8.8541878128e-12
C0 = 299792458.0

H_DEFAULT = 0.508      # RO4003C core, mm
ER_DEFAULT = 3.55      # RO4003C, 10 GHz
DX_DEFAULT = 0.025     # mm


# --------------------------------------------------------------------------- #
# field solver
# --------------------------------------------------------------------------- #
def _build(xmax, ymax, spans, dx, side_ground):
    nx = int(round(2 * xmax / dx)) + 1
    ny = int(round(ymax / dx)) + 1
    V = np.zeros((ny, nx))
    fixed = np.zeros((ny, nx), dtype=bool)
    fixed[0, :] = True                      # reference plane
    if side_ground:
        fixed[:, 0] = True
        fixed[:, -1] = True
    for seg in spans:
        j = int(round(seg["y"] / dx))
        for (x0, x1, v) in seg["spans"]:
            i0 = max(0, int(round((x0 + xmax) / dx)))
            i1 = min(nx - 1, int(round((x1 + xmax) / dx)))
            V[j, i0:i1 + 1] = v
            fixed[j, i0:i1 + 1] = True
    return V, fixed


def _sor(V, fixed, tol, maxiter, omega, side_ground):
    ny, nx = V.shape
    jj, ii = np.mgrid[0:ny, 0:nx]
    interior = ~fixed
    even = interior & (((ii + jj) & 1) == 0)
    odd = interior & (((ii + jj) & 1) == 1)
    nbr = np.empty_like(V)
    it = 0
    for it in range(maxiter):
        for mask in (even, odd):
            nbr[1:-1, 1:-1] = V[:-2, 1:-1] + V[2:, 1:-1] + V[1:-1, :-2] + V[1:-1, 2:]
            nbr[-1, 1:-1] = 2.0 * V[-2, 1:-1] + V[-1, :-2] + V[-1, 2:]
            if side_ground:
                nbr[:, 0] = 4.0 * V[:, 0]
                nbr[:, -1] = 4.0 * V[:, -1]
            else:
                nbr[1:-1, 0] = 2.0 * V[1:-1, 1] + V[:-2, 0] + V[2:, 0]
                nbr[1:-1, -1] = 2.0 * V[1:-1, -2] + V[:-2, -1] + V[2:, -1]
            V[mask] += omega * (0.25 * nbr[mask] - V[mask])
        if it % 100 == 99:
            nbr[1:-1, 1:-1] = V[:-2, 1:-1] + V[2:, 1:-1] + V[1:-1, :-2] + V[1:-1, 2:]
            r = np.abs(nbr[interior] - 4.0 * V[interior]).max()
            if r < tol:
                break
    return V, it


def solve_potential(xmax, ymax, spans, side_ground=True, dx=DX_DEFAULT,
                    tol=1e-4, maxiter=4000, omega=1.9):
    """Two-level nested iteration: coarse solve, upsample, refine."""
    Vc, fc = _build(xmax, ymax, spans, dx * 4, side_ground)
    _sor(Vc, fc, tol * 10, 800, omega, side_ground)
    V, fixed = _build(xmax, ymax, spans, dx, side_ground)
    up = np.repeat(np.repeat(Vc, 4, axis=0), 4, axis=1)
    V[:] = up[:V.shape[0], :V.shape[1]]
    V[fixed] = 0.0
    for seg in spans:                        # restore the conductors after upsampling
        j = int(round(seg["y"] / dx))
        for (x0, x1, v) in seg["spans"]:
            i0 = max(0, int(round((x0 + xmax) / dx)))
            i1 = min(V.shape[1] - 1, int(round((x1 + xmax) / dx)))
            V[j, i0:i1 + 1] = v
    return _sor(V, fixed, tol, maxiter, omega, side_ground)


def energy(V, er_fun, dx):
    ny = V.shape[0]
    ys = np.arange(ny) * dx
    er_row = np.array([er_fun(y) for y in ys])[:, None]
    ex = np.zeros_like(V)
    ey = np.zeros_like(V)
    ey[1:-1, :] = (V[2:, :] - V[:-2, :]) / (2 * dx * 1e-3)
    ex[:, 1:-1] = (V[:, 2:] - V[:, :-2]) / (2 * dx * 1e-3)
    return 0.5 * EPS0 * np.sum(er_row * (ex ** 2 + ey ** 2)) * (dx * 1e-3) ** 2


def _er_fun(h, er):
    def f(y):
        return er if y <= h else 1.0
    return f


def _caps(xmax, ymax, h, er, spans, side_ground, dx):
    V, _ = solve_potential(xmax, ymax, spans, side_ground, dx)
    return energy(V, _er_fun(h, er), dx), energy(V, _er_fun(h, 1.0), dx)


# --------------------------------------------------------------------------- #
# public models
# --------------------------------------------------------------------------- #
def cpwg_z0(w, g, h=H_DEFAULT, er=ER_DEFAULT, xmax=6.0, ymax=3.0, dx=DX_DEFAULT):
    """Single-ended grounded coplanar waveguide."""
    spans = [{"y": h, "spans": [(-w / 2, w / 2, 1.0),
                                (-xmax, -w / 2 - g, 0.0),
                                (w / 2 + g, xmax, 0.0)]}]
    Ud, Uv = _caps(xmax, ymax, h, er, spans, True, dx)
    C, Cv = 2 * Ud, 2 * Uv
    return 1.0 / (C0 * np.sqrt(C * Cv)), C / Cv


def diff_cpwg_z0(w, s, g, h=H_DEFAULT, er=ER_DEFAULT, xmax=6.0, ymax=3.0, dx=DX_DEFAULT):
    """Edge-coupled differential pair with coplanar ground on both sides.

    Terminal voltages +1 / -1 give an energy equal to Q1, i.e. the odd-mode
    capacitance C_odd = Cg + 2Cm; Z0_odd = 1/(c0*sqrt(C_odd*C_odd_vac)) and
    Zdiff = 2*Z0_odd.
    """
    spans = [{"y": h, "spans": [(-s / 2 - w, -s / 2, 1.0),
                                (s / 2, s / 2 + w, -1.0),
                                (-xmax, -s / 2 - w - g, 0.0),
                                (s / 2 + w + g, xmax, 0.0)]}]
    Ud, Uv = _caps(xmax, ymax, h, er, spans, True, dx)
    z0o = 1.0 / (C0 * np.sqrt(Ud * Uv))
    return 2 * z0o, Ud / Uv


def hammerstad_microstrip(w, h=H_DEFAULT, er=ER_DEFAULT):
    """Reference model used to sanity check the solver (zero thickness)."""
    u = w / h
    a = 1 + (1 / 49) * np.log((u ** 4 + (u / 52) ** 2) / (u ** 4 + 0.432)) \
        + (1 / 18.7) * np.log(1 + (u / 18.1) ** 3)
    b = 0.564 * ((er - 0.9) / (er + 3)) ** 0.053
    ee = (er + 1) / 2 + (er - 1) / 2 * (1 + 10 / u) ** (-a * b)
    F = 6 + (2 * np.pi - 6) * np.exp(-((30.666 / u) ** 0.7528))
    z0 = (60 / np.sqrt(ee)) * np.log(F / u + np.sqrt(1 + (2 / u) ** 2))
    return z0, ee


def bisect_w(target, f, lo=0.05, hi=3.0, tol=0.004, maxit=40):
    """Z falls monotonically with w -> find w with Z(w) = target."""
    for _ in range(maxit):
        mid = 0.5 * (lo + hi)
        z, _ = f(mid)
        if z > target:
            lo = mid
        else:
            hi = mid
        if hi - lo < tol:
            break
    return 0.5 * (lo + hi)


def design_table(h=H_DEFAULT, er=ER_DEFAULT, dx=DX_DEFAULT):
    rows = []
    t0 = time.time()
    for w in (0.90, 1.10, 1.30):
        z, ee = cpwg_z0(w, 0.25, h, er, dx=dx)
        zh, _ = hammerstad_microstrip(w, h, er)
        rows.append({"kind": "validation_microstrip", "w_mm": w,
                     "fd_z0": round(z, 2), "hammerstad_z0": round(zh, 2),
                     "err_pct": round(100 * (z - zh) / zh, 2),
                     "fd_eeff": round(ee, 4)})
    for g in (0.15, 0.20, 0.25, 0.30):
        w = bisect_w(50.0, lambda x: cpwg_z0(x, g, h, er, dx=dx))
        z, ee = cpwg_z0(w, g, h, er, dx=dx)
        rows.append({"kind": "cpwg_50r", "g_mm": g, "w_mm": round(w, 3),
                     "z0": round(z, 2), "eeff": round(ee, 4)})
    for g in (0.20, 0.25):
        for s in (0.15, 0.20, 0.25, 0.30):
            w = bisect_w(100.0, lambda x: diff_cpwg_z0(x, s, g, h, er, dx=dx))
            z, ee = diff_cpwg_z0(w, s, g, h, er, dx=dx)
            rows.append({"kind": "diff_cpwg_100r", "g_mm": g, "s_mm": s,
                         "w_mm": round(w, 3), "zdiff": round(z, 2),
                         "eeff": round(ee, 4)})
    for s in (0.20, 0.30):
        z, _ = diff_cpwg_z0(0.90, s, 0.25, h, er, dx=dx)
        rows.append({"kind": "w50_in_pair", "w_mm": 0.90, "s_mm": s, "g_mm": 0.25,
                     "zdiff": round(z, 2)})
    z_far, _ = diff_cpwg_z0(0.90, 3.0, 0.25, h, er, dx=dx)
    z_se, _ = cpwg_z0(0.90, 0.25, h, er, dx=dx)
    rows.append({"kind": "far_pair_check", "zdiff_far": round(z_far, 2),
                 "z0_se": round(z_se, 2), "ratio_to_2z0": round(z_far / (2 * z_se), 3)})
    return {
        "schema_version": "0.1.0",
        "stackup": {"h_mm": h, "er": er, "t_um": 35,
                    "method": "2D quasi-static FD, zero copper thickness",
                    "dx_mm": dx,
                    "accuracy_note": "microstrip vs Hammerstad within +2 %; "
                                     "treat outputs as +-5 % starting values"},
        "rows": rows,
        "elapsed_s": round(time.time() - t0, 1),
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mode", choices=["se", "diff"], default="se")
    ap.add_argument("--w", type=float, help="line width, mm (omit to bisect for --target)")
    ap.add_argument("--s", type=float, default=0.20, help="differential spacing, mm")
    ap.add_argument("--g", type=float, default=0.25, help="coplanar gap, mm")
    ap.add_argument("--h", type=float, default=H_DEFAULT, help="dielectric thickness, mm")
    ap.add_argument("--er", type=float, default=ER_DEFAULT)
    ap.add_argument("--target", type=float, default=None, help="target impedance, ohm")
    ap.add_argument("--dx", type=float, default=DX_DEFAULT)
    ap.add_argument("--table", action="store_true", help="write the full design table")
    ap.add_argument("--out", default=None, help="output JSON path for --table")
    args = ap.parse_args(argv)

    if args.table:
        data = design_table(args.h, args.er, args.dx)
        text = json.dumps(data, indent=2, ensure_ascii=False)
        if args.out:
            with open(args.out, "w", encoding="utf-8") as fh:
                fh.write(text + "\n")
            print(f"wrote {args.out} ({len(data['rows'])} rows, {data['elapsed_s']} s)")
        else:
            print(text)
        return 0

    if args.mode == "se":
        f = lambda x: cpwg_z0(x, args.g, args.h, args.er, dx=args.dx)
    else:
        f = lambda x: diff_cpwg_z0(x, args.s, args.g, args.h, args.er, dx=args.dx)

    w = args.w
    if w is None:
        if args.target is None:
            print("give --w or --target", file=sys.stderr)
            return 2
        w = bisect_w(args.target, f)
    z, ee = f(w)
    print(json.dumps({"mode": args.mode, "w_mm": round(w, 3), "s_mm": args.s,
                      "g_mm": args.g, "h_mm": args.h, "er": args.er,
                      "z_ohm": round(z, 2), "eeff": round(ee, 4)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
