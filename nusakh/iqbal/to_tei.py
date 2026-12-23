"""Stage 2 for Iqbal: semantic XML (sources/iqbal) to TEI P5.

Identifiers of poems and couplets are those published in v1.0.0. The numeric part
is a running counter, so the order in which couplets are visited must not change.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from lxml import etree

from ..tei import T, TEI_NS, XML_ID, XML_LANG, parse

EASTERN = str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")
MIXED = {"l", "p", "head", "note", "label", "persName", "trailer", "title", "bibl"}

# Section titles composed for this edition; the e-text words them differently.
SUPPLIED_HEADS = {
    "bd-1-nazm", "bd-1-ghazal", "bd-2-nazm", "bd-2-ghazal", "bd-3-nazm", "bd-3-ghazal",
    "ah-mutafarriq",
}


def sub(parent, tag, text=None, **attrs):
    el = etree.SubElement(parent, T + tag)
    for key, value in attrs.items():
        key = {"id": XML_ID, "lang": XML_LANG}.get(key, key)
        el.set(key, value)
    el.text = text
    return el


class Converter:
    def __init__(self, source: Path):
        self.source = source
        self.couplets = 0
        self.stanzas = 0
        self.notes = 0
        self.files = []
        editorial = json.loads((source / "editorial.json").read_text(encoding="utf-8"))
        self.divided = {}
        for pair in editorial["divided_couplets"]:
            self.divided[pair["initial"]] = ("I", "next", pair["final"])
            self.divided[pair["final"]] = ("F", "prev", pair["initial"])
        self.separated = editorial["separated_poems"]
        self.restored = {n["poem"]: n["text"] for n in editorial["restored_notes"]}
        self.headnotes = {n["poem"]: n["text"] for n in editorial["restored_headnotes"]}

    def load(self, relative):
        self.files.append(relative)
        return parse(self.source / relative).getroot()

    # -- inline content ----------------------------------------------------

    def inline(self, src, dst):
        """Copy mixed content. Unknown elements raise, so no text can be dropped silently."""
        dst.text = src.text
        for child in src:
            if child.tag == "takhallus":
                el = sub(dst, "persName", child.text, type="takhallus")
            elif child.tag == "hashiya":
                self.notes += 1
                target = child.get("target") or src.getparent().get("id")
                el = sub(dst, "note", child.text, type="footnote", place="bottom",
                         id=f"note-{target}-{self.notes:02d}")
            else:
                raise ValueError(f"unexpected <{child.tag}> inside <{src.tag}>")
            if len(child):
                raise ValueError(f"unexpected markup inside <{child.tag}>")
            el.tail = child.tail

    # -- verse -------------------------------------------------------------

    def bayt(self, bayt, parent, unit_id, n):
        misras = bayt.findall("misra")
        if len(misras) not in (1, 2) or len(misras) != len(bayt):
            raise ValueError(f"{unit_id}: unexpected structure")
        part = self.divided.get(unit_id)
        lg = sub(parent, "lg", type="couplet" if len(misras) == 2 or part else "hemistich")
        role = bayt.get("role")
        if role in ("matla", "maqta"):
            lg.set("subtype", role)
        lg.set(XML_ID, unit_id)
        lg.set("n", str(n))
        if part:
            lg.set("part", part[0])
            lg.set(part[1], f"#{part[2]}")
        for i, misra in enumerate(misras, 1):
            line_n = "2" if part and part[0] == "F" else str(i)
            self.inline(misra, sub(lg, "l", id=f"{unit_id}-l{line_n}", n=line_n))

    def next_couplet(self, poem_id):
        self.couplets += 1
        return f"{poem_id}-c{self.couplets:03d}"

    def epigraph(self, src, div, unit):
        ep = sub(div, "epigraph")
        for n, bayt in enumerate(src, 1):
            self.bayt(bayt, ep, f"{unit}-epigraph-c{n}", n)
        if src.get("source"):
            sub(ep, "bibl", src.get("source"))

    def poem(self, src, parent, poem_id):
        div = sub(parent, "div", type="poem", subtype=src.get("genre"), id=poem_id,
                  source=src.get("id"))
        for text in self.headnotes.pop(poem_id, ()):
            sub(div, "head", text, type="sub")
        n = 0
        loose = False  # keeps the v1.0.0 stanza counter in step
        for child in src:
            role = child.get("role")
            if child.tag == "heading" and role == "title":
                self.inline(child, sub(div, "head"))
            elif child.tag == "heading":
                self.inline(child, sub(div, "label", type="internal"))
            elif child.tag == "subtitle" and role == "attribution":
                self.inline(child, sub(div, "trailer", type="attribution"))
            elif child.tag == "subtitle":
                self.inline(child, sub(div, "head", type="sub"))
            elif child.tag == "bayt":
                n += 1
                if role in ("fard", "matla", "maqta"):
                    loose = False
                elif not loose:
                    self.stanzas += 1
                    loose = True
                self.bayt(child, div, self.next_couplet(poem_id), n)
            elif child.tag == "stanza":
                self.stanzas += 1
                lg = sub(div, "lg", type="stanza", id=f"{poem_id}-s{self.stanzas:02d}")
                for n, bayt in enumerate(child, 1):
                    self.bayt(bayt, lg, self.next_couplet(poem_id), n)
            elif child.tag == "hashiya":
                self.notes += 1
                sub(div, "note", child.text, type="footnote", place="bottom",
                    id=f"note-{child.get('target')}-{self.notes:02d}")
            else:
                raise ValueError(f"unexpected <{child.tag}> in poem {poem_id}")
        if poem_id in self.restored:
            sub(div, "note", self.restored.pop(poem_id), type="footnote", place="bottom",
                id=f"note-{src.get('id')}-restored")
        self.mark_note_calls(div)

    def mark_note_calls(self, div):
        """Encode footnote asterisks printed inside a verse as metamark, linked if unambiguous."""
        calls = []
        for line in div.iter(T + "l"):
            text = line.text or ""
            m = re.search(r"[*\u066d]|\u06f1\u060e", text)
            if m:
                line.text = text[: m.start()]
                mark = etree.Element(T + "metamark", function="footnote")
                mark.text, mark.tail = m.group(), text[m.end():]
                line.insert(0, mark)
                calls.append(mark)
        notes = div.findall(T + "note")
        if len(calls) == len(notes):
            for mark, note in zip(calls, notes):
                mark.set("target", "#" + note.get(XML_ID))

    def separate_poems(self, tei):
        ids = {el.get(XML_ID): el for el in tei.iter() if el.get(XML_ID)}
        for item in self.separated:
            host = ids[item["after_poem"]]
            div = etree.Element(T + "div")
            div.set("type", "poem")
            div.set("subtype", item["subtype"])
            div.set(XML_ID, item["id"])
            div.set("source", host.get("source"))
            for n, cid in enumerate(item["couplets"], 1):
                ids[cid].set("n", str(n))
                div.append(ids[cid])
            host.addnext(div)

    # -- structure ---------------------------------------------------------

    def section(self, src, parent, diwan):
        sid = src.get("id")
        div = sub(parent, "div", type="section", subtype=src.get("genre"), id=sid)
        poems = verses = 0
        for child in src:
            if child.tag == "heading":
                head = sub(div, "head")
                if sid in SUPPLIED_HEADS:
                    sub(head, "supplied", child.text, reason="editorial", resp="#ms")
                else:
                    self.inline(child, head)
            elif child.tag == "epigraph":
                self.epigraph(child, div, sid)
            elif child.tag == "poem":
                poems += 1
                self.poem(child, div, f"{diwan}-{sid}-{poems:03d}")
            elif child.tag == "p":
                self.inline(child, sub(div, "p"))
            elif child.tag == "bayt":
                verses += 1
                self.bayt(child, div, f"{sid}-c{verses}", verses)
            else:
                raise ValueError(f"unexpected <{child.tag}> in section {sid}")

    def preface(self, src, parent):
        div = sub(parent, "div", type="preface", subtype=src.get("role"), id=src.get("id"))
        for child in src:
            self.inline(child, sub(div, {"heading": "head", "p": "p"}[child.tag]))

    def book(self, src, parent):
        bid = src.get("id")
        div = sub(parent, "div", type="diwan", id=bid)
        for child in src:
            if child.tag == "heading":
                self.inline(child, sub(div, "head"))
            elif child.tag == "subtitle":
                self.inline(child, sub(div, "head", type="sub"))
            elif child.tag == "epigraph":
                self.epigraph(child, div, bid)
            elif child.tag == "include":
                self.section(self.load(child.get("src")), div, bid)
            else:
                raise ValueError(f"unexpected <{child.tag}> in book {bid}")

    # -- header ------------------------------------------------------------

    def header(self, tei, master):
        meta = master.find("metadata")
        colophon = [i.text for i in meta.iter("item")]
        h = sub(tei, "teiHeader")
        fd = sub(h, "fileDesc")

        ts = sub(fd, "titleStmt")
        sub(ts, "title", meta.findtext("title"), type="main")
        sub(ts, "title", "Kulliyat-e Iqbal (Urdu): a TEI P5 encoding of a published e-text",
            type="main", lang="en")
        author = sub(ts, "author", id="iqbal")
        sub(author, "persName", meta.findtext("author"))
        sub(author, "persName", "Muhammad Iqbal", lang="en")
        rs = sub(ts, "respStmt", id="ms")
        sub(rs, "resp", "TEI encoding, conversion software and encoding decisions", lang="en")
        sub(rs, "name", "Mohammad Sameer", lang="en")

        ps = sub(fd, "publicationStmt")
        sub(ps, "publisher", "nusakh", lang="en")
        sub(ps, "date", "2026", when="2026")
        av = sub(ps, "availability", status="unknown", lang="en")
        sub(av, "p", "Iqbal died in 1938; his poems are in the public domain in Pakistan. The "
            "rights in this particular edition, including its prefaces and editorial text, have "
            "not been cleared with Iqbal Academy Pakistan. No licence is asserted for them here. "
            "See docs/RIGHTS.md.")

        sd = sub(fd, "sourceDesc")
        bibl = sub(sd, "bibl", id="src-icl-2332", lang="en")
        sub(bibl, "title", "Kulliyat-e-Iqbal (Urdu), e-text no. 2332")
        sub(bibl, "publisher", "Iqbal Cyber Library, Iqbal Academy Pakistan")
        sub(bibl, "ref", "https://iqbalcyberlibrary.net/txt/2332.txt",
            target="https://iqbalcyberlibrary.net/txt/2332.txt")
        printed = sub(sd, "bibl", id="src-print", lang="en")
        sub(printed, "title", meta.findtext("title"), lang="ur-Arab")
        sub(printed, "publisher", "Iqbal Academy Pakistan")
        sub(printed, "pubPlace", "Lahore")
        for item in colophon:
            if item.startswith("ISBN"):
                sub(printed, "idno", item[4:].strip(), type="ISBN")
            elif item.startswith("اشاعت"):
                year = item.split()[-1].rstrip("ء").translate(EASTERN)
                sub(printed, "date", item, when=year, lang="ur-Arab")
        sub(printed, "note", "Details as given in the colophon of the e-text. The e-text has not "
            "been collated against a printed copy.")

        ed = sub(h, "encodingDesc")
        sub(sub(ed, "projectDesc", lang="en"), "p",
            "Generated by the nusakh package from the e-text, in two scripted stages. "
            "Structure (couplets, stanzas, headings, footnotes) was assigned by rule.")
        decl = sub(ed, "editorialDecl", lang="en")
        sub(sub(decl, "normalization"), "p",
            "Unicode NFC, which reorders some combining marks, and collapsed white space. "
            "No letter, vowel sign or punctuation mark is otherwise changed in verse. "
            "Apparent errors in the e-text are kept.")
        sub(sub(decl, "interpretation"), "p",
            "Pen-names are tagged only where the e-text prints the sign U+0614. Labels inside a "
            "poem (speakers, part numbers, stage directions) are encoded as label "
            "without distinguishing them. Poem titles follow the table of contents of the "
            "e-text. Section titles marked supplied are editorial. Persian verse is not yet "
            "marked with its own language code.")

        lu = sub(sub(h, "profileDesc"), "langUsage", lang="en")
        sub(lu, "language", "Urdu, including Persian verse not yet marked as such", ident="ur-Arab")
        sub(lu, "language", "Arabic", ident="ar-Arab")
        sub(lu, "language", "English (metadata)", ident="en")

    # -- document ----------------------------------------------------------

    def convert(self):
        master = self.load("kulliyat.xml")
        tei = etree.Element(T + "TEI", nsmap={None: TEI_NS})
        tei.set(XML_LANG, "ur-Arab")
        self.header(tei, master)
        text = sub(tei, "text")
        front, body = sub(text, "front"), sub(text, "body")
        for child in master.find("frontmatter"):
            if child.tag == "include":
                self.preface(self.load(child.get("src")), front)
            else:
                div = sub(front, "div", type="dedication", id="shamsa-dedication")
                for p in child:
                    out = sub(div, "p", p.text)
                    if p.get(XML_LANG) == "ar":
                        out.set(XML_LANG, "ar-Arab")
        for book in master.find("corpus"):
            self.book(book, body)
        self.separate_poems(tei)
        if self.restored or self.headnotes:
            raise ValueError("editorial.json names a poem that does not exist")
        _indent(tei)
        return tei


def _indent(el, level=0):
    """Indent element-only content; never add white space to mixed content."""
    if etree.QName(el).localname in MIXED or not len(el):
        return
    pad = "\n" + "  " * (level + 1)
    el.text = pad
    for child in el:
        _indent(child, level + 1)
        child.tail = pad
    el[-1].tail = "\n" + "  " * level


def convert(source: Path) -> tuple[bytes, bytes]:
    conv = Converter(source)
    tei = conv.convert()
    log = {
        "source": "https://iqbalcyberlibrary.net/txt/2332.txt",
        "files": conv.files,
        "couplet_counter": conv.couplets,
        "notes": conv.notes,
    }
    return (
        etree.tostring(tei, encoding="UTF-8", xml_declaration=True) + b"\n",
        (json.dumps(log, ensure_ascii=False, indent=2) + "\n").encode("utf-8"),
    )
