#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
kraken_batch.py — Batch OCR all cleaned Dagh page images with the printed
Urdu Kraken model (OpenITI-trained, Zenodo 10.5281/zenodo.14574660).

Reads:  ocr-workspace/page-images-clean/dagh-vol*_pNNNN.png
Writes: ocr-workspace/draft-ocr/dagh-vol*_pNNNN.xml  (PAGE-XML 2019-07-15)

Resumable: existing non-empty outputs are skipped. Safe to re-run to pick
up failures or newly cleaned pages.

Run from the repo root:
    python3 scripts/ocr/kraken_batch.py
"""

import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
KRAKEN = str(ROOT / "ocr-workspace/kraken-venv/bin/kraken")
MODEL = str(ROOT / "ocr-workspace/ocr-models/urdu_best.mlmodel")
IN_DIR = ROOT / "ocr-workspace/page-images-clean"
OUT_DIR = ROOT / "ocr-workspace/draft-ocr"
LOG = ROOT / "ocr-workspace/ocr-log.txt"


def main() -> int:
    if not Path(KRAKEN).exists():
        print(f"ERROR: kraken not found at {KRAKEN}", file=sys.stderr)
        return 1
    if not Path(MODEL).exists():
        print(f"ERROR: model not found at {MODEL}", file=sys.stderr)
        return 1

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pngs = sorted(IN_DIR.glob("dagh-vol*_p*.png"))
    if not pngs:
        print(f"ERROR: no images in {IN_DIR}", file=sys.stderr)
        return 1

    done = skipped = failed = 0
    failures = []
    t0 = time.time()
    with LOG.open("a", encoding="utf-8") as log:
        for i, png in enumerate(pngs, 1):
            out = OUT_DIR / f"{png.stem}.xml"
            if out.exists() and out.stat().st_size > 0:
                skipped += 1
                continue
            cmd = [
                KRAKEN,
                "-i", str(png), str(out),
                "-x", "segment", "-bl", "ocr",
                "-m", MODEL,
                "--base-dir", "R",
            ]
            err = ""
            try:
                r = subprocess.run(
                    cmd, capture_output=True, text=True, timeout=900
                )
                err = r.stderr[-300:]
                ok = r.returncode == 0
            except subprocess.TimeoutExpired:
                err = "timeout"
                ok = False
            if ok and out.exists() and out.stat().st_size > 0:
                done += 1
                log.write(f"OK\t{png.name}\n")
            else:
                failed += 1
                failures.append(png.name)
                log.write(f"FAIL\t{png.name}\t{err}\n")
            log.flush()
            if i % 25 == 0 or i == len(pngs):
                el = time.time() - t0
                print(
                    f"{i}/{len(pngs)}  new={done} skipped={skipped} "
                    f"failed={failed}  elapsed={el / 60:.0f}m",
                    flush=True,
                )

    print(
        f"COMPLETE: {done} new, {skipped} skipped, {failed} failed "
        f"in {(time.time() - t0) / 60:.0f}m"
    )
    if failures:
        print("Failed pages:", ", ".join(failures[:20]))
    return 0 if failed == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
