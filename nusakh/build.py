"""Rebuild the TEI files from their sources."""

from __future__ import annotations

import json
import subprocess
import xml.etree.ElementTree as ET

from .tei import CORPORA, ROOT, TEI_NS

GHALIB_REPO = "https://github.com/saadatm/ghalib.git"
GHALIB_COMMIT = "03fcabc61d8b00dc7415aeaddc009957688e4f8c"
GHALIB_DIR = ROOT / "sources" / "ghalib" / "upstream"
IQBAL_DIR = ROOT / "sources" / "iqbal"
IQBAL_RAW = IQBAL_DIR / "raw" / "2332.txt"


def _git(*args) -> str:
    return subprocess.run(
        ["git", *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def fetch_ghalib() -> None:
    """Fetch the pinned commit. Git checks the content against the commit hash."""
    if not GHALIB_DIR.exists():
        _git("clone", "--quiet", GHALIB_REPO, str(GHALIB_DIR))
    _git("-C", str(GHALIB_DIR), "checkout", "--quiet", GHALIB_COMMIT)


def ghalib() -> tuple[bytes, bytes]:
    from .ghalib.pollen_to_tei import Converter

    if not GHALIB_DIR.exists():
        raise FileNotFoundError("Ghalib source missing. Run: python -m nusakh fetch")
    if _git("-C", str(GHALIB_DIR), "rev-parse", "HEAD") != GHALIB_COMMIT:
        raise ValueError("Ghalib source is not at the pinned commit")
    if _git("-C", str(GHALIB_DIR), "status", "--porcelain"):
        raise ValueError("Ghalib source has local changes")
    # The prefix table is global, so another import may have replaced the default namespace.
    ET.register_namespace("", TEI_NS)
    conv = Converter(GHALIB_DIR)
    tree = conv.convert()
    tei = ET.tostring(tree.getroot(), encoding="utf-8", xml_declaration=True) + b"\n"
    log = json.dumps(conv.log.__dict__, ensure_ascii=False, indent=2) + "\n"
    return tei, log.encode("utf-8")


def iqbal() -> tuple[bytes, bytes]:
    from .iqbal.to_tei import convert

    return convert(IQBAL_DIR)


def segment_iqbal(out=IQBAL_DIR) -> None:
    from .iqbal.segment import segment

    if not IQBAL_RAW.exists():
        raise FileNotFoundError(f"Put the e-text at {IQBAL_RAW}. See docs/PROVENANCE.md")
    segment(IQBAL_RAW, out)


BUILDERS = {"ghalib": ghalib, "iqbal": iqbal}


def build_all() -> None:
    for key, builder in BUILDERS.items():
        tei, log = builder()
        CORPORA[key].tei.write_bytes(tei)
        CORPORA[key].log.write_bytes(log)
        print(f"wrote {CORPORA[key].tei}")


def stale() -> list[str]:
    """Names of committed files that differ from a fresh build."""
    bad = []
    for key, builder in BUILDERS.items():
        for path, fresh in zip((CORPORA[key].tei, CORPORA[key].log), builder()):
            if path.read_bytes() != fresh:
                bad.append(str(path.relative_to(ROOT)))
    return bad
