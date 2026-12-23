"""Derive the line-level JSONL from the TEI. See docs/DATA-DICTIONARY.md."""

from __future__ import annotations

import json

from .tei import (
    CORPORA, ENTRY_TYPES, POEM_TYPES, STANZA_TYPES, T, XML_ID, XML_LANG,
    Corpus, name, parse, reading_text, verse_lines,
)

SECTION_TYPES = ("section", "appendix", "diwan")


def _head(div):
    if div is None:
        return None
    head = div.find(f"{T}head")
    return reading_text(head) if head is not None else None


def _inherited(line, attribute):
    for el in (line, *line.iterancestors()):
        if el.get(attribute):
            return el.get(attribute)
    return None


def record(line, corpus: Corpus, source_base: str | None) -> dict:
    ancestors = list(line.iterancestors())
    divs = [a for a in ancestors if name(a) == "div"]

    def nearest(types):
        return next((d for d in divs if d.get("type") in types), None)

    section = nearest(SECTION_TYPES)
    diwan = nearest(("diwan",))
    genre = nearest(("genre",))
    radif = nearest(("radif",))
    poem = nearest(POEM_TYPES | ENTRY_TYPES)
    unit = next(
        (a for a in ancestors if name(a) == "lg" and a.get("type") in STANZA_TYPES), None
    )

    label = None
    if poem is not None:
        for el in poem.iter(f"{T}label", f"{T}l"):
            if el is line:
                break
            if name(el) == "label":
                label = reading_text(el)

    source = _inherited(line, "source")
    if source and source_base and source.startswith(source_base + "/"):
        source = source[len(source_base) + 1:]

    return {
        "corpus_id": corpus.id,
        "xml_id": line.get(XML_ID),
        "section": section.get(XML_ID) if section is not None else None,
        "section_head": _head(section),
        "diwan": diwan.get(XML_ID) if diwan is not None else None,
        "diwan_head": _head(diwan),
        "genre": genre.get(XML_ID) if genre is not None else None,
        "radif": radif.get("n") if radif is not None else None,
        "poem_id": poem.get(XML_ID) if poem is not None else None,
        "poem_type": (poem.get("subtype") if poem.get("type") == "poem" else poem.get("type"))
        if poem is not None else None,
        "poem_title": _head(poem),
        "label": label,
        "unit_type": unit.get("type") if unit is not None else None,
        "couplet_id": unit.get(XML_ID) if unit is not None else None,
        "couplet_n": unit.get("n") if unit is not None else None,
        "couplet_part": unit.get("part") if unit is not None else None,
        "line_n": line.get("n"),
        "lang": _inherited(line, XML_LANG),
        "text": reading_text(line),
        "has_apparatus": line.find(f".//{T}app") is not None,
        "has_note": line.find(f".//{T}note") is not None,
        "variants": [
            {"wit": rdg.get("wit", ""), "text": reading_text(rdg)}
            for rdg in line.iter(f"{T}rdg")
        ],
        "source": source,
    }


GHALIB_BASE = (
    "https://github.com/saadatm/ghalib/blob/03fcabc61d8b00dc7415aeaddc009957688e4f8c"
)


def render(corpus: Corpus) -> bytes:
    root = parse(corpus.tei).getroot()
    base = GHALIB_BASE if corpus.key == "ghalib" else None
    rows = []
    for line in verse_lines(root):
        row = record(line, corpus, base)
        if not row["text"]:
            raise ValueError(f"{corpus.key}: empty verse line {row['xml_id']}")
        rows.append(json.dumps(row, ensure_ascii=False, separators=(",", ":")))
    return ("\n".join(rows) + "\n").encode("utf-8")


def export_all() -> None:
    for corpus in CORPORA.values():
        corpus.jsonl.parent.mkdir(parents=True, exist_ok=True)
        corpus.jsonl.write_bytes(render(corpus))
        print(f"wrote {corpus.jsonl}")
