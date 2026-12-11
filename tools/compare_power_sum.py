#!/usr/bin/env python3
"""Compare power sums (|Sdd21|^2+|Sdd11|^2) at fixed frequencies for several s4p."""
import glob
import sys
from pathlib import Path

import numpy as np
import skrf as rf

ROOT = Path(r"D:\Work\ADS_AUTO_SIM\projects\dsp_cpwg_baseline")


def power_sum(path: Path, fg: float) -> float:
    n = rf.Network(str(path))
    S = n.s
    f = n.f / 1e9
    sd21 = 0.5 * (S[:, 2, 0] - S[:, 2, 1] - S[:, 3, 0] + S[:, 3, 1])
    sd11 = 0.5 * (S[:, 0, 0] - S[:, 0, 1] - S[:, 1, 0] + S[:, 1, 1])
    k = int(np.argmin(abs(f - fg)))
    return float(abs(sd21[k]) ** 2 + abs(sd11[k]) ** 2)


def first(pattern: str) -> Path | None:
    hits = sorted(glob.glob(str(ROOT / pattern)))
    return Path(hits[0]) if hits else None


def main() -> int:
    cases = {
        "20mm-iso": "results/d20_*.s4p",
        "50mm-iso": "results/d50iso_*.s4p",
        "50mm-old": "candidates/w10_s10.5/sparams.s4p",
        "2mm": "results/launch_2mm.s4p",
    }
    print(f"{'case':10} {'@5GHz':>7} {'@10GHz':>7}")
    for tag, pattern in cases.items():
        path = first(pattern)
        if not path:
            print(f"{tag:10} missing")
            continue
        print(f"{tag:10} {power_sum(path, 5.0):7.3f} {power_sum(path, 10.0):7.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
