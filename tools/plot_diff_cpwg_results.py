#!/usr/bin/env python3
"""Plot straight/taper CPWG comparisons from 50-ohm S4P exports.

Input port order is P1_T1 (+), P1_T2 (-), P2, P3. The S-parameter figure
uses the simulated band. The TDR figure uses a DC extrapolation and a
high-frequency taper, so it is a band-limited impedance estimate.
"""

from __future__ import annotations

import argparse
from fractions import Fraction
import math
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator

from score_diff_cpwg import read_touchstone


S_PANELS = (
    ("sdd11", "Sdd11 | Differential input reflection"),
    ("scc11", "Scc11 | Input common-mode reflection"),
    ("scd11", "Scd11 | Differential-to-common conversion at P1"),
    ("sdc11", "Sdc11 | Common-to-differential conversion at P1"),
    ("sp2d1", "S(P2,D1) | Differential drive to P2"),
    ("sp3d1", "S(P3,D1) | Differential drive to P3"),
    ("s11", "S11 | P1_T1 single-ended reflection"),
    ("s22", "S22 | P1_T2 single-ended reflection"),
    ("s33", "S33 | P2 single-ended reflection"),
    ("s44", "S44 | P3 single-ended reflection"),
    ("s31", "S31 | P1_T1 to P2"),
    ("s32", "S32 | P1_T2 to P2"),
    ("s41", "S41 | P1_T1 to P3"),
    ("s42", "S42 | P1_T2 to P3"),
)
TDR_PANELS = (
    ("sdd11", "Sdd11 | Differential input", 100.0),
    ("s11", "S11 | P1_T1 single-ended input", 50.0),
    ("s22", "S22 | P1_T2 single-ended input", 50.0),
    ("s33", "S33 | P2 single-ended output", 50.0),
    ("s44", "S44 | P3 single-ended output", 50.0),
)
STYLES = {
    "straight": {"color": "#235da8", "linestyle": "-"},
    "taper": {"color": "#a34420", "linestyle": "--"},
}


def load_traces(path: Path) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    freqs, matrices = read_touchstone(path)
    frequency = np.asarray(freqs)
    s = np.asarray(matrices)
    if len(frequency) < 2 or not np.all(np.isfinite(frequency)) or not np.all(np.isfinite(s)):
        raise ValueError(f"expected at least two finite S4P samples in {path}")
    # The layout is a mixed 4-port: ports 1/2 are one differential pair,
    # while ports 3 and 4 are independent single-ended outputs (not a pair).
    transform = np.asarray([
        [1.0, -1.0, 0.0, 0.0],
        [1.0,  1.0, 0.0, 0.0],
        [0.0,  0.0, np.sqrt(2.0), 0.0],
        [0.0,  0.0, 0.0, np.sqrt(2.0)],
    ]) / np.sqrt(2.0)
    mm = np.asarray([transform @ matrix @ transform.T for matrix in matrices])
    return frequency, {
        "sdd11": mm[:, 0, 0],
        "scc11": mm[:, 1, 1],
        "scd11": mm[:, 1, 0],
        "sdc11": mm[:, 0, 1],
        "sp2d1": mm[:, 2, 0],
        "sp3d1": mm[:, 3, 0],
        "s11": s[:, 0, 0],
        "s22": s[:, 1, 1],
        "s33": s[:, 2, 2],
        "s44": s[:, 3, 3],
        "s31": s[:, 2, 0],
        "s32": s[:, 2, 1],
        "s41": s[:, 3, 0],
        "s42": s[:, 3, 1],
    }


