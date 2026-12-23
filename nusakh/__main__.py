"""Command line: python -m nusakh <command>"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m nusakh")
    cmd = ap.add_subparsers(dest="cmd", required=True)
    cmd.add_parser("fetch", help="fetch the pinned Ghalib source")
    cmd.add_parser("segment-iqbal", help="rebuild sources/iqbal from the raw e-text")
    cmd.add_parser("all", help="rebuild TEI, JSONL, manifest and README statistics")
    p = cmd.add_parser("validate", help="run every check")
    p.add_argument("--no-rebuild", action="store_true", help="skip rebuilding the TEI from source")
    p.add_argument("--release", action="store_true", help="also check release conditions")
    p = cmd.add_parser("qa", help="list characters and couplets worth a second look")
    p.add_argument("corpus", choices=["ghalib", "iqbal"])
    p = cmd.add_parser("verify-page", help="record that a person checked Dagh pages")
    p.add_argument("xml", nargs="+", type=Path)
    p.add_argument("--by", required=True, help="name of the person who checked them")
    p.add_argument("--tool", default="LAREX")
    p = cmd.add_parser("build-dagh", help="build TEI from verified Dagh pages")
    p.add_argument("volume", choices=["vol1", "vol2"])
    p = cmd.add_parser("accuracy", help="error rate of one transcription against another")
    p.add_argument("reference", type=Path)
    p.add_argument("candidate", type=Path)
    a = ap.parse_args(argv)

    from . import accuracy, build, dagh, export, manifest, qa, validate, verification
    from .tei import CORPORA

    try:
        if a.cmd == "fetch":
            build.fetch_ghalib()
        elif a.cmd == "segment-iqbal":
            build.segment_iqbal()
        elif a.cmd == "all":
            build.build_all()
            export.export_all()
            manifest.write_all()
        elif a.cmd == "validate":
            return 0 if validate.run(not a.no_rebuild, a.release) else 1
        elif a.cmd == "qa":
            print(qa.report(CORPORA[a.corpus]))
        elif a.cmd == "verify-page":
            for xml in a.xml:
                verification.add(xml, a.by, a.tool)
        elif a.cmd == "build-dagh":
            out = verification.DAGH / "tei" / f"kulliyat-e-dagh-{a.volume}.xml"
            data = dagh.build(a.volume)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(data)
            errors = validate.schema_errors(out)
            print(f"wrote {out}", *errors, sep="\n")
            return 1 if errors else 0
        elif a.cmd == "accuracy":
            print(json.dumps(accuracy.compare(a.reference, a.candidate), indent=2))
    except (ValueError, FileNotFoundError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
