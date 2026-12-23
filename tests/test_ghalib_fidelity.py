"""Ghalib TEI against the pinned source: verse, notes, code points and references."""

from __future__ import annotations

import collections
import json
import re
import unittest
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path

from nusakh import build
from nusakh.ghalib.pollen_parser import (
    CommentNode,
    PollenNode,
    SExprNode,
    TagNode,
    parse_pm_file,
    parse_ptree_file,
    plain_text,
    unescape_racket_string,
)
from nusakh.ghalib.pollen_to_tei import POETRY_TAGS

PROJECT_ROOT = Path(__file__).resolve().parent.parent
UPSTREAM_DIR = PROJECT_ROOT / "sources" / "ghalib" / "upstream"
TEI_PATH = PROJECT_ROOT / "corpora" / "ghalib" / "tei" / "kulliyat-e-ghalib.xml"
LOG_PATH = PROJECT_ROOT / "corpora" / "ghalib" / "tei" / "conversion-log.json"

TEI_NS = "http://www.tei-c.org/ns/1.0"
XML_NS = "http://www.w3.org/XML/1998/namespace"
XML_ID = f"{{{XML_NS}}}id"
NS = {"tei": TEI_NS}


def norm_ws(s: str) -> str:
    """Normalize ASCII whitespace runs only — NEVER alters any Urdu char, diacritic, or ZWNJ."""
    return re.sub(r"[ \t\r\n]+", " ", s).strip()


def extract_tei_line_lemma_text(l_el: ET.Element) -> str:
    """Extract the reading text of a TEI <l>, excluding <note> bodies and taking <lem> inside <app>."""
    parts = []

    def walk(el: ET.Element, is_root: bool = False) -> None:
        tag = el.tag.split("}", 1)[1] if "}" in el.tag else el.tag
        if tag == "note":
            return
        if tag == "app":
            lem = el.find("tei:lem", NS)
            if lem is not None:
                walk(lem)
            return
        if el.text:
            parts.append(el.text)
        for ch in el:
            walk(ch)
            if ch.tail:
                parts.append(ch.tail)

    walk(l_el, is_root=True)
    return norm_ws("".join(parts))


def extract_tei_note_text(note_el: ET.Element) -> str:
    """Extract full verbatim text of a TEI <note>, including embedded <seg> attributions and <cit> couplets."""
    parts = []

    def walk(el: ET.Element) -> None:
        tag = el.tag.split("}", 1)[1] if "}" in el.tag else el.tag
        if tag in ("p", "l", "lg"):
            parts.append(" ")
        if el.text:
            parts.append(el.text)
        for ch in el:
            walk(ch)
            if ch.tail:
                parts.append(ch.tail)
        if tag in ("p", "l", "lg"):
            parts.append(" ")

    walk(note_el)
    return norm_ws("".join(parts))


def extract_pollen_poem_lines(pm_path: Path) -> list[str]:
    """Independently extract every poetic line (excluding ◊ح keys & stray U+200E line) from a Pollen file."""
    nodes, _ = parse_pm_file(pm_path)
    out_lines: list[str] = []

    def strip_fn_refs_to_text(nds: list[PollenNode]) -> str:
        buf = []
        for nd in nds:
            if isinstance(nd, str):
                buf.append(nd)
            elif isinstance(nd, TagNode):
                if nd.name == "ح":
                    continue
                buf.append(strip_fn_refs_to_text(nd.body or []))
        return "".join(buf)

    for nd in nodes:
        if isinstance(nd, TagNode) and nd.name in POETRY_TAGS:
            # Walk body, handling ◊ق and ignoring ◊شاعری-میں-سرخی
            buf: list[PollenNode] = []

            def flush_buf() -> None:
                if not buf:
                    return
                txt = strip_fn_refs_to_text(buf)
                buf.clear()
                for ln in txt.split("\n"):
                    s = ln.strip()
                    if not s or s == "\u200e":
                        continue
                    out_lines.append(norm_ws(s))

            for ch in nd.body or []:
                if isinstance(ch, TagNode) and ch.name == "ق":
                    flush_buf()
                    txt = strip_fn_refs_to_text(ch.body or [])
                    for ln in txt.split("\n"):
                        s = ln.strip()
                        if s:
                            out_lines.append(norm_ws(s))
                elif isinstance(ch, TagNode) and ch.name == "شاعری-میں-سرخی":
                    flush_buf()
                else:
                    buf.append(ch)
            flush_buf()
    return out_lines


