"""Error rates between two transcriptions of the same pages."""

from __future__ import annotations

import unicodedata
from pathlib import Path

from .pagexml import read


def distance(a: str, b: str) -> int:
    row = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        prev, row[0] = row[0], i
        for j, cb in enumerate(b, 1):
            prev, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, prev + (ca != cb))
    return row[-1]


def compare(reference: Path, candidate: Path) -> dict:
    """Compare PAGE XML folders page by page. The reference is the checked text."""
    ref = {p.stem: p for p in Path(reference).glob("dagh-*_p*.xml")}
    cand = {p.stem: p for p in Path(candidate).glob("dagh-*_p*.xml")}
    shared = sorted(ref.keys() & cand.keys())
    if not shared:
        raise ValueError("the two folders have no page in common")
    errors = chars = lines = wrong = 0
    uneven = []
    for name in shared:
        a = [unicodedata.normalize("NFC", l.text) for l in read(ref[name]).lines]
        b = [unicodedata.normalize("NFC", l.text) for l in read(cand[name]).lines]
        ta, tb = "\n".join(a), "\n".join(b)
        errors += distance(ta, tb)
        chars += len(ta)
        if len(a) == len(b):
            lines += len(a)
            wrong += sum(x != y for x, y in zip(a, b))
        else:
            uneven.append(name)
    return {
        "pages": len(shared),
        "characters": chars,
        "character_error_rate": errors / chars if chars else None,
        "lines_compared": lines,
        "line_error_rate": wrong / lines if lines else None,
        "pages_with_different_line_counts": uneven,
    }
