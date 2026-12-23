"""The Dagh pipeline must refuse anything a named person has not checked."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

from nusakh import accuracy, dagh, pagexml, validate, verification
from nusakh.tei import ROOT, T, parse

PAGE = """<?xml version="1.0" encoding="UTF-8"?>
<PcGts xmlns="http://schema.primaresearch.org/PAGE/gts/pagecontent/{ns}">
<Page imageFilename="/abs/dagh-vol1_p0012.png" imageWidth="450" imageHeight="900">
<ReadingOrder><OrderedGroup id="o"><RegionRefIndexed index="1" regionRef="r1"/>
<RegionRefIndexed index="0" regionRef="r2"/></OrderedGroup></ReadingOrder>
<TextRegion id="r1"><TextLine id="a"><Coords points="0,0 9,0 9,9"/><TextEquiv><Unicode>{second}</Unicode></TextEquiv></TextLine></TextRegion>
<TextRegion id="r2"><TextLine id="b"><Coords points="0,0 9,0 9,9"/><TextEquiv><Unicode>پہلی</Unicode></TextEquiv></TextLine></TextRegion>
</Page></PcGts>"""


class TestDagh(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.xml = self.base / "dagh-vol1_p0012.xml"
        self.write()
        self.source(publisher="P", date="1900")

    def write(self, second="دوسری", ns="2024-07-15", path=None):
        (path or self.xml).write_text(PAGE.format(ns=ns, second=second), encoding="utf-8")

    def source(self, **extra):
        data = {"title": "T", "editor": "E", "file_sha256": "0", **extra}
        (self.base / "source-vol1.json").write_text(json.dumps(data), encoding="utf-8")

    def build(self):
        return dagh.build("vol1", self.base)

    def test_both_page_versions_and_reading_order(self):
        for ns in ("2019-07-15", "2024-07-15"):
            self.write(ns=ns)
            self.assertEqual([l.text for l in pagexml.read(self.xml).lines], ["پہلی", "دوسری"])

    def test_valid_tei_with_real_page_number(self):
        verification.add(self.xml, "A. Reader", "test", base=self.base)
        out = self.base / "out.xml"
        out.write_bytes(self.build())
        self.assertEqual(validate.schema_errors(out), [])
        root = parse(out).getroot()
        self.assertEqual(validate.id_errors(root), [])
        self.assertEqual(root.find(f".//{T}pb").get("n"), "12")
        self.assertIn("A. Reader", "".join(root.itertext()))

    def test_unrecorded_page_is_refused(self):
        folder = self.base / "verified_xml"
        folder.mkdir()
        self.write(path=folder / self.xml.name)
        with self.assertRaisesRegex(ValueError, "no verification record"):
            self.build()

    def test_page_changed_after_checking_is_refused(self):
        verification.add(self.xml, "A", "test", base=self.base)
        self.write(second="بدلی", path=self.base / "verified_xml" / self.xml.name)
        with self.assertRaisesRegex(ValueError, "changed since"):
            self.build()

    def test_exporting_twice_is_not_a_second_check(self):
        for _ in range(2):
            verification.add(self.xml, "A", "test", base=self.base)
        record = verification.load(self.base)["pages"]["dagh-vol1_p0012"]
        self.assertEqual(len(record["checks"]), 1)

    def test_unidentified_source_is_refused(self):
        verification.add(self.xml, "A", "test", base=self.base)
        self.source(publisher=None, date=None)
        with self.assertRaisesRegex(ValueError, "incomplete"):
            self.build()

    def test_empty_line_is_refused(self):
        self.write(second="")
        verification.add(self.xml, "A", "test", base=self.base)
        with self.assertRaisesRegex(ValueError, "empty lines"):
            self.build()

    def test_accuracy(self):
        a, b = self.base / "a", self.base / "b"
        a.mkdir(), b.mkdir()
        self.write(path=a / self.xml.name)
        self.write(second="دوسرا", path=b / self.xml.name)
        result = accuracy.compare(a, b)
        self.assertAlmostEqual(result["character_error_rate"], 1 / 10)
        self.assertEqual(result["line_error_rate"], 0.5)


class TestVerifyApp(unittest.TestCase):
    def test_unedited_verified_page_is_exported(self):
        sys.path.insert(0, str(ROOT / "scripts" / "ocr"))
        self.addCleanup(sys.path.pop, 0)
        import verify_app
        from unittest import mock

        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "draft").mkdir()
            (tmp / "draft" / "dagh-vol1_p0012.xml").write_text("draft", encoding="utf-8")
            (tmp / "state.json").write_text('{"dagh-vol1_p0012": {"verified": true}}')
            state = verify_app.State(tmp / "state.json")
            with mock.patch.object(verification, "add") as add:
                self.assertEqual(verify_app.export_verified(state, tmp / "draft", tmp / "out", "A"), 0)
            self.assertEqual(add.call_args.args[0], tmp / "draft" / "dagh-vol1_p0012.xml")


if __name__ == "__main__":
    unittest.main()
