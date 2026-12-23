#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
prep_larex_import.py — Prepare Kraken draft PAGE-XML + images for LAREX import.

LAREX needs no XML rewriting: it groups a page's image and
XML by the filename prefix before the first dot, so

    dagh-vol1_p0012.png  +  dagh-vol1_p0012.xml  ->  page "dagh-vol1_p0012"

This script assembles an import directory of <image, xml> pairs using hard
links (zero extra disk usage; falls back to copy across volumes) and verifies
the pairing is complete.

LAREX UI flow: Library -> "Upload directory as project" (or drop the folder
onto the library). Upload names keep our `dagh-vol1_pNNNN` basenames, which is
exactly what the later verified-xml pipeline expects.

Usage (from repo root, after kraken_batch.py has run):
    python3 scripts/ocr/prep_larex_import.py            # all pages
    python3 scripts/ocr/prep_larex_import.py --sample 8 # first 8 OCR'd pages
"""

import argparse
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OCR_DIR = ROOT / "ocr-workspace/draft-ocr"
IMG_DIR = ROOT / "ocr-workspace/page-images"  # originals: people check against these
OUT_DIR = ROOT / "ocr-workspace/larex-import"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--sample",
        type=int,
        default=0,
        help="only include the first N pages (by name order)",
    )
    ap.add_argument("--volume", default="vol1", choices=["vol1", "vol2"])
    args = ap.parse_args()

    if not OCR_DIR.exists() or not list(OCR_DIR.glob("*.xml")):
        print(f"ERROR: no OCR output in {OCR_DIR} — run kraken_batch.py first")
        return 1

    out = OUT_DIR / f"dagh-{args.volume}"
    out.mkdir(parents=True, exist_ok=True)

    images = {p.stem for p in IMG_DIR.glob(f"dagh-{args.volume}_p*.png")}
    xmls = {p.stem for p in OCR_DIR.glob(f"dagh-{args.volume}_p*.xml")}
    paired = sorted(images & xmls)
    if args.sample:
        paired = paired[: args.sample]

    missing_xml = sorted(images - xmls)
    orphan_xml = sorted(xmls - images)

    linked = 0
    for stem in paired:
        for suffix in (".png", ".xml"):
            src = (IMG_DIR if suffix == ".png" else OCR_DIR) / (stem + suffix)
            dst = out / (stem + suffix)
            if dst.exists():
                dst.unlink()
            try:
                dst.hardlink_to(src)
            except OSError:
                shutil.copy2(src, dst)
            linked += 1

    print(f"Wrote {len(paired)} page pairs ({linked} files) to {out}")
    if missing_xml:
        print(f"WARNING: {len(missing_xml)} images have no OCR XML yet:")
        for name in missing_xml[:10]:
            print(f"  {name}.png")
    if orphan_xml:
        print(f"WARNING: {len(orphan_xml)} XMLs have no matching image")
    if not missing_xml and not orphan_xml and not args.sample:
        print("All pages matched. Import dir is ready for LAREX.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
