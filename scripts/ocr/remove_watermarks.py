#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
remove_watermarks.py — Pre-OCR image cleanup for the Dagh Dehlvi scans.

Removes two watermarks overlaid on every page:
  1. The blue "www.pdfbooksfree.pk" footer in the bottom margin (every page).
     Removed by color (saturated blue) AND restricted to the bottom margin
     band, because the book's own section headers are printed in blue ink
     in the body text and must be preserved.
  2. The faint grey "IqbalCyberLibrary" circular overlay (many pages).
     Removed by intensity: low-saturation, high-luminance pixels are set to
     white. Black book text is untouched (it is dark).
  3. (Cover only) The large orange "PDFBOOKSFREE.PK" lettering.

The red title page (p2) uses red ink; the orange filter is tuned so pure
red is preserved.

Usage:
  python3 scripts/ocr/remove_watermarks.py \
      --input-dir ocr-workspace/page-images \
      --output-dir ocr-workspace/page-images-clean

Writes a TSV report (pages, pixels removed) alongside the output when
--report is given.
"""

import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image


def clean_page(
    img: Image.Image,
    remove_blue: bool,
    blue_y_frac: float,
    blue_sat: int,
    blue_gap: int,
    remove_gray: bool,
    gray_luma: int,
    gray_sat: int,
    remove_orange: bool,
    remove_red: bool,
    red_y_frac: float,
) -> tuple[Image.Image, dict]:
    a = np.asarray(img, dtype=np.int16)
    R, G, B = a[..., 0], a[..., 1], a[..., 2]
    h = a.shape[0]
    maxc = np.maximum(np.maximum(R, G), B)
    minc = np.minimum(np.minimum(R, G), B)
    sat = maxc - minc

    white = np.zeros(a.shape[:2], dtype=bool)
    counts = {"gray": 0, "blue": 0, "orange": 0, "red": 0}

    if remove_gray:
        m = (maxc >= gray_luma) & (sat <= gray_sat)
        white |= m
        counts["gray"] = int(m.sum())

    if remove_blue:
        y0 = int(blue_y_frac * h)
        blue = (
            (B > R + blue_gap)
            & (B > G + blue_gap)
            & (sat >= blue_sat)
        )
        blue_band = np.zeros(a.shape[:2], dtype=bool)
        blue_band[y0:, :] = True
        m = blue & blue_band
        white |= m
        counts["blue"] = int(m.sum())

    if remove_orange:
        m = (
            (R >= 170)
            & (G >= 50)
            & (G <= 190)
            & (B <= 110)
            & ((R - B) >= 80)
        )
        white |= m
        counts["orange"] = int(m.sum())

    if remove_red:
        # Red footer on the red title page (bottom margin only, so red body
        # ink on that page is preserved).
        y0 = int(red_y_frac * h)
        red = (R > 150) & (R > G + 60) & (R > B + 60)
        red_band = np.zeros(a.shape[:2], dtype=bool)
        red_band[y0:, :] = True
        m = red & red_band
        white |= m
        counts["red"] = int(m.sum())

    a[white] = 255
    return Image.fromarray(a.astype(np.uint8)), counts


def main():
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--input-dir", required=True)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--report", help="TSV report output path")
    ap.add_argument("--pages", help="Comma-separated page numbers (e.g. 1-12,15)")
    ap.add_argument("--no-blue", action="store_true")
    ap.add_argument("--no-gray", action="store_true")
    ap.add_argument("--no-orange", action="store_true")
    ap.add_argument("--blue-y-frac", type=float, default=0.93,
                    help="Blue removal only below this fraction of page height")
    ap.add_argument("--blue-sat", type=int, default=40)
    ap.add_argument("--blue-gap", type=int, default=30)
    ap.add_argument("--gray-luma", type=int, default=190)
    ap.add_argument("--gray-sat", type=int, default=35)
    ap.add_argument("--no-red", action="store_true")
    ap.add_argument("--red-y-frac", type=float, default=0.945)
    args = ap.parse_args()

    in_dir = Path(args.input_dir)
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # which pages to process
    pages = None
    if args.pages:
        pages = set()
        for part in args.pages.split(","):
            if "-" in part:
                lo, hi = part.split("-", 1)
                pages.update(range(int(lo), int(hi) + 1))
            else:
                pages.add(int(part))

    pngs = sorted(in_dir.glob("dagh-vol*_p*.png"))
    if pages is not None:
        import re
        pngs = [
            p for p in pngs
            if int(re.search(r"_p(\d+)\.png", p.name).group(1)) in pages
        ]

    if not pngs:
        print("No input images found", file=sys.stderr)
        sys.exit(1)

    rows = []
    for i, png in enumerate(pngs, 1):
        try:
            img = Image.open(png).convert("RGB")
            cleaned, counts = clean_page(
                img,
                remove_blue=not args.no_blue,
                blue_y_frac=args.blue_y_frac,
                blue_sat=args.blue_sat,
                blue_gap=args.blue_gap,
                remove_gray=not args.no_gray,
                gray_luma=args.gray_luma,
                gray_sat=args.gray_sat,
                remove_orange=not args.no_orange,
                remove_red=not args.no_red,
                red_y_frac=args.red_y_frac,
            )
            out_path = out_dir / png.name
            cleaned.save(out_path, optimize=True)
            rows.append(
                (
                    png.name,
                    counts["gray"],
                    counts["blue"],
                    counts["orange"],
                    counts["red"],
                )
            )
            if i % 100 == 0 or i == len(pngs):
                print(f"  {i}/{len(pngs)} done ({png.name})")
        except Exception as e:
            print(f"  ERROR {png.name}: {e}", file=sys.stderr)

    if args.report:
        with open(args.report, "w", encoding="utf-8") as f:
            f.write("page\tgray_px\tblue_px\torange_px\tred_px\n")
            for name, g, b, o, r in rows:
                f.write(f"{name}\t{g}\t{b}\t{o}\t{r}\n")
        print(f"Report written to {args.report}")

    total = len(rows)
    avg_g = sum(r[1] for r in rows) / max(total, 1)
    avg_b = sum(r[2] for r in rows) / max(total, 1)
    print(
        f"Cleaned {total} pages -> {out_dir} "
        f"(avg removed: gray {avg_g:.0f}px, blue {avg_b:.0f}px)"
    )


if __name__ == "__main__":
    main()