def extract_pollen_footnotes(pm_path: Path) -> dict[str, str]:
    """Independently extract every ◊حاشیہ definition's verbatim plain text from a Pollen file."""
    nodes, _ = parse_pm_file(pm_path)
    out: dict[str, str] = {}

    def fn_plain(nds: list[PollenNode]) -> str:
        buf = []
        for x in nds:
            if isinstance(x, str):
                buf.append(x)
            elif isinstance(x, TagNode):
                if x.name == "شعر":
                    buf.append(" " + fn_plain(x.body or []) + " ")
                else:
                    buf.append(fn_plain(x.body or []))
        return "".join(buf)

    for nd in nodes:
        if isinstance(nd, TagNode) and nd.name == "حاشیہ":
            arg = (nd.args or "").strip("[]").strip()
            key = unescape_racket_string(arg[1:-1])
            out[key] = norm_ws(fn_plain(nd.body or []))
    return out


@unittest.skipUnless(UPSTREAM_DIR.exists(), "run: python -m nusakh fetch")
class TestTEIFidelity(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tree = ET.parse(TEI_PATH)
        cls.root = cls.tree.getroot()
        cls.log = json.loads(LOG_PATH.read_text(encoding="utf-8"))

    def test_03_deterministic_reproducibility(self) -> None:
        """Running the converter twice must produce byte-for-byte identical TEI-P5 XML."""
        ET.register_namespace("", "urn:other")  # what importing another tool can do
        tei, log = build.ghalib()
        self.assertTrue(tei == TEI_PATH.read_bytes(), "TEI differs from a fresh build")
        self.assertTrue(log == LOG_PATH.read_bytes(), "log differs from a fresh build")

    def test_04_structural_count_parity(self) -> None:
        """Counts of sections, radifs, poems, stanzas, hemistichs, and footnotes must match Pollen source 100%."""
        ptree = parse_ptree_file(UPSTREAM_DIR / "index.ptree")

        # Count independently across all upstream files referenced in ptree
        ptree_files: list[str] = []

        def collect(nodes):
            for n in nodes:
                ptree_files.append(n.path)
                collect(n.children)

        collect(ptree)
        self.assertEqual(len(ptree_files), 585)

        src_poems = 0
        src_lines = 0
        src_fns = 0
        for rel_html in ptree_files:
            pm = UPSTREAM_DIR / f"{rel_html}.pm"
            nodes, _ = parse_pm_file(pm)
            src_poems += sum(1 for nd in nodes if isinstance(nd, TagNode) and nd.name in POETRY_TAGS)
            src_lines += len(extract_pollen_poem_lines(pm))
            src_fns += len(extract_pollen_footnotes(pm))

        # Count in TEI (excluding embedded footnote couplets inside <note>/<cit>)
        tei_poem_types = {
            "ghazal", "qasida", "masnavi", "qita", "rubai",
            "sehra", "salam", "mukhammas", "marsiya", "entry",
        }
        tei_poems = [d for d in self.root.findall(".//tei:div", NS) if d.get("type") in tei_poem_types]
        tei_radifs = [d for d in self.root.findall(".//tei:div", NS) if d.get("type") == "radif"]
        tei_sections = [
            d for d in self.root.findall(".//tei:div", NS)
            if d.get("type") in ("section", "appendix")
        ]

        # Count main-body <lg> and <l> (those NOT inside <cit>)
        cit_lgs = set(self.root.findall(".//tei:cit//tei:lg", NS))
        cit_ls = set(self.root.findall(".//tei:cit//tei:l", NS))
        main_lgs = [lg for lg in self.root.findall(".//tei:text//tei:lg", NS) if lg not in cit_lgs]
        main_ls = [l for l in self.root.findall(".//tei:text//tei:l", NS) if l not in cit_ls]

        # Count top-level footnotes: <app> + <note> (excluding <note subtype="verbatim"> inside <app> and header <note>)
        app_verbatim_notes = set(self.root.findall(".//tei:app/tei:note", NS))
        text_notes = [n for n in self.root.findall(".//tei:text//tei:note", NS) if n not in app_verbatim_notes]
        text_apps = self.root.findall(".//tei:text//tei:app", NS)
        tei_fns_total = len(text_notes) + len(text_apps)

        self.assertEqual(len(tei_sections), 5, "Expected 1 Diwan + 4 Appendices")
        self.assertEqual(len(tei_radifs), 40, "Expected 20 Diwan radifs + 20 Appendix III radifs")
        self.assertEqual(len(tei_poems), src_poems, "Poem/entry count mismatch")
        self.assertEqual(len(main_lgs), 4321, "Main stanza/couplet count mismatch")
        self.assertEqual(len(main_ls), src_lines, "Main hemistich (<l>) count mismatch")
        self.assertEqual(len(cit_lgs), 14, "Embedded footnote couplet count mismatch")
        self.assertEqual(tei_fns_total, src_fns, "Footnote count mismatch (notes + apps)")
        self.assertEqual(tei_fns_total, 473)

    def test_05_exact_line_by_line_verse_parity(self) -> None:
        """Every single one of the 8,745 poetic hemistichs must match its Pollen source verbatim."""
        # Group TEI main <l> elements by decoded @source upstream file path
        cit_ls = set(self.root.findall(".//tei:cit//tei:l", NS))

        # Walk top-level source-bearing divs that represent individual upstream files
        by_source: dict[str, list[str]] = collections.defaultdict(list)
        file_divs = [
            d for d in self.root.findall(".//tei:text//tei:div", NS)
            if d.get("source") and d.get("type") in {
                "ghazal", "qasida", "masnavi", "qita", "rubai",
                "sehra", "salam", "mukhammas", "marsiya", "genre",
            }
        ]
        # Only take genre divs that are multi-entry files (mutafarriqat / hangami)
        for d in file_divs:
            if d.get("type") == "genre" and d.get("subtype") not in ("mutafarriqat", "hangami"):
                continue
            src_url = d.get("source", "")
            rel_pm = urllib.parse.unquote(src_url.split("/blob/", 1)[1].split("/", 1)[1])
            ls = [l for l in d.findall(".//tei:l", NS) if l not in cit_ls]
            by_source[rel_pm].extend(extract_tei_line_lemma_text(l) for l in ls)

        checked_files = 0
        checked_lines = 0
        for rel_pm, tei_lines in sorted(by_source.items()):
            pm_path = UPSTREAM_DIR / rel_pm
            self.assertTrue(pm_path.exists(), f"Missing upstream source: {rel_pm}")
            src_lines = extract_pollen_poem_lines(pm_path)
            self.assertEqual(
                len(tei_lines),
                len(src_lines),
                f"Line count mismatch in {rel_pm}: TEI={len(tei_lines)} vs Pollen={len(src_lines)}",
            )
            for idx, (t_ln, s_ln) in enumerate(zip(tei_lines, src_lines), 1):
                self.assertEqual(
                    t_ln,
                    s_ln,
                    f"Text mismatch in {rel_pm} line {idx}:\n  TEI:    {t_ln!r}\n  Pollen: {s_ln!r}",
                )
            checked_files += 1
            checked_lines += len(tei_lines)

        self.assertEqual(checked_files, 525, "Expected 525 distinct upstream poetry files checked")
        self.assertEqual(checked_lines, 8745, "Expected all 8,745 hemistichs verified verbatim")

    def test_06_exact_footnote_verbatim_parity(self) -> None:
        """All 473 footnotes (both <note> and <app>/<note subtype='verbatim'>) must preserve 100% verbatim Urdu text."""
        # Collect every footnote in upstream keyed by (rel_pm, fn_key)
        src_notes: dict[tuple[str, str], str] = {}
        for pm in sorted(UPSTREAM_DIR.rglob("*.html.pm")):
            rel_pm = pm.relative_to(UPSTREAM_DIR).as_posix()
            for k, txt in extract_pollen_footnotes(pm).items():
                src_notes[(rel_pm, k)] = txt
        self.assertEqual(len(src_notes), 473)

        # Collect every footnote in TEI along with its nearest ancestor @source file
        tei_notes: dict[tuple[str, str], str] = {}

        def walk(el: ET.Element, cur_source: str) -> None:
            tag = el.tag.split("}", 1)[1] if "}" in el.tag else el.tag
            src = el.get("source") or cur_source
            if tag == "app":
                rel_pm = urllib.parse.unquote(src.split("/blob/", 1)[1].split("/", 1)[1])
                vnote = el.find("tei:note[@subtype='verbatim']", NS)
                self.assertIsNotNone(vnote, f"Missing verbatim note inside <app xml:id={el.get(XML_ID)!r}>")
                key = el.get("n", "")
                tei_notes[(rel_pm, key)] = extract_tei_note_text(vnote)
                return
            if tag == "note" and el.get("type") == "editorial":
                rel_pm = urllib.parse.unquote(src.split("/blob/", 1)[1].split("/", 1)[1])
                key = el.get("n", "")
                tei_notes[(rel_pm, key)] = extract_tei_note_text(el)
                return
            for ch in el:
                walk(ch, src)

        text_el = self.root.find("tei:text", NS)
        walk(text_el, "")

        self.assertEqual(set(tei_notes.keys()), set(src_notes.keys()), "Footnote key set mismatch!")
        for (rel_pm, key), src_txt in sorted(src_notes.items()):
            tei_txt = tei_notes[(rel_pm, key)]
            self.assertEqual(
                tei_txt,
                src_txt,
                f"Footnote text drift in {rel_pm}#{key}:\n  TEI:    {tei_txt!r}\n  Pollen: {src_txt!r}",
            )

    def test_07_urdu_unicode_and_diacritic_integrity(self) -> None:
        """Critical Urdu codepoints (ZWNJ, aerab, keheh, yeh, yeh barree, takhallus) must match source exactly."""
        # Compare all poetic lines + all footnotes codepoint-for-codepoint against upstream
        cit_ls = set(self.root.findall(".//tei:cit//tei:l", NS))
        tei_verse_text = "".join(
            extract_tei_line_lemma_text(l)
            for l in self.root.findall(".//tei:text//tei:l", NS)
            if l not in cit_ls
        )
        src_verse_text = "".join(
            ln
            for pm in sorted(UPSTREAM_DIR.rglob("*.html.pm"))
            if pm.name not in ("index.html.pm", "فہرست.html.pm") or pm.parent.name == "ضمیمہ-چہارم"
            for ln in extract_pollen_poem_lines(pm)
        )

        # Also check full TEI <text> (excluding <rdg>, <titlePage>, short <head>) for stray/forbidden chars
        parts = []

        def walk(el: ET.Element) -> None:
            tag = el.tag.split("}", 1)[1] if "}" in el.tag else el.tag
            if tag in ("rdg", "titlePage"):
                return
            if tag == "head" and el.get("type") == "short":
                return
            if el.text:
                parts.append(el.text)
            for ch in el:
                walk(ch)
                if ch.tail:
                    parts.append(ch.tail)

        walk(self.root.find("tei:text", NS))
        tei_full_text = "".join(parts)

        # Zero stray U+200E, Arabic Kaf, or Alef Maksura anywhere in <text>
        self.assertEqual(tei_full_text.count("\u200e"), 0, "Stray U+200E should have been stripped")
        self.assertEqual(tei_full_text.count("\u0643"), 0, "Unexpected Arabic Kaf U+0643")
        self.assertEqual(tei_full_text.count("\u0649"), 0, "Unexpected Alef Maksura U+0649")
        # Exact ZWNJ parity across entire <text> (76 body/prose + 1 in define-meta title of diwan-gh-alif-046 = 77)
        self.assertEqual(tei_full_text.count("\u200c"), 77, "ZWNJ U+200C count altered!")

        # Exact codepoint count equality across all 8,745 verses
        for cp, label in [
            ("\u200c", "ZWNJ"),
            ("\u064e", "Fatha"),
            ("\u064f", "Damma"),
            ("\u0650", "Kasra/Izafat"),
            ("\u0651", "Shadda"),
            ("\u0654", "Hamza above"),
            ("\u0670", "Superscript Alef"),
            ("\u0614", "Takhallus"),
            ("\u06a9", "Urdu Keheh"),
            ("\u06cc", "Urdu Farsi Yeh"),
            ("\u06d2", "Urdu Yeh Barree"),
            ("\u06c1", "Urdu Heh Goal"),
            ("\u06c2", "Heh Goal with Hamza"),
            ("\u06ba", "Noon Ghunna"),
        ]:
            self.assertEqual(
                tei_verse_text.count(cp),
                src_verse_text.count(cp),
                f"Verse count mismatch for {label} (U+{ord(cp):04X})",
            )

    def test_08_zero_dangling_xml_id_wit_and_resp_references(self) -> None:
        """Every xml:id must be unique and every #id in @target, @wit, and @resp must resolve."""
        all_ids: dict[str, str] = {}
        witness_ids: set[str] = set()

        for el in self.root.iter():
            xid = el.get(XML_ID)
            if xid is not None:
                self.assertNotIn(xid, all_ids, f"Duplicate xml:id: {xid!r}")
                tag = el.tag.split("}", 1)[1] if "}" in el.tag else el.tag
                all_ids[xid] = tag
                if tag == "witness":
                    witness_ids.add(xid)

        self.assertGreaterEqual(len(witness_ids), 20, "Expected canonical witnesses declared in <listWit>")

        for el in self.root.iter():
            for attr in ("target", "wit", "resp", "corresp"):
                val = el.get(attr)
                if not val:
                    continue
                for tok in val.split():
                    if tok.startswith("#"):
                        ref_id = tok[1:]
                        self.assertIn(ref_id, all_ids, f"Dangling {attr} reference {tok!r} on {el.tag}")
                        if attr == "wit":
                            self.assertIn(ref_id, witness_ids, f"@wit {tok!r} does not point to a <witness>!")

            src = el.get("source")
            if src and "/blob/" in src:
                rel_pm = urllib.parse.unquote(src.split("/blob/", 1)[1].split("/", 1)[1])
                self.assertTrue((UPSTREAM_DIR / rel_pm).exists(), f"Dangling @source path: {rel_pm}")


if __name__ == "__main__":
    unittest.main()
