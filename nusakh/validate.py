"""Checks on the published files. A check that cannot run is a failure, never a pass."""

from __future__ import annotations

import json
import re

import yaml
from lxml import etree

from . import __version__, build, export, manifest
from .tei import CORPORA, MANIFEST, README, ROOT, SCHEMA, XML_ID, parse, reading_text, sha256, verse_lines

SCHEMA_SHA256 = "b0f115095ead2ccc6933aa3365c6f4a82cba3b2ec7eee7f76bb616d7a63b7e48"
POINTERS = ("target", "wit", "resp", "corresp", "sameAs", "next", "prev", "facs")
# Presentation forms such as U+FDF2 occur in the Iqbal e-text and are kept on purpose.
FORBIDDEN = re.compile("[\ufffd\u200e\u200f\u202a-\u202e\u2066-\u2069\ue000-\uf8ff]")
LOCAL_PATH = re.compile(r"/Users/|/home/|[A-Z]:\\\\")


def schema_errors(path) -> list[str]:
    if sha256(SCHEMA) != SCHEMA_SHA256:
        return ["schema/tei_all.rng is not the pinned TEI schema"]
    rng = etree.RelaxNG(etree.parse(str(SCHEMA)))
    if rng.validate(parse(path)):
        return []
    return [f"{path.name}:{e.line}: {e.message}" for e in rng.error_log]


def id_errors(root) -> list[str]:
    errors, ids = [], set()
    for el in root.iter(etree.Element):
        xid = el.get(XML_ID)
        if xid in ids and xid is not None:
            errors.append(f"duplicate xml:id {xid}")
        ids.add(xid)
    for el in root.iter(etree.Element):
        for attr in POINTERS:
            for token in (el.get(attr) or "").split():
                if token.startswith("#") and token[1:] not in ids:
                    errors.append(f"@{attr} points to missing {token}")
    return errors


def verse_errors(root) -> list[str]:
    errors = []
    for line in verse_lines(root):
        xid, text = line.get(XML_ID), reading_text(line)
        if not xid:
            errors.append(f"verse line without xml:id: {text[:40]}")
        if not text:
            errors.append(f"empty verse line {xid}")
        if FORBIDDEN.search(text):
            errors.append(f"{xid}: control, private-use or replacement character")
    return errors


def metadata_errors() -> list[str]:
    errors = []
    cff = yaml.safe_load((ROOT / "CITATION.cff").read_text(encoding="utf-8"))
    zen = json.loads((ROOT / ".zenodo.json").read_text(encoding="utf-8"))
    if cff.get("version") != __version__:
        errors.append(f"CITATION.cff version {cff.get('version')} is not {__version__}")
    if zen.get("version") != __version__:
        errors.append(f".zenodo.json version {zen.get('version')} is not {__version__}")
    if cff["title"] != zen["title"]:
        errors.append("CITATION.cff and .zenodo.json have different titles")
    cff_names = [f"{a['family-names']}, {a['given-names']}" for a in cff["authors"]]
    if cff_names != [c["name"] for c in zen["creators"]]:
        errors.append("CITATION.cff authors and .zenodo.json creators differ")
    return errors


def checks(rebuild: bool = True):
    """Yield (name, errors)."""
    for key, c in CORPORA.items():
        root = parse(c.tei).getroot()
        yield f"{key}: valid against the TEI P5 schema", schema_errors(c.tei)
        yield f"{key}: identifiers unique, references resolve", id_errors(root)
        yield f"{key}: every verse line has an id and clean text", verse_errors(root)
        yield (
            f"{key}: committed JSONL equals a fresh export",
            [] if c.jsonl.read_bytes() == export.render(c) else ["run: python -m nusakh all"],
        )
        yield (
            f"{key}: no local paths in published files",
            [p.name for p in (c.tei, c.log, c.jsonl) if LOCAL_PATH.search(p.read_text("utf-8"))],
        )
    if rebuild:
        yield "TEI equals a fresh build from source", build.stale()
    yield (
        "manifest.json equals fresh checksums and counts",
        [] if MANIFEST.read_text("utf-8") == manifest.render() else ["run: python -m nusakh all"],
    )
    yield (
        "README statistics equal fresh counts",
        [] if README.read_text("utf-8") == manifest.readme_with_stats() else ["run: python -m nusakh all"],
    )
    yield "citation metadata is consistent", metadata_errors()


def release_errors() -> list[str]:
    """Extra conditions for publishing a version."""
    errors = []
    if "dev" in __version__:
        errors.append(f"version {__version__} is a development version")
    for key, source in manifest.SOURCES.items():
        if source["rights"] == "unresolved":
            errors.append(f"{key}: source rights are unresolved (docs/RIGHTS.md)")
    return errors


def run(rebuild: bool = True, release: bool = False) -> bool:
    results = list(checks(rebuild))
    if release:
        results.append(("ready for release", release_errors()))
    for name, errors in results:
        print(("PASS  " if not errors else "FAIL  ") + name)
        for e in errors[:10]:
            print(f"      {e}")
        if len(errors) > 10:
            print(f"      ... and {len(errors) - 10} more")
    if not rebuild:
        print("NOT RUN  TEI equals a fresh build from source (--no-rebuild)")
    return not any(errors for _, errors in results)
