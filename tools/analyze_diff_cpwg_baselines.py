#!/usr/bin/env python3
"""Compare uniform CPWG coupons and the original V7 transition sweeps."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from plot_diff_cpwg_results import STYLES, impedance_step, load_traces, np, plt
from score_diff_cpwg import mixed_mode, read_touchstone


def db(response):
    return 20 * np.log10(np.maximum(np.abs(response), 1e-15))


def coupon(path, ports):
    text = path.read_text(encoding="utf-8")
    actual = re.findall(r"^! Port\[\d+\]\s*=\s*(\S+)\s*$", text, re.M)
    if actual != ports or not re.search(r"^# GHz S MA R 50(?:\.0+)?\s*$", text, re.M | re.I):
        raise ValueError(f"Unexpected HFSS port mapping or Touchstone format in {path}")
    if len(ports) == 4:
        frequency, matrices = read_touchstone(path)
        matrix = np.array([mixed_mode(s) for s in matrices])[:, :2, :2]
    else:
        # HFSS Touchstone 1.x S2P uses S11, S21, S12, S22 on each row.
        rows = np.loadtxt(path, comments=("!", "#"))
        frequency = rows[:, 0]
        values = rows[:, 1::2] * np.exp(1j * np.deg2rad(rows[:, 2::2]))
        matrix = values.reshape(-1, 2, 2).transpose(0, 2, 1)
    if len(frequency) != 41 or not np.allclose(frequency, np.linspace(1, 10, 41)) or not np.all(np.isfinite(matrix)):
        raise ValueError(f"Expected 41 finite points on the V7 1-10 GHz grid in {path}")
    return np.asarray(frequency), matrix


def apparent_z0(matrix, reference):
    # For a uniform two-port, Z0=sqrt(B/C). Near n*180 degrees both B and C
    # approach zero, so the ratio is ill-conditioned. Leave those points blank.
    s11, s12, s21, s22 = matrix[:, 0, 0], matrix[:, 0, 1], matrix[:, 1, 0], matrix[:, 1, 1]
    b_norm = ((1 + s11) * (1 + s22) - s12 * s21) / (2 * s21)
    c_norm = ((1 - s11) * (1 - s22) - s12 * s21) / (2 * s21)
    good = (np.abs(b_norm) >= 0.2) & (np.abs(c_norm) >= 0.2)
    z0 = np.full(len(matrix), np.nan)
    z0[good] = reference * np.sqrt(b_norm[good] / c_norm[good]).real
    return z0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True, help="V7 transition run containing the baselines subdirectory")
    parser.add_argument("--baseline-dir", type=Path, default=None, help="Override baseline coupon directory")
    parser.add_argument("--transition-dir", type=Path, default=None, help="Override V7 straight/taper directory")
    parser.add_argument("--cild-parameters", type=Path, default=None, help="ADS CILD parameters JSON")
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    baseline_dir = args.baseline_dir or args.run_dir / "baselines"
    transition_dir = args.transition_dir or args.run_dir
    args.out_dir.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"svg.fonttype": "none", "axes.spines.top": False, "axes.spines.right": False})
    fig, axes = plt.subplots(2, 3, figsize=(14, 7), sharex=True, layout="constrained")
    fig.suptitle("ADS CILD dimensions vs HFSS CPWG coupons | 1-10 GHz | No fanout or launch pads", fontweight="bold")
    fig.supxlabel("Frequency (GHz)")
    tdr, time_axes = plt.subplots(1, 2, figsize=(12, 4), layout="constrained")
    tdr.suptitle("V7 band-limited TDR | 0-1 GHz extrapolated, Kaiser window, above 10 GHz zero", fontweight="bold")
    data = {"baseline": {}, "transition": {}}
    for row, (key, ref, ports, ext) in enumerate((
        ("differential", 100, ["P1_T1", "P1_T2", "P2_T1", "P2_T2"], "s4p"),
        ("single_ended", 50, ["P1", "P2"], "s2p"),
    )):
        path = baseline_dir / key / f"diff_cpwg_tlf50_v007_baseline_{key}_cild_1to10G.{ext}"
        f, s = coupon(path, ports)
        z0 = apparent_z0(s, ref)
        region = z0[(f <= 3) & np.isfinite(z0)]
        if not region.size:
            raise ValueError(f"No well-conditioned Z0 samples in the 1-3 GHz reporting range: {path}")
        cild_frequency = 10.0 if key == "differential" else 1.0
        target_index = int(np.argmin(np.abs(f - cild_frequency)))
        data["baseline"][key] = {"sample_count": len(f), "start_ghz": f[0], "stop_ghz": f[-1], "ports": ports,
            "reference_ohm": ref, "z0_apparent_1to3g_median_ohm": float(np.median(region)),
            "z0_apparent_1to3g_min_ohm": float(np.min(region)), "z0_apparent_1to3g_max_ohm": float(np.max(region)),
            "cild_target_frequency_ghz": cild_frequency,
            "hfss_apparent_z0_at_cild_frequency_ohm": float(z0[target_index]) if np.isfinite(z0[target_index]) else None,
            "s11_worst_db": float(db(s[:, 0, 0]).max()), "s21_at_10ghz_db": float(db(s[-1, 1, 0]))}
        mode = "Differential" if row == 0 else "Single-ended"
        for ax, trace, title, unit in zip(axes[row], (db(s[:, 0, 0]), db(s[:, 1, 0]), z0),
            ("input reflection", "through transmission", "apparent Z0 (B/C)"), ("dB", "dB", "Ohms")):
            ax.plot(f, trace, color="#287b6d", lw=1.8)
            ax.set(title=f"{mode} {title}", ylabel=unit, xlim=(1, 10))
            ax.grid(alpha=0.25)
        axes[row, 2].axhline(ref, color="#777777", ls=":", label=f"{ref} ohm target")
        axes[row, 2].legend()
        ax = time_axes[row]
        t, z = impedance_step(f, s[:, 0, 0], ref)
        ax.plot(t, z, color="#287b6d", lw=1.8, label="uniform coupon")
        ax.axhline(ref, color="#777777", ls=":", label=f"{ref} ohm reference")
        ax.set(title="Differential input D1" if row == 0 else "Single-ended: coupon P1 / transition P2",
               xlim=(-0.25, 0.8), xlabel="Time (ns)", ylabel="Impedance (ohms)")
        ax.grid(alpha=0.25)

    for variant in ("straight", "taper"):
        f, s = load_traces(transition_dir / variant / f"diff_cpwg_tlf50_v007_{variant}_1to10G.s4p")
        for ax, reflection, ref in zip(time_axes, ("sdd11", "s33"), (100, 50)):
            t, z = impedance_step(f, s[reflection], ref)
            ax.plot(t, z, **STYLES[variant], lw=1.7, label=variant)
        delivered = np.abs(s["sp2d1"])**2 + np.abs(s["sp3d1"])**2
        reflected = np.abs(s["sdd11"])**2 + np.abs(s["scd11"])**2
        worst, mid = np.argmax(db(s["sdd11"])), np.argmin(np.abs(f - 3.925))
        data["transition"][variant] = {"midband_ghz": f[mid], "sdd11_midband_db": float(db(s["sdd11"][mid])),
            "s33_midband_db": float(db(s["s33"][mid])), "output_power_midband_db": float(10 * np.log10(delivered[mid])),
            "unaccounted_power_midband_fraction": float(1 - delivered[mid] - reflected[mid]),
            "sdd11_worst_db": float(db(s["sdd11"][worst])), "sdd11_worst_at_ghz": f[worst],
            "output_power_equal_frequency_sample_average_db": float(10 * np.log10(delivered.mean()))}
    for ax in time_axes:
        ax.legend(loc="best")
    fig.savefig(args.out_dir / "baseline_s_parameters.svg")
    tdr.savefig(args.out_dir / "baseline_transition_tdr.svg")
    if args.cild_parameters:
        data["ads_cild"] = json.loads(args.cild_parameters.read_text(encoding="utf-8-sig"))
    (args.out_dir / "summary.json").write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
