"""The checks themselves must fail when they should."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from lxml import etree

from nusakh import export, manifest, validate
from nusakh.tei import CORPORA, T, counts, reading_text

TEI = '<TEI xmlns="http://www.tei-c.org/ns/1.0">{}</TEI>'


class TestChecks(unittest.TestCase):
    def test_missing_schema_is_a_failure(self):
        with mock.patch.object(validate, "SCHEMA", Path("/nonexistent.rng")):
            with self.assertRaises(FileNotFoundError):
                validate.schema_errors(CORPORA["iqbal"].tei)

    def test_invalid_tei_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.xml"
            path.write_text(TEI.format("<text/>"), encoding="utf-8")
            self.assertTrue(validate.schema_errors(path))

    def test_changed_jsonl_is_reported(self):
        real = export.render
        with mock.patch.object(export, "render", lambda c: real(c) + b"x"):
            results = dict(validate.checks(rebuild=False))
        self.assertTrue(results["iqbal: committed JSONL equals a fresh export"])

    def test_duplicate_and_dangling_ids(self):
        parser = etree.XMLParser(dtd_validation=False, collect_ids=False, recover=True)
        root = etree.fromstring(
            TEI.format('<p xml:id="a"/><p xml:id="a"/><ref target="#b"/>'), parser
        )
        self.assertEqual(len(validate.id_errors(root)), 2)

    def test_release_is_blocked_while_rights_are_open(self):
        with mock.patch.dict(manifest.SOURCES["iqbal"], rights="unresolved"):
            self.assertTrue(any("rights" in e for e in validate.release_errors()))
        self.assertFalse(any("rights" in e for e in validate.release_errors()))


class TestText(unittest.TestCase):
    def test_reading_text(self):
        line = etree.fromstring(
            TEI.format("<l>a <app><lem>b</lem><rdg>X</rdg><note>N</note></app> c<note>N</note>d"
                       '<metamark function="footnote">*</metamark></l>')
        ).find(T + "l")
        self.assertEqual(reading_text(line), "a b cd")

    def test_quoted_and_divided_couplets_are_not_counted_twice(self):
        root = etree.fromstring(TEI.format(
            '<div type="ghazal"><lg type="couplet" part="I"><l>a</l></lg>'
            '<lg type="couplet" part="F"><l>b<note><lg type="couplet"><l>q</l></lg></note></l></lg></div>'
        ))
        n = counts(root)
        self.assertEqual((n["poems"], n["couplets"], n["lines"]), (1, 1, 2))


if __name__ == "__main__":
    unittest.main()
