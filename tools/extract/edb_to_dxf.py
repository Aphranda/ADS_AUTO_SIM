#!/usr/bin/env python3
"""Write a DXF from the board EDB primitives (centre line + width per net).

AEDT/pyedb expose no DXF export on this install, but the primitives carry
everything needed: centre-line points (metres) and width. Each path becomes an
LWPOLYLINE with const_width on a layer named after its copper layer, so the
same file can feed `extract_from_dxf.py` or a future bend-aware model.

Usage:
    python tools/extract/edb_to_dxf.py --aedb <board.aedb> --layers TOP,L4_ART \
        --out projects/dsp_cpwg_baseline/evidence/board.dxf
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

MIL = 1 / 0.0254


def width_mil(prim) -> float | None:
    try:
        raw = str(prim.width).strip().lower()
        m = re.match(r"([0-9.]+)\s*([a-z]*)", raw)
        n = float(m.group(1))
        u = (m.group(2) or "mil").strip()
        return n * 1000 if u == "in" else (n if u == "mil" else n * MIL)
    except Exception:
        return None


def points_mm(prim) -> list[tuple[float, float]]:
    try:
        seq = list(prim.center_line)
        pts = []
        if seq and isinstance(seq[0], (list, tuple)):
            pts = [(float(a), float(b)) for a, b in seq]
        elif seq and isinstance(seq[0], (int, float)):
            f = [float(v) for v in seq]
            pts = list(zip(f[0::2], f[1::2]))
        import math
        return [(x * 1000.0, y * 1000.0) for x, y in pts
                if math.isfinite(x) and math.isfinite(y)]   # m -> mm, finite only
    except Exception:
        return []


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--aedb", type=Path, required=True)
    ap.add_argument("--layers", default="TOP,L4_ART")
    ap.add_argument("--out", type=Path,
                    default=Path(r"D:\Work\ADS_AUTO_SIM\projects\dsp_cpwg_baseline\evidence\board.dxf"))
    ap.add_argument("--version", default="2026.1")
    args = ap.parse_args(argv)

    import ezdxf
    from ansys.aedt.core import Edb

    wanted = {x.strip().upper() for x in args.layers.split(",") if x.strip()}
    doc = ezdxf.new()
    doc.header["$INSUNITS"] = 4          # millimetres
    msp = doc.modelspace()

    edb = Edb(str(args.aedb), version=args.version)
    written = 0
    try:
        for p in edb.modeler.primitives:
            layer = str(getattr(p, "layer_name", "") or "").upper()
            if layer not in wanted:
                continue
            pts = points_mm(p)
            w = width_mil(p)
            if len(pts) < 2 or not w:
                continue
            pl = msp.add_lwpolyline(pts, dxfattribs={"layer": layer})
            pl.dxf.const_width = w * 0.0254      # mil -> mm
            written += 1
    finally:
        edb.close()

    args.out.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(str(args.out))
    print(f"wrote {args.out} ({written} polylines, layers={sorted(wanted)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
