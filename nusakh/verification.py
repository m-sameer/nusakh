"""Who checked which page, when, and exactly which file they checked.

corpora/dagh/verification.json is the only evidence of human verification. A page
counts as verified only while its file still has the recorded SHA-256.
"""

from __future__ import annotations

import json
import shutil
from datetime import date
from pathlib import Path

from .pagexml import read
from .tei import ROOT, sha256

DAGH = ROOT / "corpora" / "dagh"


def load(base: Path = DAGH) -> dict:
    path = base / "verification.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"pages": {}}


def add(xml: Path, by: str, tool: str, on: str | None = None, base: Path = DAGH) -> None:
    """Copy a checked page into verified_xml and record the check."""
    if not by.strip():
        raise ValueError("the name of the person who checked the page is required")
    xml = Path(xml)
    page = read(xml)
    dest = base / "verified_xml" / xml.name
    dest.parent.mkdir(parents=True, exist_ok=True)
    if xml.resolve() != dest.resolve():
        shutil.copyfile(xml, dest)
    data = load(base)
    digest = sha256(dest)
    old = data["pages"].get(page.name)
    checks = old["checks"] if old and old["sha256"] == digest else []
    check = {"by": by.strip(), "on": on or date.today().isoformat(), "tool": tool}
    if check not in checks:  # exporting twice is not a second check
        checks.append(check)
    data["pages"][page.name] = {"sha256": digest, "checks": checks}
    data["pages"] = dict(sorted(data["pages"].items()))
    (base / "verification.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def problems(pages: list[Path], base: Path = DAGH) -> list[str]:
    records = load(base)["pages"]
    errors = []
    for path in pages:
        rec = records.get(path.stem)
        if rec is None or not rec.get("checks"):
            errors.append(f"{path.stem}: no verification record")
        elif rec["sha256"] != sha256(path):
            errors.append(f"{path.stem}: changed since it was verified")
    return errors
