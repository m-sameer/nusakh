"""Verified PAGE XML to TEI for Dagh Dehlvi.

The result is a page-by-page transcription linked to the page images. It does not
mark poems or couplets: that needs an editor, and is a separate, later stage.
"""

from __future__ import annotations

import json
from pathlib import Path

from lxml import etree

from . import pagexml, verification
from .tei import T, TEI_NS, XML_ID, XML_LANG


def _sub(parent, tag, text=None, **attrs):
    el = etree.SubElement(parent, T + tag)
    for key, value in attrs.items():
        el.set({"id": XML_ID, "lang": XML_LANG}.get(key, key), value)
    el.text = text
    return el


def _header(tei, volume, source, records, pages):
    checks = [c for p in pages for c in records[p.name]["checks"]]
    people = sorted({c["by"] for c in checks})
    dates = sorted(c["on"] for c in checks)
    twice = sum(len({c["by"] for c in records[p.name]["checks"]}) > 1 for p in pages)

    h = _sub(tei, "teiHeader")
    fd = _sub(h, "fileDesc")
    ts = _sub(fd, "titleStmt")
    _sub(ts, "title", f"Kulliyat-e Dagh, {volume}: page transcription", lang="en")
    _sub(_sub(ts, "author"), "persName", "Nawab Mirza Khan Dagh Dehlvi", lang="en")
    rs = _sub(ts, "respStmt")
    _sub(rs, "resp", "Correction of OCR output against the page images", lang="en")
    for person in people:
        _sub(rs, "name", person)
    ps = _sub(fd, "publicationStmt")
    _sub(ps, "publisher", "nusakh", lang="en")
    _sub(ps, "date", dates[-1], when=dates[-1])
    bibl = _sub(_sub(fd, "sourceDesc"), "bibl", lang="en")
    _sub(bibl, "title", source["title"])
    _sub(bibl, "editor", source["editor"])
    _sub(bibl, "publisher", source["publisher"])
    _sub(bibl, "date", source["date"])
    _sub(bibl, "idno", source["file_sha256"], type="SHA-256")
    decl = _sub(_sub(h, "encodingDesc"), "editorialDecl", lang="en")
    _sub(_sub(decl, "correction"), "p",
         f"{len(pages)} pages. Each was produced by OCR and then checked by at least one named "
         f"person; {twice} were checked by two. See corpora/dagh/verification.json.")
    return h


REQUIRED = ("title", "editor", "publisher", "date", "file_sha256")


def build(volume: str, base: Path = verification.DAGH) -> bytes:
    source = json.loads((base / f"source-{volume}.json").read_text(encoding="utf-8"))
    missing = [k for k in REQUIRED if not source.get(k)]
    if missing:
        raise ValueError(f"source-{volume}.json is incomplete: {', '.join(missing)}")
    files = sorted((base / "verified_xml").glob(f"dagh-{volume}_p*.xml"))
    if not files:
        raise ValueError(f"no verified pages for {volume}")
    errors = verification.problems(files, base)
    if errors:
        raise ValueError("unverified pages:\n  " + "\n  ".join(errors))
    pages = [pagexml.read(f) for f in files]
    blank = set(source.get("blank_pages", []))
    for p in pages:
        if p.number not in blank and not any(l.text for l in p.lines):
            raise ValueError(f"{p.name}: no text, and not listed in blank_pages")
        empty = [i for i, l in enumerate(p.lines, 1) if not l.text]
        if empty and p.number not in blank:
            raise ValueError(f"{p.name}: empty lines {empty}; transcribe or delete them")

    tei = etree.Element(T + "TEI", nsmap={None: TEI_NS})
    tei.set(XML_LANG, "ur-Arab")
    _header(tei, volume, source, verification.load(base)["pages"], pages)
    facsimile = _sub(tei, "facsimile")
    body = _sub(_sub(tei, "text"), "body")
    for p in pages:
        pid = f"dagh-{volume}-p{p.number:04d}"
        surface = _sub(facsimile, "surface", id=f"{pid}-surface", ulx="0", uly="0",
                       lrx=str(p.width), lry=str(p.height))
        _sub(surface, "graphic", url=f"{p.name}.png")
        div = _sub(body, "div", type="page", id=pid)
        _sub(div, "pb", n=str(p.number), facs=f"#{pid}-surface")
        ab = _sub(div, "ab")
        for n, line in enumerate(p.lines, 1):
            lb = _sub(ab, "lb", n=str(n), id=f"{pid}-l{n:02d}")
            lb.tail = line.text
            if line.points:
                _sub(surface, "zone", points=line.points, id=f"{pid}-z{n:02d}")
                lb.set("facs", f"#{pid}-z{n:02d}")
    return etree.tostring(tei, encoding="UTF-8", xml_declaration=True) + b"\n"
