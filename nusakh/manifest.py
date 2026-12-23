"""Build manifest.json and the statistics block of the README from the data."""

from __future__ import annotations

import json
import re

from . import __version__
from .tei import CORPORA, MANIFEST, README, ROOT, counts, parse, sha256

SOURCES = {
    "ghalib": {
        "description": "saadatm/ghalib, web edition of the text collated by Juweria Riaz Masood",
        "url": "https://github.com/saadatm/ghalib",
        "commit": "03fcabc61d8b00dc7415aeaddc009957688e4f8c",
        "rights": "cc0",
    },
    "iqbal": {
        "description": "Iqbal Cyber Library e-text 2332 of Kulliyat-e-Iqbal (Urdu), Iqbal Academy Pakistan",
        "url": "https://iqbalcyberlibrary.net/txt/2332.txt",
        "sha256": "23faf3f4bd83eec39ab0bf0e679ad3fb4da2d9430eb3ead5d41e690d9e295ea3",
        "rights": "public-domain",
    },
}

START, END = "<!-- stats:start -->", "<!-- stats:end -->"


def build() -> dict:
    corpora = {}
    for key, c in CORPORA.items():
        corpora[key] = {
            "corpus_id": c.id,
            "source": SOURCES[key],
            "tei_path": str(c.tei.relative_to(ROOT)),
            "tei_sha256": sha256(c.tei),
            "jsonl_path": str(c.jsonl.relative_to(ROOT)),
            "jsonl_sha256": sha256(c.jsonl),
            "counts": counts(parse(c.tei).getroot()),
        }
    return {"schema_version": "1.1", "release": __version__, "corpora": corpora}


def render() -> str:
    return json.dumps(build(), ensure_ascii=False, indent=2) + "\n"


def stats_block() -> str:
    rows = [
        "| Corpus | Poems | Other entries | Couplets | Verse lines | Lines with encoded variants |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for key, data in build()["corpora"].items():
        n = data["counts"]
        rows.append(
            f"| {key.title()} | {n['poems']:,} | {n['entries']:,} | {n['couplets']:,} "
            f"| {n['lines']:,} | {n['lines_with_variants']:,} |"
        )
    return "\n".join([START, *rows, END])


def readme_with_stats() -> str:
    text = README.read_text(encoding="utf-8")
    if START not in text or END not in text:
        raise ValueError("README.md has no statistics markers")
    return re.sub(
        re.escape(START) + ".*?" + re.escape(END), lambda _: stats_block(), text, flags=re.S
    )


def write_all() -> None:
    MANIFEST.write_text(render(), encoding="utf-8")
    README.write_text(readme_with_stats(), encoding="utf-8")
    print("wrote manifest.json and README statistics")
