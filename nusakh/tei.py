"""Shared TEI definitions. Every count and text extraction in the project uses these."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from lxml import etree

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = ROOT / "schema" / "tei_all.rng"
MANIFEST = ROOT / "manifest.json"
README = ROOT / "README.md"

TEI_NS = "http://www.tei-c.org/ns/1.0"
T = f"{{{TEI_NS}}}"
XML = "{http://www.w3.org/XML/1998/namespace}"
XML_ID = f"{XML}id"
XML_LANG = f"{XML}lang"

# A "poem" is a self-contained composition. An "entry" is a fragment or stray verse
# that the source prints in a miscellany; it is counted separately. A "subpoem" is a
# poem embedded in another (a ghazal inside a qasida) and is not counted again.
POEM_TYPES = frozenset(
    "poem ghazal qasida masnavi qita rubai sehra salam mukhammas marsiya".split()
)
ENTRY_TYPES = frozenset({"entry"})
STANZA_TYPES = frozenset("couplet quatrain quintain sestet hemistich".split())


class Corpus:
    def __init__(self, key: str):
        self.key = key
        self.id = f"kulliyat-e-{key}"
        self.dir = ROOT / "corpora" / key
        self.tei = self.dir / "tei" / f"{self.id}.xml"
        self.log = self.dir / "tei" / "conversion-log.json"
        self.jsonl = self.dir / "derived" / f"{self.id}.jsonl"


CORPORA = {key: Corpus(key) for key in ("ghalib", "iqbal")}


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def parse(path: Path) -> etree._ElementTree:
    """Parse strictly. Malformed XML must raise, never be silently repaired."""
    return etree.parse(str(path), etree.XMLParser(recover=False, resolve_entities=False))


def name(el) -> str:
    return etree.QName(el).localname if isinstance(el.tag, str) else ""


def in_note(el) -> bool:
    return any(name(a) == "note" for a in el.iterancestors())


def reading_text(el) -> str:
    """Reading text: <note>, <rdg> and footnote marks are left out, <lem> is kept.

    Only runs of whitespace are normalised. No other character is changed.
    """

    def walk(node):
        yield node.text or ""
        for child in node:
            if isinstance(child.tag, str) and name(child) not in ("note", "rdg", "metamark"):
                yield from walk(child)
            yield child.tail or ""

    return re.sub(r"[ \t\r\n]+", " ", "".join(walk(el))).strip()


def verse_lines(root):
    """Primary verse lines, excluding verse quoted inside editorial notes."""
    return [l for l in root.iter(f"{T}l") if not in_note(l)]


def counts(root) -> dict:
    divs = [d.get("type") for d in root.iter(f"{T}div")]
    lgs = [lg for lg in root.iter(f"{T}lg") if not in_note(lg)]
    return {
        "poems": sum(t in POEM_TYPES for t in divs),
        "entries": sum(t in ENTRY_TYPES for t in divs),
        # A couplet divided between two speakers is encoded as part="I" + part="F".
        "couplets": sum(lg.get("type") == "couplet" and lg.get("part") != "F" for lg in lgs),
        "lines": len(verse_lines(root)),
        "lines_with_variants": sum(l.find(f".//{T}app") is not None for l in verse_lines(root)),
    }
