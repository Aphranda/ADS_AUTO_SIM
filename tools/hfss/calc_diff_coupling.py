"""Compute the differential coupling of the PCB pair (odd/even modes, k).

Closed form used (Hammerstad coupling correction, valid for s/h > ~1):

    Z0   = single-ended microstrip impedance (Hammerstad-Jensen)
    Zoo  = Z0 * (1 - 0.48 * exp(-0.96 s/h))     odd mode  (differential)
    Zee  = Z0 * (1 + 0.48 * exp(-0.96 s/h))     even mode (common)
    Zdiff= 2 * Zoo
    Zcomm= Zee / 2
    k    = (Zee - Zoo) / (Zee + Zoo)            coupling coefficient

For a sanity check the same numbers are printed for a few gaps, so the
trade-off between coupling and the via pitch is visible.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from simads.hfss.via_channel import microstrip_z0  # noqa: E402

H_MM = 0.105          # L1 -> INNER1 (M9 prepreg)
ER = 3.1              # M9
W_MM = 0.25619        # current trace width
PITCH_MM = 0.7569     # 29.8 mil via pitch
GAP_MM = PITCH_MM - W_MM


def coupled(w: float, s: float, h: float, er: float) -> dict[str, float]:
    z0 = microstrip_z0(w, h, er)
    coupling = 0.48 * math.exp(-0.96 * s / h)
    zoo = z0 * (1.0 - coupling)
    zee = z0 * (1.0 + coupling)
    return {
        "w": w, "s": s, "s_over_h": s / h, "z0": z0,
        "zoo": zoo, "zee": zee, "zdiff": 2 * zoo, "zcomm": zee / 2,
        "k": (zee - zoo) / (zee + zoo),
    }


def main() -> int:
    cur = coupled(W_MM, GAP_MM, H_MM, ER)
    print(f"M9 6L, h = {H_MM:.3f} mm, Dk = {ER}")
    print(f"current pair: w = {cur['w']:.4f} mm, s = {cur['s']:.4f} mm, s/h = {cur['s_over_h']:.2f}")
    print()
    print(f"  single-ended Z0      = {cur['z0']:6.2f} ohm")
    print(f"  odd-mode  Zoo        = {cur['zoo']:6.2f} ohm   (differential = 2*Zoo)")
    print(f"  even-mode Zee        = {cur['zee']:6.2f} ohm   (common    = Zee/2)")
    print(f"  Zdiff                = {cur['zdiff']:6.2f} ohm")
    print(f"  Zcomm                = {cur['zcomm']:6.2f} ohm")
    print(f"  coupling coefficient = {cur['k'] * 100:5.2f} %")
    print()
    print("gap sweep (w fixed, pitch = w + s):")
    print(f"{'pitch mm':>9} {'gap mm':>8} {'s/h':>6} {'Zoo':>7} {'Zee':>7} {'Zdiff':>7} {'Zcomm':>7} {'k %':>6}")
    for s in (0.10, 0.15, 0.20, 0.30, 0.40, 0.50):
        row = coupled(W_MM, s, H_MM, ER)
        print(f"{W_MM + s:9.3f} {s:8.3f} {row['s_over_h']:6.2f} {row['zoo']:7.2f} {row['zee']:7.2f} "
              f"{row['zdiff']:7.2f} {row['zcomm']:7.2f} {row['k'] * 100:6.2f}")
    print()
    print("what the 29.8 mil pitch means:")
    print(f"  gap / h        = {cur['s_over_h']:.2f}  (coupled pairs are usually < 1.5)")
    print(f"  exp(-0.96 s/h) = {math.exp(-0.96 * cur['s_over_h']):.4f}  -> almost no mutual coupling")
    print(f"  Zdiff is {cur['zdiff']:.1f} ohm but the two lines behave like two independent 50 ohm lines")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
