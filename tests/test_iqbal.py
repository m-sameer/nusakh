"""Iqbal TEI against its source, line by line."""

import re
import tempfile
import unicodedata
import unittest
from pathlib import Path

from lxml import etree

from nusakh import build
from nusakh.tei import CORPORA, T, XML_ID, parse, reading_text, verse_lines

SOURCE = build.IQBAL_DIR


def squash(s):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", s)).strip()


def letters(s):
    """Letters only, so that spacing and vowel signs in headings do not matter."""
    s = unicodedata.normalize("NFD", s)
    return re.sub(r"[^\u0621-\u063a\u0641-\u064a\u066e-\u06d3]", "", s)


def source_misras():
    def walk(el):
        if el.tag == "include":
            yield from walk(etree.parse(str(SOURCE / el.get("src"))).getroot())
            return
        if el.tag == "misra":
            yield squash("".join(el.itertext()))
        for child in el:
            yield from walk(child)

    return list(walk(etree.parse(str(SOURCE / "kulliyat.xml")).getroot()))


class TestIqbal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = parse(CORPORA["iqbal"].tei).getroot()
        cls.lines = {l.get(XML_ID): reading_text(l) for l in verse_lines(cls.root)}

    def test_every_source_verse_is_present_in_full(self):
        source = sorted(squash(re.sub(r"[*\u066d]|\u06f1\u060e", "", m)) for m in source_misras())
        self.assertEqual(source, sorted(self.lines.values()))

    def test_text_after_a_pen_name_is_kept(self):
        # v1.0.0 published this line as "اقبال".
        self.assertIn("اقبالؔ، کہ ہے قُمریِ شمشادِ معانی", self.lines.values())

    def test_divided_couplets_are_paired(self):
        parts = [lg for lg in self.root.iter(T + "lg") if lg.get("part")]
        self.assertEqual([lg.get("part") for lg in parts], ["I", "F", "I", "F"])
        self.assertEqual(parts[0].get("next"), "#" + parts[1].get(XML_ID))

    def test_quatrains_are_not_joined_to_ghazals(self):
        poem = self.root.xpath("//*[@xml:id='bal-e-jibril-bj-rubaiyat-toc01']")[0]
        self.assertEqual(poem.get("subtype"), "rubai")
        self.assertEqual(len(list(poem.iter(T + "l"))), 4)

    def test_prefaces_in_copyright_are_not_published(self):
        text = "".join(self.root.find(T + "text").itertext())
        for signature in ("جاوید اقبال", "محمد منّور"):
            self.assertNotIn(signature, text)

    def test_unknown_markup_is_an_error(self):
        from nusakh.iqbal.to_tei import Converter

        with self.assertRaises(ValueError):
            Converter(SOURCE).inline(etree.fromstring("<misra>a<b>c</b>d</misra>"), etree.Element(T + "l"))


# Lines of the e-text that are deliberately absent, or worded differently, with the reason.
ACCOUNTED = {
    74: "heading of the list of books",
    302: "present, with a footnote in the middle",
    7353: "title follows the table of contents",
    7608: "title follows the table of contents",
    8204: "title follows the table of contents",
    8298: "title follows the table of contents",
    9388: "title follows the table of contents",
}
CONTENTS = [(84, 296), (5668, 5854), (8475, 8686), (10648, 10700)]


@unittest.skipUnless(build.IQBAL_RAW.exists(), "raw e-text not present (docs/PROVENANCE.md)")
class TestIqbalRaw(unittest.TestCase):
    def test_every_line_of_the_e_text_is_accounted_for(self):
        root = parse(CORPORA["iqbal"].tei).getroot()
        have = letters("".join(root.find(T + "text").itertext()))
        raw = build.IQBAL_RAW.read_text(encoding="utf-8-sig").split("\n")
        missing = []
        for n, line in enumerate(raw, 1):
            key = letters(line)
            if n < 73 or not key or any(a <= n <= b for a, b in CONTENTS) or n in ACCOUNTED:
                continue
            if key.startswith("بسما") and "لرح" in key:  # repeated invocation
                continue
            if key not in have:
                missing.append((n, line.strip()))
        self.assertEqual(missing, [])

    def test_stage_one_is_reproducible(self):
        with tempfile.TemporaryDirectory() as tmp:
            build.segment_iqbal(Path(tmp))
            fresh = {p.relative_to(tmp): p.read_bytes() for p in Path(tmp).rglob("*.xml")}
        committed = {p.relative_to(SOURCE) for p in SOURCE.rglob("*.xml")}
        self.assertEqual(set(fresh), committed)
        for path, data in fresh.items():
            self.assertEqual((SOURCE / path).read_bytes(), data, str(path))


if __name__ == "__main__":
    unittest.main()
