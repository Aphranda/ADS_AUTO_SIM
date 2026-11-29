"""Grounded coplanar waveguide (GCPW) impedance helper.

Conformal-mapping CPW with finite substrate thickness (no backside ground):

    k   = w / (w + 2 g)
    k1  = sinh(pi w / 4h) / sinh(pi (w + 2g) / 4h)
    eeff= 1 + (er - 1)/2 * K(k') K(k1) / (K(k) K(k1'))
    Z0  = 30 pi / sqrt(eeff) * K(k') / K(k)

The differential pair is approximated as 2 x Z0 (odd mode), which is what the
"100 ohm differential" spec is compared against; the real value needs the HFSS
TDR sweep.
"""

from __future__ import annotations

import argparse
import math


def ellip_k(k: float) -> float:
    """Complete elliptic integral of the first kind via the AGM."""
    if k >= 1.0:
        return float("inf")
    a, b = 1.0, math.sqrt(1.0 - k * k)
    for _ in range(60):
        a, b = 0.5 * (a + b), math.sqrt(a * b)
    return math.pi / (2.0 * a)


def cpw_z0(w: float, g: float, h: float, er: float) -> float:
    k = w / (w + 2.0 * g)
    kp = math.sqrt(1.0 - k * k)
    k1 = math.sinh(math.pi * w / (4.0 * h)) / math.sinh(math.pi * (w + 2.0 * g) / (4.0 * h))
    k1p = math.sqrt(1.0 - k1 * k1)
    eeff = 1.0 + (er - 1.0) / 2.0 * ellip_k(kp) * ellip_k(k1) / (ellip_k(k) * ellip_k(k1p))
    return 30.0 * math.pi / math.sqrt(eeff) * ellip_k(kp) / ellip_k(k)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--w", type=float, default=0.22721)
    ap.add_argument("--g", type=float, default=0.2)
    ap.add_argument("--h", type=float, default=0.105)
    ap.add_argument("--er", type=float, default=3.1)
    ap.add_argument("--target-diff", type=float, default=100.0)
    args = ap.parse_args()

    z = cpw_z0(args.w, args.g, args.h, args.er)
    print(f"current GCPW: w={args.w:.5f} mm, gap={args.g:.3f} mm, h={args.h:.3f} mm, Dk={args.er}")
    print(f"  single-ended Z0 = {z:.2f} ohm   ->  Zdiff ~ {2 * z:.2f} ohm")
    print(f"  target differential = {args.target_diff:.0f} ohm  ->  per line {args.target_diff / 2:.0f} ohm")

    # solve w for a 50 ohm line at the same coplanar gap
    lo, hi = 0.02, 2.0
    for _ in range(100):
        mid = (lo + hi) / 2.0
        if cpw_z0(mid, args.g, args.h, args.er) > args.target_diff / 2.0:
            lo = mid
        else:
            hi = mid
    w_need = (lo + hi) / 2.0
    print(f"  => w for {args.target_diff / 2:.0f} ohm/line at gap {args.g:.3f} mm: {w_need:.5f} mm")

    print("\nw sweep at g =", args.g, "mm")
    print(f"{'w mm':>8} {'Z0 ohm':>9} {'Zdiff(2x)':>10}")
    for w in (0.1, 0.2, 0.3, 0.4, 0.5, 0.7, 1.0, 1.5):
        zz = cpw_z0(w, args.g, args.h, args.er)
        print(f"{w:8.2f} {zz:9.2f} {2 * zz:10.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
