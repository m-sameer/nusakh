"""Read PAGE XML of any schema version (Kraken writes 2019-07-15, LAREX 2024-07-15)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from lxml import etree

from .tei import parse

PAGE_NAME = re.compile(r"^dagh-(vol\d+)_p(\d{4})$")
NAMESPACE = re.compile(r"^http://schema\.primaresearch\.org/PAGE/gts/pagecontent/\d{4}-\d{2}-\d{2}$")


@dataclass
class Line:
    text: str
    points: str | None


@dataclass
class Page:
    name: str
    volume: str
    number: int
    width: int
    height: int
    lines: list[Line]


def _region_order(page, q):
    """Regions in the declared reading order, then any region it does not mention."""
    regions = {r.get("id"): r for r in page.iter(q("TextRegion"))}
    refs = sorted(
        page.iterfind(f"{q('ReadingOrder')}//{q('RegionRefIndexed')}"),
        key=lambda r: int(r.get("index")),
    )
    ordered = [regions.pop(r.get("regionRef")) for r in refs if r.get("regionRef") in regions]
    return ordered + list(regions.values())


def read(path: Path) -> Page:
    path = Path(path)
    m = PAGE_NAME.match(path.stem)
    if not m:
        raise ValueError(f"{path.name}: expected a name like dagh-vol1_p0012.xml")
    root = parse(path).getroot()
    ns = etree.QName(root).namespace or ""
    if not NAMESPACE.match(ns):
        raise ValueError(f"{path.name}: not a PAGE XML file (namespace {ns!r})")

    def q(tag):
        return f"{{{ns}}}{tag}"

    page = root.find(q("Page"))
    if page is None:
        raise ValueError(f"{path.name}: no <Page>")
    lines = []
    for region in _region_order(page, q):
        for tl in region.findall(q("TextLine")):
            equivs = tl.findall(q("TextEquiv"))
            equivs.sort(key=lambda e: int(e.get("index", 0)))
            text = equivs[0].findtext(q("Unicode")) if equivs else None
            coords = tl.find(q("Coords"))
            lines.append(Line((text or "").strip(), coords.get("points") if coords is not None else None))
    return Page(path.stem, m.group(1), int(m.group(2)),
                int(page.get("imageWidth")), int(page.get("imageHeight")), lines)
