"""Compose a side-by-side comparison (A: uniform relief, B: per-layer relief).

Crops the via-zoom panel out of both renders and puts them next to each other
with labels, so the clearance difference is visible at a glance.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

CROP = (100, 900, 720, 1430)   # x0, y0, x1, y1 of the zoom panel in the 1320x1700 render


def load_font(size: int):
    for name in ("msyh.ttc", "msyhbd.ttc", "simhei.ttf", "segoeui.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except Exception:
            continue
    return ImageFont.load_default()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--a", type=Path, required=True)
    ap.add_argument("--b", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()

    a = Image.open(args.a).convert("RGB").crop(CROP)
    b = Image.open(args.b).convert("RGB").crop(CROP)
    pad, title_h = 24, 64
    w = a.width + b.width + pad * 3
    h = max(a.height, b.height) + title_h + pad * 2
    canvas = Image.new("RGB", (w, h), "white")
    canvas.paste(a, (pad, title_h + pad))
    canvas.paste(b, (pad * 2 + a.width, title_h + pad))

    d = ImageDraw.Draw(canvas)
    font = load_font(26)
    small = load_font(18)
    d.text((pad, 16), "A · 统一挖空（与内层同为 28.5 mil）", fill="#111", font=font)
    d.text((pad * 2 + a.width, 16), "B · 分层挖空（顶层 = 焊盘 + 0.2 mm）", fill="#111", font=font)
    d.text((pad, title_h + pad + a.height + 6),
           "避让腰宽 2.205 mm / 焊盘净距 0.495 mm", fill="#555", font=small)
    d.text((pad * 2 + a.width, title_h + pad + b.height + 6),
           "避让腰宽 1.614 mm / 焊盘净距 0.200 mm", fill="#555", font=small)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(args.out)
    print(f"wrote {args.out} ({canvas.width}x{canvas.height})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