def impedance_step(
    frequency: np.ndarray, reflection: np.ndarray, reference_ohms: float
) -> tuple[np.ndarray, np.ndarray]:
    spacing = frequency[1] - frequency[0]
    if frequency[0] < 0 or spacing <= 0 or not np.allclose(np.diff(frequency), spacing):
        raise ValueError("TDR requires an increasing, uniformly spaced frequency grid")
    # Derive the finest decimal frequency quantum shared by the sweep start
    # and spacing. For a 1?10 GHz / 41-point sweep, df=0.225 GHz and the
    # common quantum is 0.025 GHz, allowing measured points to land on FFT bins.
    start_fraction = Fraction(str(float(frequency[0]))).limit_denominator(1_000_000)
    step_fraction = Fraction(str(float(spacing))).limit_denominator(1_000_000)
    denominator = math.lcm(start_fraction.denominator, step_fraction.denominator)
    start_units = start_fraction.numerator * (denominator // start_fraction.denominator)
    step_units = step_fraction.numerator * (denominator // step_fraction.denominator)
    base_spacing = math.gcd(abs(start_units), abs(step_units)) / denominator
    bins = np.rint(frequency / base_spacing).astype(int)
    if not np.allclose(bins * base_spacing, frequency, rtol=1e-9, atol=1e-9):
        raise ValueError("could not map the uniform TDR frequency grid onto FFT bins")

    last = int(bins[-1])
    n_fft = max(4096, 1 << (2 * last).bit_length())
    spectrum = np.zeros(n_fft // 2 + 1, dtype=complex)
    # Interpolate the measured complex response onto every FFT bin. This fills
    # the missing bins when sweep spacing is a multiple of the base quantum.
    all_bins = np.arange(last + 1)
    spectrum[:last + 1] = (
        np.interp(all_bins, bins, reflection.real)
        + 1j * np.interp(all_bins, bins, reflection.imag)
    )
    if bins[0] > 0:
        # Hold the real part and ramp the imaginary part to zero at DC.
        spectrum[:bins[0]] = np.linspace(reflection[0].real, reflection[0], bins[0], endpoint=False)
    spectrum[0] = spectrum[0].real
    spectrum[:last + 1] *= np.kaiser(2 * last + 1, 6.0)[last:]

    impulse = np.fft.fftshift(np.fft.irfft(spectrum, n=n_fft))
    rho = np.cumsum(impulse)
    time_ns = (np.arange(n_fft) - n_fft // 2 + 0.5) / (n_fft * base_spacing)
    impedance = reference_ohms * (1.0 + rho) / (1.0 - rho)
    return time_ns, impedance


def plot_comparison(
    frequency: np.ndarray,
    variants: dict[str, dict[str, np.ndarray]],
    out_dir: Path,
) -> None:
    band = f"{frequency[0]:g}–{frequency[-1]:g} GHz"
    plt.rcParams.update({"svg.fonttype": "none", "font.size": 10, "axes.spines.top": False,
                         "axes.spines.right": False})
    fig, axes = plt.subplots(5, 3, figsize=(15, 15), sharex=True, layout="constrained")
    fig.suptitle(f"CPWG straight vs taper | Mixed-mode input and single-ended outputs | {band}",
                 fontsize=16, fontweight="bold")
    for ax, (key, title) in zip(axes.flat, S_PANELS):
        for variant, traces in variants.items():
            magnitude_db = 20.0 * np.log10(np.maximum(np.abs(traces[key]), 1e-15))
            ax.plot(frequency, magnitude_db, label=variant, linewidth=1.8, **STYLES[variant])
        ax.set_title(title, loc="left", fontsize=11)
        ax.set(xlim=(frequency[0], frequency[-1]), ylabel="Magnitude (dB)")
        ax.grid(alpha=0.26)
    for reflection_ax in (axes[2, 1], axes[2, 2], axes[3, 0]):
        reflection_ax.sharey(axes[2, 0])
    for reflection_ax in (axes[2, 0], axes[2, 1], axes[2, 2], axes[3, 0]):
        reflection_ax.relim()
        reflection_ax.autoscale_view(scalex=False)
    axes[-1, 0].xaxis.set_major_locator(MaxNLocator(nbins=6))
    axes[-1, -1].set_visible(False)
    axes[0, 0].legend(loc="best", frameon=False)
    fig.supxlabel("Frequency (GHz)")
    fig.savefig(out_dir / "s_parameters_compare.svg")
    plt.close(fig)

    fig, axes = plt.subplots(3, 2, figsize=(13, 10), sharex=True)
    fig.subplots_adjust(left=0.09, right=0.98, top=0.88, bottom=0.09, hspace=0.42, wspace=0.24)
    fig.suptitle(f"CPWG straight vs taper | Band-limited TDR | {band} input data",
                 y=0.97, fontsize=16, fontweight="bold")
    fig.text(0.5, 0.925, "Below the sweep: DC extrapolation  /  Kaiser window  /  Above the sweep: zero",
             ha="center", color="#444444")
    for ax, (key, title, reference_ohms) in zip(axes.flat, TDR_PANELS):
        for variant, traces in variants.items():
            time, impedance = impedance_step(frequency, traces[key], reference_ohms)
            visible = (time >= -1.5) & (time <= 4.0)
            ax.plot(time[visible], impedance[visible], label=variant, linewidth=1.8, **STYLES[variant])
        ax.axhline(reference_ohms, color="#666666", linewidth=1, linestyle=":",
                   label=f"{reference_ohms:g} Ω reference")
        ax.axvline(0.0, color="#777777", linewidth=0.8, alpha=0.45)
        ax.set_title(title, loc="left", fontsize=11)
        ax.set(xlim=(-1.5, 4.0), ylabel="Impedance (Ω)")
        ax.grid(alpha=0.26)
        ax.legend(loc="best", frameon=False, ncol=1, fontsize=9)
    for ax in axes.flat[2:5]:
        ax.sharey(axes.flat[1])
    for ax in axes.flat[:5]:
        ax.relim()
        ax.autoscale_view(scalex=False)
    axes.flat[-1].set_visible(False)
    fig.supxlabel("Time (ns)", y=0.03)
    fig.savefig(out_dir / "tdr_compare.svg")
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--straight", required=True, type=Path)
    parser.add_argument("--taper", required=True, type=Path)
    parser.add_argument("--out-dir", required=True, type=Path)
    args = parser.parse_args()
    frequency, straight = load_traces(args.straight)
    taper_frequency, taper = load_traces(args.taper)
    if frequency.shape != taper_frequency.shape or not np.allclose(frequency, taper_frequency):
        raise ValueError("straight and taper must use the same frequency grid")
    args.out_dir.mkdir(parents=True, exist_ok=True)
    plot_comparison(frequency, {"straight": straight, "taper": taper}, args.out_dir)


if __name__ == "__main__":
    main()
