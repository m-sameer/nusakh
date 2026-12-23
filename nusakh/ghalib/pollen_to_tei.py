#!/usr/bin/env python3
"""Deterministic Pollen-to-TEI-P5 converter for saadatm/ghalib (Kulliyat-e Ghalib, Urdu).

Usage:
    python3 -m converter.pollen_to_tei \
        --upstream upstream \
        --output tei/kulliyat-e-ghalib.xml \
        --log tei/conversion-log.json
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import urllib.parse
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from .apparatus import (
    classify_note_subtype,
    extract_footnote_resps,
    try_extract_line_app,
    try_extract_word_app,
)
from .pollen_parser import (
    CommentNode,
    PollenNode,
    PtreeNode,
    SExprNode,
    TagNode,
    extract_metas,
    parse_pm_file,
    parse_ptree_file,
    plain_text,
    unescape_racket_string,
)
from .witnesses import EDITORIAL_AGENTS, FOOTNOTE_AUTHOR_RESP, WITNESSES

TEI_NS = "http://www.tei-c.org/ns/1.0"
XML_NS = "http://www.w3.org/XML/1998/namespace"
XML_ID = f"{{{XML_NS}}}id"
XML_LANG = f"{{{XML_NS}}}lang"

ET.register_namespace("", TEI_NS)

UPSTREAM_GITHUB_URL = "https://github.com/saadatm/ghalib"
UPSTREAM_LIVE_URL = "https://saadatm.github.io/ghalib"

POETRY_TAGS = {
    "غزل": ("ghazal", "couplet"),
    "قصیدہ": ("qasida", "couplet"),
    "مثنوی": ("masnavi", "couplet"),
    "قطعہ": ("qita", "couplet"),
    "رباعی": ("rubai", "quatrain"),
    "سہرا": ("sehra", "couplet"),
    "سلام": ("salam", "couplet"),
    "مخمس": ("mukhammas", "quintain"),
    "مرثیہ": ("marsiya", "sestet"),
    "شعر": ("couplet", "couplet"),
}

RADIF_SLUG: Dict[str, str] = {
    "ردیف-الف": "alif",
    "ردیف-ب": "be",
    "ردیف-ت": "te",
    "ردیف-ث": "se",
    "ردیف-ج": "jim",
    "ردیف-چ": "che",
    "ردیف-د": "dal",
    "ردیف-ر": "re",
    "ردیف-ز": "ze",
    "ردیف-س": "sin",
    "ردیف-ش": "shin",
    "ردیف-ع": "ain",
    "ردیف-غ": "ghain",
    "ردیف-ف": "fe",
    "ردیف-ک": "kaf",
    "ردیف-گ": "gaf",
    "ردیف-ل": "lam",
    "ردیف-م": "mim",
    "ردیف-ن": "nun",
    "ردیف-و": "wao",
    "ردیف-ہ": "he",
    "ردیف-ی": "ye",
    "ردیف-ے": "bari-ye",
}

RADIF_LETTER: Dict[str, str] = {
    "ردیف-الف": "الف",
    "ردیف-ب": "ب",
    "ردیف-ت": "ت",
    "ردیف-ث": "ث",
    "ردیف-ج": "ج",
    "ردیف-چ": "چ",
    "ردیف-د": "د",
    "ردیف-ر": "ر",
    "ردیف-ز": "ز",
    "ردیف-س": "س",
    "ردیف-ش": "ش",
    "ردیف-ع": "ع",
    "ردیف-غ": "غ",
    "ردیف-ف": "ف",
    "ردیف-ک": "ک",
    "ردیف-گ": "گ",
    "ردیف-ل": "ل",
    "ردیف-م": "م",
    "ردیف-ن": "ن",
    "ردیف-و": "و",
    "ردیف-ہ": "ہ",
    "ردیف-ی": "ی",
    "ردیف-ے": "ے",
}

GENRE_SLUG: Dict[str, str] = {
    "غزلیات": "ghazaliyat",
    "قصائد": "qasaid",
    "مثنوی": "masnavi",
    "سہرے": "sehre",
    "قطعات": "qitaat",
    "رباعیات": "rubaiyat",
}

FRONT_ID_MAP: Dict[str, Tuple[str, str]] = {
    "سخن-ہائے-گفتنی.html": ("front-sukhan", "preface"),
    "دیباچہ.html": ("front-dibacha", "preface"),
    "اتحاد-عمل.html": ("front-ittihad", "acknowledgments"),
    "اس-ویب-کتاب-کے-بارے-میں.html": ("front-about", "colophon"),
}

SINGLE_FILE_DIWAN_ID_MAP: Dict[str, Tuple[str, str]] = {
    "دیوان/خمسہ.html": ("diwan-khamsa", "mukhammas"),
    "دیوان/مرثیہ.html": ("diwan-marsiya", "marsiya"),
    "دیوان/سلام.html": ("diwan-salam", "salam"),
    "دیوان/متفرقات.html": ("diwan-mutafarriqat", "mutafarriqat"),
}

SINGLE_FILE_Z3_ID_MAP: Dict[str, Tuple[str, str]] = {
    "ضمیمہ-سوم/متفرقات.html": ("z3-mutafarriqat", "mutafarriqat"),
    "ضمیمہ-سوم/غالب-کے-کچھ-ہنگامی-مصرعے-اور-شعر.html": ("z3-hangami", "hangami"),
}

BLOCK_CONTAINERS = {
    "TEI",
    "teiHeader",
    "fileDesc",
    "titleStmt",
    "editionStmt",
    "publicationStmt",
    "availability",
    "sourceDesc",
    "biblFull",
    "listWit",
    "encodingDesc",
    "projectDesc",
    "editorialDecl",
    "normalization",
    "punctuation",
    "profileDesc",
    "langUsage",
    "text",
    "front",
    "body",
    "back",
    "titlePage",
    "docTitle",
    "div",
    "lg",
    "list",
    "listBibl",
    "cit",
    "quote",
    "closer",
    "argument",
    "respStmt",
    "author",
    "editor",
}


def tei_el(tag: str, attrib: Optional[Dict[str, str]] = None, text: Optional[str] = None) -> ET.Element:
    el = ET.Element(f"{{{TEI_NS}}}{tag}", attrib or {})
    if text is not None:
        el.text = text
    return el


def tei_sub(parent: ET.Element, tag: str, attrib: Optional[Dict[str, str]] = None, text: Optional[str] = None) -> ET.Element:
    el = ET.SubElement(parent, f"{{{TEI_NS}}}{tag}", attrib or {})
    if text is not None:
        el.text = text
    return el


def append_text(parent: ET.Element, s: str) -> None:
    """Append string `s` cleanly to `parent.text` or last child's `.tail`."""
    if not s:
        return
    if len(parent) == 0:
        parent.text = (parent.text or "") + s
    else:
        last = parent[-1]
        last.tail = (last.tail or "") + s


def _local_tag(el: ET.Element) -> str:
    return el.tag.split("}", 1)[1] if "}" in el.tag else el.tag


def _is_pure_container(el: ET.Element) -> bool:
    """True if `el` contains only child elements and no meaningful text nodes."""
    tag = _local_tag(el)
    if tag in BLOCK_CONTAINERS:
        return True
    if tag in ("note", "item") and len(el) > 0 and not (el.text and el.text.strip()):
        if all(not (ch.tail and ch.tail.strip()) for ch in el):
            return True
    return False


def pretty_format_xml(el: ET.Element, level: int = 0) -> None:
    """Indent element-only containers without touching whitespace inside mixed-content nodes."""
    if not _is_pure_container(el) or len(el) == 0:
        return
    indent = "\n" + "  " * (level + 1)
    closing_indent = "\n" + "  " * level
    el.text = indent
    for idx, ch in enumerate(el):
        pretty_format_xml(ch, level + 1)
        ch.tail = indent if idx < len(el) - 1 else closing_indent


def get_git_commit(repo_dir: Path) -> str:
    res = subprocess.run(
        ["git", "-C", str(repo_dir), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    )
    return res.stdout.strip()


@dataclass
class ConversionLog:
    upstream_url: str = UPSTREAM_GITHUB_URL
    upstream_commit: str = ""
    stripped_stray_bidi_lines: List[Dict[str, object]] = field(default_factory=list)
    trimmed_trailing_whitespace: List[Dict[str, object]] = field(default_factory=list)
    bracket_only_fn_refs: List[Dict[str, str]] = field(default_factory=list)
    omitted_pollen_comments: List[Dict[str, str]] = field(default_factory=list)
    apparatus_entries: List[Dict[str, object]] = field(default_factory=list)
    internal_links_resolved: List[Dict[str, str]] = field(default_factory=list)
    counts: Dict[str, int] = field(default_factory=dict)


class Converter:
    def __init__(self, upstream_dir: Path) -> None:
        self.upstream_dir = upstream_dir
        self.commit = get_git_commit(upstream_dir)
        self.log = ConversionLog(upstream_commit=self.commit)
        # Map upstream relative `.html` path -> canonical TEI xml:id
        self.path_to_id: Dict[str, str] = {}
        # Map `(upstream_rel_html, urdu_fn_key)` -> canonical TEI note/app xml:id
        self.fn_key_to_id: Dict[Tuple[str, str], str] = {}
        # Counters
        self.stats = {
            "source_pm_files_processed": 0,
            "front_divs": 0,
            "sections": 0,
            "genres": 0,
            "radifs": 0,
            "poems": 0,
            "subpoems": 0,
            "stanzas": 0,
            "lines": 0,
            "footnotes_total": 0,
            "app_entries": 0,
            "note_entries": 0,
            "embedded_fn_couplets": 0,
            "internal_refs": 0,
            "external_refs": 0,
        }

    # ------------------------------------------------------------------
    # Pass 1: Deterministic ID Assignment from index.ptree
    # ------------------------------------------------------------------
    def _assign_ids_from_ptree(self, ptree: List[PtreeNode]) -> None:
        self.path_to_id["index.html"] = "front-titlepage"
        self.path_to_id["کتابیات.html"] = "back-kitabiyat"
        for p, (xid, _) in FRONT_ID_MAP.items():
            self.path_to_id[p] = xid
        self.path_to_id["دیوان/index.html"] = "diwan"
        self.path_to_id["ضمیمہ-اول/index.html"] = "z1"
        self.path_to_id["ضمیمہ-دوم/index.html"] = "z2"
        self.path_to_id["ضمیمہ-سوم/index.html"] = "z3"
        self.path_to_id["ضمیمہ-چہارم/index.html"] = "z4"

        def assign_node(node: PtreeNode, prefix: str) -> None:
            p = node.path
            if p == "دیوان/index.html":
                for ch in node.children:
                    assign_node(ch, "diwan")
            elif p == "ضمیمہ-اول/index.html":
                for idx, ch in enumerate(node.children, 1):
                    self.path_to_id[ch.path] = f"z1-gh-{idx:03d}"
            elif p == "ضمیمہ-دوم/index.html":
                for idx, ch in enumerate(node.children, 1):
                    self.path_to_id[ch.path] = f"z2-gh-{idx:03d}"
            elif p == "ضمیمہ-سوم/index.html":
                for ch in node.children:
                    assign_node(ch, "z3")
            elif p in SINGLE_FILE_DIWAN_ID_MAP:
                self.path_to_id[p] = SINGLE_FILE_DIWAN_ID_MAP[p][0]
            elif p in SINGLE_FILE_Z3_ID_MAP:
                self.path_to_id[p] = SINGLE_FILE_Z3_ID_MAP[p][0]
            elif p.endswith("/index.html"):
                parts = p.split("/")
                folder = parts[-2]
                if folder in GENRE_SLUG:
                    gid = f"{prefix}-{GENRE_SLUG[folder]}"
                    self.path_to_id[p] = gid
                    if folder == "غزلیات":
                        for radif_node in node.children:
                            assign_node(radif_node, f"{prefix}-gh")
                    else:
                        short = {
                            "قصائد": "qs",
                            "مثنوی": "ms",
                            "سہرے": "sr",
                            "قطعات": "qt",
                            "رباعیات": "rb",
                        }[folder]
                        for idx, ch in enumerate(node.children, 1):
                            self.path_to_id[ch.path] = f"{prefix}-{short}-{idx:03d}"
                elif folder in RADIF_SLUG:
                    rslug = RADIF_SLUG[folder]
                    # Distinguish ردیف-ی vs ردیف-ے in Appendix III explicitly
                    if prefix == "z3-gh" and folder == "ردیف-ی":
                        rslug = "chhoti-ye"
                    rid = f"{prefix}-{rslug}"
                    self.path_to_id[p] = rid
                    for idx, ch in enumerate(node.children, 1):
                        self.path_to_id[ch.path] = f"{rid}-{idx:03d}"

        for top in ptree:
            assign_node(top, "")

        # Pre-scan all files to pre-assign deterministic footnote IDs so cross-file
        # fragment links (e.g. `#ح-اشعار`) resolve cleanly during pass 2.
        for rel_html, xid in self.path_to_id.items():
            pm_path = self.upstream_dir / f"{rel_html}.pm"
            if not pm_path.exists():
                continue
            nodes, _ = parse_pm_file(pm_path)
            fn_keys = self._collect_fn_ref_order(nodes)
            # In Appendix IV, poem div is z4-qadir-nama while heading lives on z4
            id_base = "z4-qadir-nama" if rel_html == "ضمیمہ-چہارم/index.html" else xid
            for idx, key in enumerate(fn_keys, 1):
                self.fn_key_to_id[(rel_html, key)] = f"{id_base}-n{idx:02d}"

    def _collect_fn_ref_order(self, nodes: Sequence[PollenNode]) -> List[str]:
        keys: List[str] = []

        def walk(nds: Sequence[PollenNode]) -> None:
            for nd in nds:
                if isinstance(nd, TagNode):
                    if nd.name == "ح":
                        key, _ = self._parse_fn_ref_tag(nd, rel_html="", log_quirk=False)
                        keys.append(key)
                    elif nd.name == "حاشیہ":
                        continue
                    elif nd.body:
                        walk(nd.body)

        walk(nodes)
        return keys

    # ------------------------------------------------------------------
    # Footnote / Link helpers
    # ------------------------------------------------------------------
    def _parse_fn_ref_tag(self, nd: TagNode, rel_html: str, log_quirk: bool = True) -> Tuple[str, str]:
        """Parse `◊ح`, returning `(key, modifier)` where modifier ∈ {inline, شروع, آخر, ساکت}."""
        if nd.body is not None:
            key = plain_text(nd.body).strip()
            if not nd.args:
                return key, "inline"
            arg = nd.args.strip("[]").strip()
            if arg.startswith("'"):
                mod = arg[1:]
                if mod in ("شروع", "آخر", "ساکت"):
                    return key, mod
            raise ValueError(f"Unexpected ◊ح args {nd.args!r} in {rel_html}")
        # Bracket-only quirk: e.g. ◊ح["قیمت-دل"]
        if nd.args:
            arg = nd.args.strip("[]").strip()
            if arg.startswith('"') and arg.endswith('"'):
                key = unescape_racket_string(arg[1:-1])
                if log_quirk and rel_html:
                    self.log.bracket_only_fn_refs.append({"file": rel_html + ".pm", "key": key, "raw": f"◊ح{nd.args}"})
                return key, "inline"
        raise ValueError(f"Malformed ◊ح tag in {rel_html}: {nd!r}")

    def _extract_fn_defs(self, nodes: Sequence[PollenNode], rel_html: str) -> Dict[str, List[PollenNode]]:
        defs: Dict[str, List[PollenNode]] = {}
        for nd in nodes:
            if isinstance(nd, TagNode) and nd.name == "حاشیہ":
                if not nd.args:
                    raise ValueError(f"Missing key in ◊حاشیہ in {rel_html}")
                arg = nd.args.strip("[]").strip()
                if not (arg.startswith('"') and arg.endswith('"')):
                    raise ValueError(f"Expected quoted key in ◊حاشیہ in {rel_html}: {arg!r}")
                key = unescape_racket_string(arg[1:-1])
                if key in defs:
                    raise ValueError(f"Duplicate ◊حاشیہ key {key!r} in {rel_html}")
                defs[key] = nd.body or []
        return defs

    def _resolve_link_target(self, raw_args: str, rel_html: str) -> Tuple[str, bool]:
        """Resolve `◊ربط[...]` URL expression to `(target_uri, is_internal)`."""
        inner = raw_args.strip("[]").strip()
        if inner == "◊github-url":
            return UPSTREAM_GITHUB_URL, False
        if inner.startswith("◊string-append[◊github-url]"):
            m = re.match(r"^◊string-append\[◊github-url\]\{([^}]*)\}$", inner)
            if not m:
                raise ValueError(f"Unrecognized ◊string-append link in {rel_html}: {inner!r}")
            return UPSTREAM_GITHUB_URL + m.group(1), False
        if inner.startswith('"') and inner.endswith('"'):
            url = unescape_racket_string(inner[1:-1])
            if url.startswith("/"):
                clean = url.lstrip("/")
                if "#" in clean:
                    page_part, frag = clean.split("#", 1)
                    if frag.startswith("ح-"):
                        fn_key = frag[2:]
                        tid = self.fn_key_to_id.get((page_part, fn_key))
                        if not tid:
                            raise ValueError(f"Unresolved internal footnote link {url!r} in {rel_html}")
                        self.log.internal_links_resolved.append({"from": rel_html + ".pm", "raw": url, "target": f"#{tid}"})
                        return f"#{tid}", True
                    raise ValueError(f"Unresolved fragment link {url!r} in {rel_html}")
                tid = self.path_to_id.get(clean)
                if not tid:
                    raise ValueError(f"Unresolved internal page link {url!r} in {rel_html}")
                self.log.internal_links_resolved.append({"from": rel_html + ".pm", "raw": url, "target": f"#{tid}"})
                return f"#{tid}", True
            return url, False
        raise ValueError(f"Unrecognized ◊ربط argument in {rel_html}: {raw_args!r}")

    def _trim_line_ws(self, text: str, rel_html: str, context: str) -> str:
        """Trim trailing ASCII spaces/tabs ONLY before actual newlines (never before inline tags)."""
        if "\n" not in text:
            return text
        lines = text.split("\n")
        out = []
        changed = False
        for idx, ln in enumerate(lines):
            if idx < len(lines) - 1:
                stripped = ln.rstrip(" \t")
                if stripped != ln:
                    changed = True
                out.append(stripped)
            else:
                out.append(ln)
        if changed:
            self.log.trimmed_trailing_whitespace.append({"file": rel_html + ".pm", "context": context})
        return "\n".join(out)

    # ------------------------------------------------------------------
    # Inline & Note Rendering
    # ------------------------------------------------------------------
    def _build_note_element(
        self,
        note_id: Optional[str],
        key: str,
        modifier: str,
        body_nodes: List[PollenNode],
        rel_html: str,
        subtype_override: Optional[str] = None,
        count_stat: bool = True,
    ) -> ET.Element:
        place_map = {
            "inline": "inline",
            "شروع": "margin-start",
            "آخر": "margin-end",
            "ساکت": "head",
        }
        resps = extract_footnote_resps(body_nodes)
        subtype = subtype_override or classify_note_subtype(body_nodes, modifier)
        attrib: Dict[str, str] = {
            "type": "editorial",
            "subtype": subtype,
            "place": place_map[modifier],
            "n": key,
        }
        if note_id:
            attrib[XML_ID] = note_id
        if resps:
            attrib["resp"] = " ".join(resps)

        note_el = tei_el("note", attrib)
        if count_stat:
            self.stats["footnotes_total"] += 1
            self.stats["note_entries"] += 1

        # Split footnote body into paragraphs/blocks (handling embedded ◊شعر and \n\n breaks)
        blocks = self._split_footnote_blocks(body_nodes, rel_html)
        if len(blocks) == 1 and blocks[0][0] == "para":
            self._append_inline_nodes(note_el, blocks[0][1], rel_html, fn_defs={})
            self._strip_edge_spaces(note_el)
        else:
            for bkind, bpayload in blocks:
                if bkind == "para":
                    p_resps = extract_footnote_resps(bpayload)
                    p_attr = {"resp": " ".join(p_resps)} if p_resps else {}
                    p_el = tei_sub(note_el, "p", p_attr)
                    self._append_inline_nodes(p_el, bpayload, rel_html, fn_defs={})
                    self._strip_edge_spaces(p_el)
                elif bkind == "poetry":
                    cit_el = tei_sub(note_el, "cit")
                    quote_el = tei_sub(cit_el, "quote")
                    self._build_embedded_couplet(quote_el, bpayload, rel_html)
        return note_el

    def _split_footnote_blocks(self, nodes: List[PollenNode], rel_html: str) -> List[Tuple[str, List[PollenNode]]]:
        """Split a footnote body into `('para', nodes)` and `('poetry', tag_body)` blocks."""
        blocks: List[Tuple[str, List[PollenNode]]] = []
        cur: List[PollenNode] = []

        def flush_cur() -> None:
            if not cur:
                return
            # Check if cur has meaningful content
            if any(
                (isinstance(x, str) and x.strip()) or isinstance(x, TagNode)
                for x in cur
            ):
                blocks.append(("para", list(cur)))
            cur.clear()

        for nd in nodes:
            if isinstance(nd, CommentNode):
                continue
            if isinstance(nd, TagNode) and nd.name == "شعر":
                flush_cur()
                blocks.append(("poetry", nd.body or []))
            elif isinstance(nd, str):
                # Split on blank line (\n[ \t]*\n+) or single newline before "مزید:"
                parts = re.split(r"\n[ \t]*\n+|\n(?=\s*مزید:)", nd)
                for idx, part in enumerate(parts):
                    if idx > 0:
                        flush_cur()
                    if part:
                        cur.append(part)
            else:
                cur.append(nd)
        flush_cur()
        return blocks

    def _build_embedded_couplet(self, parent: ET.Element, body_nodes: List[PollenNode], rel_html: str) -> None:
        self.stats["embedded_fn_couplets"] += 1
        stanzas = self._split_poetry_stanzas(body_nodes, rel_html)
        for st_kind, lines in stanzas:
            if st_kind == "heading":
                continue
            lg_el = tei_sub(parent, "lg", {"type": "couplet"})
            for lidx, lnodes in enumerate(lines, 1):
                l_el = tei_sub(lg_el, "l", {"n": str(lidx)})
                self._append_inline_nodes(l_el, lnodes, rel_html, fn_defs={})
                self._strip_edge_spaces(l_el)

    def _strip_edge_spaces(self, el: ET.Element, rel_html: Optional[str] = None, context: str = "") -> None:
        if el.text:
            el.text = el.text.lstrip(" \t\n")
        if len(el) == 0:
            if el.text:
                r = el.text.rstrip(" \t\n")
                if r != el.text and rel_html:
                    self.log.trimmed_trailing_whitespace.append({"file": rel_html + ".pm", "context": context})
                el.text = r
        else:
            last = el[-1]
            if last.tail:
                r = last.tail.rstrip(" \t\n")
                if r != last.tail and rel_html:
                    self.log.trimmed_trailing_whitespace.append({"file": rel_html + ".pm", "context": context})
                last.tail = r

    def _append_inline_nodes(
        self,
        parent: ET.Element,
        nodes: Sequence[PollenNode],
        rel_html: str,
        fn_defs: Dict[str, List[PollenNode]],
        allow_word_app: bool = False,
        line_id: Optional[str] = None,
    ) -> None:
        for nd in nodes:
            if isinstance(nd, CommentNode):
                self.log.omitted_pollen_comments.append({"file": rel_html + ".pm", "comment": nd.text})
                continue
            if isinstance(nd, SExprNode):
                continue
            if isinstance(nd, str):
                # Collapse internal single newlines inside prose paragraphs to a single space
                cleaned = self._trim_line_ws(nd, rel_html, "inline")
                cleaned = re.sub(r"[ \t]*\n[ \t]*", " ", cleaned)
                append_text(parent, cleaned)
            elif isinstance(nd, TagNode):
                t = nd.name
                if t == "ح":
                    key, mod = self._parse_fn_ref_tag(nd, rel_html)
                    if key not in fn_defs:
                        raise ValueError(f"Missing ◊حاشیہ definition for {key!r} in {rel_html}")
                    note_id = self.fn_key_to_id[(rel_html, key)]
                    body_nodes = fn_defs[key]
                    # Try conservative word-level <app> only when inside a poetic line
                    word_match = None
                    if allow_word_app and mod == "inline":
                        preceding = parent.text if len(parent) == 0 else (parent[-1].tail or "")
                        word_match = try_extract_word_app(body_nodes, mod, preceding or "")
                    if word_match is not None:
                        self._attach_word_app(parent, word_match, note_id, key, body_nodes, rel_html, line_id or "")
                    else:
                        note_el = self._build_note_element(note_id, key, mod, body_nodes, rel_html)
                        parent.append(note_el)
                elif t == "حم":
                    author = plain_text(nd.body).strip()
                    if author not in FOOTNOTE_AUTHOR_RESP:
                        raise ValueError(f"Unknown ◊حم author {author!r} in {rel_html}")
                    tei_sub(
                        parent,
                        "seg",
                        {"type": "attribution", "resp": FOOTNOTE_AUTHOR_RESP[author]},
                        text=author,
                    )
                elif t == "خک":
                    el = tei_sub(parent, "term", {"type": "headword"})
                    self._append_inline_nodes(el, nd.body or [], rel_html, fn_defs)
                elif t == "عربی":
                    el = tei_sub(parent, "foreign", {XML_LANG: "ar-Arab"})
                    self._append_inline_nodes(el, nd.body or [], rel_html, fn_defs)
                elif t == "انگریزی":
                    el = tei_sub(parent, "foreign", {XML_LANG: "en"})
                    self._append_inline_nodes(el, nd.body or [], rel_html, fn_defs)
                elif t == "سال":
                    el = tei_sub(parent, "date")
                    self._append_inline_nodes(el, nd.body or [], rel_html, fn_defs)
                elif t == "span":
                    # Observed once: ◊span[#:dir "auto"]{۱۸۶۵–۶۶}
                    el = tei_sub(parent, "date")
                    self._append_inline_nodes(el, nd.body or [], rel_html, fn_defs)
                elif t == "علامت":
                    sign = plain_text(nd.body).strip()
                    subt = "misra" if sign == "؏" else ("sheer" if sign == "؎" else "other")
                    tei_sub(parent, "seg", {"type": "poetic-sign", "subtype": subt}, text=sign)
                elif t == "ربط":
                    if not nd.args:
                        raise ValueError(f"Missing target on ◊ربط in {rel_html}")
                    target, is_internal = self._resolve_link_target(nd.args, rel_html)
                    if is_internal:
                        self.stats["internal_refs"] += 1
                    else:
                        self.stats["external_refs"] += 1
                    ref_el = tei_sub(parent, "ref", {"target": target})
                    self._append_inline_nodes(ref_el, nd.body or [], rel_html, fn_defs)
                else:
                    raise ValueError(f"Unhandled inline tag ◊{t} in {rel_html}")

    def _attach_word_app(
        self,
        parent: ET.Element,
        match,
        note_id: str,
        key: str,
        body_nodes: List[PollenNode],
        rel_html: str,
        line_id: str,
    ) -> None:
        """Replace verified preceding lemma substring in `parent` with `<app><lem>...</lem><rdg>...</rdg><note>...</note></app>`."""
        if len(parent) == 0:
            src_str = parent.text or ""
        else:
            src_str = parent[-1].tail or ""

        stripped = src_str.rstrip(" \t،؟!:")
        trailing_after_lem = src_str[len(stripped) :]
        prefix = stripped[: -len(match.lemma_text)]

        if len(parent) == 0:
            parent.text = prefix
        else:
            parent[-1].tail = prefix

        app_el = tei_sub(parent, "app", {XML_ID: note_id, "n": key})
        tei_sub(app_el, "lem", text=match.lemma_text)
        rdg_attr = {"wit": " ".join(match.wit_refs)}
        if match.resp:
            rdg_attr["resp"] = match.resp
        tei_sub(app_el, "rdg", rdg_attr, text=match.reading_text)
        verbatim_note = self._build_note_element(
            note_id=None,
            key=key,
            modifier="inline",
            body_nodes=body_nodes,
            rel_html=rel_html,
            subtype_override="verbatim",
            count_stat=False,
        )
        app_el.append(verbatim_note)
        if trailing_after_lem:
            app_el.tail = trailing_after_lem

        self.stats["footnotes_total"] += 1
        self.stats["app_entries"] += 1
        self.log.apparatus_entries.append(
            {
                "scope": "word",
                "file": rel_html + ".pm",
                "line_id": line_id,
                "app_id": note_id,
                "key": key,
                "wit": match.wit_refs,
                "lem": match.lemma_text,
                "rdg": match.reading_text,
            }
        )

    # ------------------------------------------------------------------
    # Poetry Stanza / Line Splitting & Rendering
    # ------------------------------------------------------------------
    def _split_line_nodes(self, nodes: List[PollenNode]) -> List[List[PollenNode]]:
        """Split a stanza's inline PollenNode list on `\\n` into per-line node lists."""
        lines: List[List[PollenNode]] = [[]]
        for nd in nodes:
            if isinstance(nd, str):
                parts = nd.split("\n")
                for idx, part in enumerate(parts):
                    if idx > 0:
                        lines.append([])
                    if part:
                        lines[-1].append(part)
            elif isinstance(nd, CommentNode):
                continue
            else:
                lines[-1].append(nd)
        # Filter empty lines (also catching stray U+200E-only phantom lines)
        out: List[List[PollenNode]] = []
        for lnodes in lines:
            if any(
                (isinstance(x, str) and x.strip() != "") or isinstance(x, TagNode)
                for x in lnodes
            ):
                out.append(lnodes)
        return out

    def _split_poetry_stanzas(
        self, body_nodes: List[PollenNode], rel_html: str
    ) -> List[Tuple[str, List[List[PollenNode]]]]:
        """Split a poetry tag's body into `('stanza'|'qitah'|'heading', lines_or_heading_nodes)`."""
        blocks: List[Tuple[str, List[List[PollenNode]]]] = []
        cur: List[PollenNode] = []

        def flush_cur() -> None:
            if not cur:
                return
            # Split `cur` on blank lines (\n[ \t]*\n+)
            stanzas_raw: List[List[PollenNode]] = [[]]
            for item in cur:
                if isinstance(item, str):
                    chunks = re.split(r"\n[ \t]*\n+", item)
                    for idx, ch in enumerate(chunks):
                        if idx > 0:
                            stanzas_raw.append([])
                        if ch:
                            stanzas_raw[-1].append(ch)
                else:
                    stanzas_raw[-1].append(item)
            cur.clear()
            for st in stanzas_raw:
                lines = self._split_line_nodes(st)
                # Detect and strip stray U+200E-only phantom stanza
                cleaned_lines = []
                for lnodes in lines:
                    if len(lnodes) == 1 and isinstance(lnodes[0], str) and lnodes[0].strip(" \t\r\n") == "\u200e":
                        self.log.stripped_stray_bidi_lines.append(
                            {
                                "file": rel_html + ".pm",
                                "char": "U+200E",
                                "reason": "Stray invisible LEFT-TO-RIGHT MARK on standalone trailing blank line inside poetry tag",
                            }
                        )
                        continue
                    cleaned_lines.append(lnodes)
                if cleaned_lines:
                    blocks.append(("stanza", cleaned_lines))

        for nd in body_nodes:
            if isinstance(nd, CommentNode):
                self.log.omitted_pollen_comments.append({"file": rel_html + ".pm", "comment": nd.text})
                continue
            if isinstance(nd, TagNode) and nd.name == "ق":
                flush_cur()
                lines = self._split_line_nodes(nd.body or [])
                if lines:
                    blocks.append(("qitah", lines))
            elif isinstance(nd, TagNode) and nd.name == "شاعری-میں-سرخی":
                flush_cur()
                blocks.append(("heading", [nd.body or []]))
            else:
                cur.append(nd)
        flush_cur()
        return blocks

    def _emit_poetry_into_div(
        self,
        poem_div: ET.Element,
        poem_id: str,
        poetry_tag: TagNode,
        fn_defs: Dict[str, List[PollenNode]],
        rel_html: str,
        default_stanza_type: str,
        single_line_no_lg: bool = False,
    ) -> None:
        blocks = self._split_poetry_stanzas(poetry_tag.body or [], rel_html)
        target_div = poem_div
        stanza_num = 0
        subpoem_num = 0

        for bkind, payload in blocks:
            if bkind == "heading":
                subpoem_num += 1
                self.stats["subpoems"] += 1
                h_text = plain_text(payload[0]).strip()
                subt = "ghazal" if "غزل" in h_text else "matla"
                sub_id = f"{poem_id}-sub{subpoem_num:02d}"
                target_div = tei_sub(poem_div, "div", {"type": "subpoem", "subtype": subt, XML_ID: sub_id})
                head_el = tei_sub(target_div, "head")
                self._append_inline_nodes(head_el, payload[0], rel_html, fn_defs)
                self._strip_edge_spaces(head_el)
                continue

            stanza_num += 1
            self.stats["stanzas"] += 1
            stanza_id = f"{poem_id}-s{stanza_num:02d}"

            # Standalone 1-line hemistichs (in Hangami Ash'ar): emit <lg type="hemistich"> for uniform structure
            st_type = "hemistich" if (len(payload) == 1 and single_line_no_lg) else default_stanza_type
            lg_attr: Dict[str, str] = {"type": st_type, "n": str(stanza_num), XML_ID: stanza_id}
            if bkind == "qitah":
                lg_attr["subtype"] = "qitah-band"
            lg_el = tei_sub(target_div, "lg", lg_attr)

            for lidx, lnodes in enumerate(payload, 1):
                self.stats["lines"] += 1
                line_id = f"{stanza_id}-l{lidx}"
                l_el = tei_sub(lg_el, "l", {"n": str(lidx), XML_ID: line_id})
                self._emit_poetic_line(l_el, line_id, lnodes, fn_defs, rel_html)

    def _emit_poetic_line(
        self,
        l_el: ET.Element,
        line_id: str,
        lnodes: List[PollenNode],
        fn_defs: Dict[str, List[PollenNode]],
        rel_html: str,
    ) -> None:
        # Check if line has a single start/end line-level footnote that qualifies for <app>
        fn_tags = [nd for nd in lnodes if isinstance(nd, TagNode) and nd.name == "ح"]
        if len(fn_tags) == 1:
            key, mod = self._parse_fn_ref_tag(fn_tags[0], rel_html, log_quirk=False)
            if mod in ("شروع", "آخر"):
                body_nodes = fn_defs[key]
                line_match = try_extract_line_app(body_nodes, mod)
                if line_match is not None:
                    note_id = self.fn_key_to_id[(rel_html, key)]
                    # Build <app><lem>...line without the ◊ح tag...</lem><rdg wit="...">...</rdg><note subtype="verbatim">...</note></app>
                    app_el = tei_sub(l_el, "app", {XML_ID: note_id, "n": key})
                    lem_el = tei_sub(app_el, "lem")
                    without_fn = [nd for nd in lnodes if nd is not fn_tags[0]]
                    self._append_inline_nodes(lem_el, without_fn, rel_html, fn_defs)
                    self._strip_edge_spaces(lem_el)

                    rdg_attr = {"wit": " ".join(line_match.wit_refs)}
                    if line_match.resp:
                        rdg_attr["resp"] = line_match.resp
                    tei_sub(app_el, "rdg", rdg_attr, text=line_match.reading_text)

                    verbatim_note = self._build_note_element(
                        note_id=None,
                        key=key,
                        modifier=mod,
                        body_nodes=body_nodes,
                        rel_html=rel_html,
                        subtype_override="verbatim",
                        count_stat=False,
                    )
                    app_el.append(verbatim_note)

                    self.stats["footnotes_total"] += 1
                    self.stats["app_entries"] += 1
                    self.log.apparatus_entries.append(
                        {
                            "scope": "line",
                            "file": rel_html + ".pm",
                            "line_id": line_id,
                            "app_id": note_id,
                            "key": key,
                            "wit": line_match.wit_refs,
                            "lem": "".join(lem_el.itertext()),
                            "rdg": line_match.reading_text,
                        }
                    )
                    return

        # Standard emission: inline notes & conservative word-level <app>
        self._append_inline_nodes(l_el, lnodes, rel_html, fn_defs, allow_word_app=True, line_id=line_id)
        self._strip_edge_spaces(l_el, rel_html, line_id)

    # ------------------------------------------------------------------
    # Prose, Lists, Front Matter & Bibliography Rendering
    # ------------------------------------------------------------------
    def _split_list_items(self, nodes: List[PollenNode], rel_html: str) -> List[List[PollenNode]]:
        """Split Pollen list body on 3+ newlines (`\\n[ \\t]*\\n[ \\t]*\\n+`), preserving nested lists."""
        items: List[List[PollenNode]] = [[]]
        for nd in nodes:
            if isinstance(nd, CommentNode):
                self.log.omitted_pollen_comments.append({"file": rel_html + ".pm", "comment": nd.text})
                continue
            if isinstance(nd, str):
                parts = re.split(r"\n[ \t]*\n[ \t]*\n+", nd)
                for idx, part in enumerate(parts):
                    if idx > 0:
                        items.append([])
                    if part:
                        items[-1].append(part)
            else:
                items[-1].append(nd)
        return [
            it
            for it in items
            if any((isinstance(x, str) and x.strip()) or isinstance(x, TagNode) for x in it)
        ]

    def _emit_prose_blocks(
        self,
        parent: ET.Element,
        nodes: List[PollenNode],
        fn_defs: Dict[str, List[PollenNode]],
        rel_html: str,
        emit_heading: bool = True,
    ) -> None:
        """Render prose paragraphs, lists, dl credits, subheadings (◊ذیلی-سرخی), and signatures (◊دستخط)."""
        cur_div = parent
        cur_inline: List[PollenNode] = []

        def flush_inline() -> None:
            if not cur_inline:
                return
            # Split cur_inline on blank lines (\n[ \t]*\n+) into <p> elements
            paras: List[List[PollenNode]] = [[]]
            for nd in cur_inline:
                if isinstance(nd, str):
                    parts = re.split(r"\n[ \t]*\n+", nd)
                    for idx, p in enumerate(parts):
                        if idx > 0:
                            paras.append([])
                        if p:
                            paras[-1].append(p)
                else:
                    paras[-1].append(nd)
            cur_inline.clear()
            for pnodes in paras:
                if not any((isinstance(x, str) and x.strip()) or isinstance(x, TagNode) for x in pnodes):
                    continue
                p_el = tei_sub(cur_div, "p")
                self._append_inline_nodes(p_el, pnodes, rel_html, fn_defs)
                self._strip_edge_spaces(p_el)

        subdiv_idx = 0
        for nd in nodes:
            if isinstance(nd, SExprNode):
                continue
            if isinstance(nd, CommentNode):
                self.log.omitted_pollen_comments.append({"file": rel_html + ".pm", "comment": nd.text})
                continue
            if isinstance(nd, TagNode):
                if nd.name == "حاشیہ":
                    continue
                if nd.name == "سرخی":
                    flush_inline()
                    if emit_heading:
                        h_el = tei_sub(parent, "head")
                        self._append_inline_nodes(h_el, nd.body or [], rel_html, fn_defs)
                        self._strip_edge_spaces(h_el)
                    continue
                if nd.name == "ذیلی-سرخی":
                    flush_inline()
                    subdiv_idx += 1
                    cur_div = tei_sub(
                        parent,
                        "div",
                        {"type": "subsection", XML_ID: f"{parent.get(XML_ID)}-sec{subdiv_idx}"},
                    )
                    h_el = tei_sub(cur_div, "head")
                    self._append_inline_nodes(h_el, nd.body or [], rel_html, fn_defs)
                    self._strip_edge_spaces(h_el)
                    continue
                if nd.name in ("سادہ-فہرست", "عددی-فہرست"):
                    flush_inline()
                    ltype = "ordered" if nd.name == "عددی-فہرست" else "simple"
                    self._emit_list(cur_div, nd.body or [], ltype, fn_defs, rel_html)
                    continue
                if nd.name == "کتابیات-فہرست":
                    flush_inline()
                    lb_el = tei_sub(cur_div, "listBibl")
                    for item_nodes in self._split_list_items(nd.body or [], rel_html):
                        b_el = tei_sub(lb_el, "bibl")
                        self._append_inline_nodes(b_el, item_nodes, rel_html, fn_defs)
                        self._strip_edge_spaces(b_el, rel_html, "bibl")
                    continue
                if nd.name == "dl":
                    flush_inline()
                    list_el = tei_sub(cur_div, "list", {"type": "gloss"})
                    for child in nd.body or []:
                        if isinstance(child, TagNode) and child.name == "dt":
                            lbl = tei_sub(list_el, "label")
                            self._append_inline_nodes(lbl, child.body or [], rel_html, fn_defs)
                            self._strip_edge_spaces(lbl)
                        elif isinstance(child, TagNode) and child.name == "dd":
                            itm = tei_sub(list_el, "item")
                            self._append_inline_nodes(itm, child.body or [], rel_html, fn_defs)
                            self._strip_edge_spaces(itm)
                    continue
                if nd.name == "دستخط":
                    flush_inline()
                    closer_el = tei_sub(cur_div, "closer")
                    signed_el = tei_sub(closer_el, "signed")
                    sig_lines = self._split_line_nodes(nd.body or [])
                    for sidx, slnodes in enumerate(sig_lines):
                        if sidx > 0:
                            tei_sub(signed_el, "lb")
                        self._append_inline_nodes(signed_el, slnodes, rel_html, fn_defs)
                    self._strip_edge_spaces(signed_el)
                    continue
            cur_inline.append(nd)
        flush_inline()

    def _emit_list(
        self,
        parent: ET.Element,
        body_nodes: List[PollenNode],
        ltype: str,
        fn_defs: Dict[str, List[PollenNode]],
        rel_html: str,
    ) -> None:
        list_el = tei_sub(parent, "list", {"type": ltype})
        for item_nodes in self._split_list_items(body_nodes, rel_html):
            item_el = tei_sub(list_el, "item")
            # An item may itself contain nested ◊عددی-فہرست / ◊سادہ-فہرست or multiple paragraphs
            self._emit_prose_blocks(item_el, item_nodes, fn_defs, rel_html, emit_heading=False)

    # ------------------------------------------------------------------
    # Poem File Conversion
    # ------------------------------------------------------------------
    def _upstream_source_uri(self, rel_pm: str) -> str:
        encoded = urllib.parse.quote(rel_pm, safe="/")
        return f"{UPSTREAM_GITHUB_URL}/blob/{self.commit}/{encoded}"

    def _convert_single_poem_file(
        self,
        parent: ET.Element,
        rel_html: str,
        poem_id: str,
        override_type: Optional[str] = None,
        override_subtype: Optional[str] = None,
    ) -> ET.Element:
        pm_path = self.upstream_dir / f"{rel_html}.pm"
        nodes, _ = parse_pm_file(pm_path)
        self.stats["source_pm_files_processed"] += 1
        metas = extract_metas(nodes)
        fn_defs = self._extract_fn_defs(nodes, rel_html)

        # Find poetry tag(s)
        poetry_tags = [nd for nd in nodes if isinstance(nd, TagNode) and nd.name in POETRY_TAGS]
        if len(poetry_tags) != 1:
            raise ValueError(f"Expected 1 poetry tag in {rel_html}, found {len(poetry_tags)}")
        ptag = poetry_tags[0]
        p_type, st_type = POETRY_TAGS[ptag.name]
        if override_type:
            p_type = override_type
        div_attr: Dict[str, str] = {
            "type": p_type,
            XML_ID: poem_id,
            "source": self._upstream_source_uri(f"{rel_html}.pm"),
        }
        if override_subtype:
            div_attr["subtype"] = override_subtype
        elif ptag.name == "شعر" and p_type == "ghazal":
            div_attr["subtype"] = "fard"

        poem_div = tei_sub(parent, "div", div_attr)
        self.stats["poems"] += 1

        # Emit <head> from ◊سرخی if present (preserving any inline ◊ح inside heading), else from define-meta title
        heading_tag = next((nd for nd in nodes if isinstance(nd, TagNode) and nd.name == "سرخی"), None)
        if heading_tag is not None:
            h_el = tei_sub(poem_div, "head")
            self._append_inline_nodes(h_el, heading_tag.body or [], rel_html, fn_defs)
            self._strip_edge_spaces(h_el)
        else:
            tei_sub(poem_div, "head", text=metas["title"])

        if "toc-label" in metas:
            tei_sub(poem_div, "head", {"type": "short"}, text=metas["toc-label"])
        if "breadcrumb-label" in metas:
            tei_sub(poem_div, "head", {"type": "short"}, text=metas["breadcrumb-label"])

        # Emit any static poem-level footnote (◊درمیان{◊ح['ساکت]{...}})
        for nd in nodes:
            if isinstance(nd, TagNode) and nd.name == "درمیان":
                for inner in nd.body or []:
                    if isinstance(inner, TagNode) and inner.name == "ح":
                        key, mod = self._parse_fn_ref_tag(inner, rel_html)
                        note_id = self.fn_key_to_id[(rel_html, key)]
                        poem_div.append(self._build_note_element(note_id, key, mod, fn_defs[key], rel_html))

        # Emit stanzas/lines
        self._emit_poetry_into_div(poem_div, poem_id, ptag, fn_defs, rel_html, st_type)
        return poem_div

    def _convert_multi_entry_file(self, parent: ET.Element, rel_html: str, section_id: str, subtype: str) -> None:
        """Convert `متفرقات.html.pm` and `غالب-کے-کچھ-ہنگامی-مصرعے-اور-شعر.html.pm`."""
        pm_path = self.upstream_dir / f"{rel_html}.pm"
        nodes, _ = parse_pm_file(pm_path)
        self.stats["source_pm_files_processed"] += 1
        metas = extract_metas(nodes)
        fn_defs = self._extract_fn_defs(nodes, rel_html)

        sec_div = tei_sub(
            parent,
            "div",
            {
                "type": "genre",
                "subtype": subtype,
                XML_ID: section_id,
                "source": self._upstream_source_uri(f"{rel_html}.pm"),
            },
        )
        self.stats["genres"] += 1
        heading_tag = next((nd for nd in nodes if isinstance(nd, TagNode) and nd.name == "سرخی"), None)
        if heading_tag is not None:
            h_el = tei_sub(sec_div, "head")
            self._append_inline_nodes(h_el, heading_tag.body or [], rel_html, fn_defs)
            self._strip_edge_spaces(h_el)
        else:
            tei_sub(sec_div, "head", text=metas["title"])

        # Partition top-level content nodes by ◊separator-ornament
        chunks: List[List[PollenNode]] = [[]]
        for nd in nodes:
            if isinstance(nd, SExprNode) or isinstance(nd, CommentNode):
                continue
            if isinstance(nd, TagNode) and nd.name in ("سرخی", "حاشیہ"):
                continue
            if isinstance(nd, TagNode) and nd.name == "separator-ornament":
                chunks.append([])
                continue
            chunks[-1].append(nd)

        entry_idx = 0
        for ch in chunks:
            poetry_nodes = [nd for nd in ch if isinstance(nd, TagNode) and nd.name in POETRY_TAGS]
            other_nodes = [
                nd
                for nd in ch
                if not (isinstance(nd, TagNode) and nd.name in POETRY_TAGS)
                and ((isinstance(nd, str) and nd.strip()) or isinstance(nd, TagNode))
            ]
            if poetry_nodes:
                entry_idx += 1
                eid = f"{section_id}-e{entry_idx:02d}"
                ediv = tei_sub(sec_div, "div", {"type": "entry", "n": str(entry_idx), XML_ID: eid})
                self.stats["poems"] += 1
                for ptag in poetry_nodes:
                    self._emit_poetry_into_div(
                        ediv, eid, ptag, fn_defs, rel_html, default_stanza_type="couplet", single_line_no_lg=True
                    )
                if other_nodes:
                    self._emit_prose_blocks(ediv, other_nodes, fn_defs, rel_html, emit_heading=False)
            elif other_nodes:
                # Closing editorial postscript after final separator-ornament (in Hangami Ash'ar)
                post_div = tei_sub(sec_div, "div", {"type": "postscript", XML_ID: f"{section_id}-postscript"})
                self._emit_prose_blocks(post_div, other_nodes, fn_defs, rel_html, emit_heading=False)

    # ------------------------------------------------------------------
    # Section / Index Helpers
    # ------------------------------------------------------------------
    def _populate_index_metadata(self, div_el: ET.Element, rel_html: str) -> None:
        pm_path = self.upstream_dir / f"{rel_html}.pm"
        nodes, _ = parse_pm_file(pm_path)
        self.stats["source_pm_files_processed"] += 1
        metas = extract_metas(nodes)
        fn_defs = self._extract_fn_defs(nodes, rel_html)

        heading_tag = next((nd for nd in nodes if isinstance(nd, TagNode) and nd.name == "سرخی"), None)
        if heading_tag is not None:
            h_el = tei_sub(div_el, "head")
            self._append_inline_nodes(h_el, heading_tag.body or [], rel_html, fn_defs)
            self._strip_edge_spaces(h_el)
        else:
            tei_sub(div_el, "head", text=metas["title"])

        if "breadcrumb-label" in metas:
            tei_sub(div_el, "head", {"type": "short"}, text=metas["breadcrumb-label"])
        elif "toc-label" in metas:
            tei_sub(div_el, "head", {"type": "short"}, text=metas["toc-label"])

        div_el.set("source", self._upstream_source_uri(f"{rel_html}.pm"))

        # Any introductory prose on the index page (e.g., دیوان/index, ضمیمہ-اول/index, ضمیمہ-سوم/index) -> <argument>
        intro_nodes = [
            nd
            for nd in nodes
            if not isinstance(nd, (SExprNode, CommentNode))
            and not (isinstance(nd, TagNode) and nd.name in ("سرخی", "حاشیہ"))
            and ((isinstance(nd, str) and nd.strip()) or isinstance(nd, TagNode))
        ]
        if intro_nodes:
            arg_el = tei_sub(div_el, "argument")
            self._emit_prose_blocks(arg_el, intro_nodes, fn_defs, rel_html, emit_heading=False)

    # ------------------------------------------------------------------
    # <teiHeader> Construction
    # ------------------------------------------------------------------
    def _build_tei_header(self) -> ET.Element:
        header = tei_el("teiHeader")
        file_desc = tei_sub(header, "fileDesc")

        # <titleStmt>
        title_stmt = tei_sub(file_desc, "titleStmt")
        tei_sub(title_stmt, "title", {"type": "main", XML_LANG: "ur-Arab"}, text="کُلّیاتِ غالبؔ (اردو)")
        tei_sub(title_stmt, "title", {"type": "main", XML_LANG: "en"}, text="Kulliyat-e Ghalib (Urdu)")
        tei_sub(
            title_stmt,
            "title",
            {"type": "sub", XML_LANG: "en"},
            text="TEI P5 encoding of the web edition collated by Juweria Riaz Masood and Ijaz Ubaid",
        )

        author_el = tei_sub(title_stmt, "author", {XML_ID: "ghalib"})
        tei_sub(author_el, "persName", {XML_LANG: "ur-Arab"}, text="مرزا اسد اللّٰہ خان غالبؔ")
        tei_sub(author_el, "persName", {XML_LANG: "en"}, text="Mirza Asadullah Khan Ghalib")

        editor_el = tei_sub(title_stmt, "editor", {XML_ID: "jm"})
        tei_sub(editor_el, "persName", {XML_LANG: "ur-Arab"}, text="جویریہ ریاض مسعود")
        tei_sub(editor_el, "persName", {XML_LANG: "en"}, text="Juweria Riaz Masood")

        for aid, role_en, names in EDITORIAL_AGENTS:
            rs = tei_sub(title_stmt, "respStmt", {XML_ID: aid})
            tei_sub(rs, "resp", {XML_LANG: "en"}, text=role_en)
            for name_en, name_ur in names:
                tei_sub(rs, "name", {XML_LANG: "en"}, text=name_en)
                tei_sub(rs, "name", {XML_LANG: "ur-Arab"}, text=name_ur)
        rs = tei_sub(title_stmt, "respStmt", {XML_ID: "ms"})
        tei_sub(rs, "resp", {XML_LANG: "en"}, text="TEI encoding, from the web edition")
        tei_sub(rs, "name", {XML_LANG: "en"}, text="Mohammad Sameer")

        # <editionStmt>
        ed_stmt = tei_sub(file_desc, "editionStmt")
        tei_sub(
            ed_stmt,
            "edition",
            {XML_LANG: "en"},
            text=f"TEI P5 encoding of the collated text and notes published in saadatm/ghalib (commit {self.commit[:7]}).",
        )

        # <publicationStmt>
        pub_stmt = tei_sub(file_desc, "publicationStmt")
        tei_sub(pub_stmt, "publisher", {XML_LANG: "en"}, text="nusakh")
        tei_sub(pub_stmt, "date", {"when": "2026"}, text="2026")
        avail = tei_sub(pub_stmt, "availability", {"status": "free"})
        tei_sub(
            avail,
            "licence",
            {"target": "https://creativecommons.org/publicdomain/mark/1.0/", XML_LANG: "en"},
            text="Mirza Asadullah Khan Ghalib's Urdu poetry is in the public domain.",
        )
        tei_sub(
            avail,
            "licence",
            {"target": "https://creativecommons.org/publicdomain/zero/1.0/", XML_LANG: "en"},
            text="Upstream collated Urdu text and editorial apparatus from saadatm/ghalib are dedicated to the public domain under CC0 1.0 Universal.",
        )
        tei_sub(
            avail,
            "licence",
            {"target": "https://opensource.org/licenses/MIT", XML_LANG: "en"},
            text="Upstream Pollen source code (saadatm/ghalib), TEI-P5 conversion pipeline, TEI markup tooling, and static website code are licensed under the MIT License.",
        )

        # <sourceDesc>
        source_desc = tei_sub(file_desc, "sourceDesc")
        bibl = tei_sub(source_desc, "bibl", {XML_ID: "src-saadatm-ghalib", XML_LANG: "en"})
        tei_sub(bibl, "title", text="Kulliyat-e Ghalib (Pollen Web Book)")
        tei_sub(bibl, "editor", text="Juweria Riaz Masood")
        tei_sub(bibl, "respStmt")
        # Keep <bibl> super clean and strictly TEI-P5 valid:
        bibl.remove(bibl[-1])
        tei_sub(bibl, "publisher", text="Saadat Mateen (saadatm/ghalib) / Urdu Mahfil")
        tei_sub(bibl, "date", {"when": "2021"}, text="2021–2024")
        tei_sub(bibl, "idno", {"type": "git-commit"}, text=self.commit)
        tei_sub(bibl, "ref", {"target": UPSTREAM_GITHUB_URL}, text=UPSTREAM_GITHUB_URL)
        tei_sub(bibl, "ref", {"target": UPSTREAM_LIVE_URL}, text=UPSTREAM_LIVE_URL)
        tei_sub(
            bibl,
            "note",
            text=(
                "Derived deterministically from saadatm/ghalib (Racket/Pollen web book of Juweria Masood's "
                "2019 collated Urdu Kulliyat-e Ghalib, built on the 2006–2008 Urdu Mahfil Nuskha-e UrduWeb "
                "collation by Ijaz Ubaid, Juweria Masood, and volunteers)."
            ),
        )

        list_wit = tei_sub(source_desc, "listWit")
        for w in WITNESSES:
            w_el = tei_sub(list_wit, "witness", {XML_ID: w.xml_id})
            tei_sub(w_el, "label", {XML_LANG: "ur-Arab"}, text=w.ur_label)
            append_text(w_el, f" — {w.en_label}: {w.description}")

        # <encodingDesc>
        enc_desc = tei_sub(header, "encodingDesc")
        proj_desc = tei_sub(enc_desc, "projectDesc")
        tei_sub(
            proj_desc,
            "p",
            {XML_LANG: "en"},
            text=(
                "Deterministic, reproducible AST conversion from upstream Racket/Pollen (.html.pm and index.ptree) "
                "sources into strict TEI-P5 XML. No Urdu verses or editorial notes were manually rewritten or LLM-transcribed."
            ),
        )
        ed_decl = tei_sub(enc_desc, "editorialDecl")
        norm = tei_sub(ed_decl, "normalization", {"method": "silent"})
        tei_sub(
            norm,
            "p",
            {XML_LANG: "en"},
            text=(
                "Urdu orthography and Unicode integrity are preserved verbatim: zero diacritics (aerab), izafat, "
                "ZWNJ (U+200C), Urdu keheh (U+06A9), yeh (U+06CC), or yeh barree (U+06D2) characters are altered or stripped. "
                "Source quotation marks are preserved verbatim in TEI-XML. Only a single stray invisible U+200E character on an "
                "otherwise empty trailing line (diwan-gh-ye-094) and trailing line-end ASCII spaces are trimmed and logged "
                "explicitly in tei/conversion-log.json."
            ),
        )
        punct = tei_sub(ed_decl, "punctuation", {"marks": "all"})
        tei_sub(
            punct,
            "p",
            {XML_LANG: "en"},
            text="All original Urdu punctuation marks (، ؛ ؟ ۔), poetic signs (؏ ؎), takhallus marks (ؔ), and quotation marks are preserved verbatim.",
        )
        tei_sub(enc_desc, "variantEncoding", {"method": "parallel-segmentation", "location": "internal"})

        # <profileDesc>
        prof_desc = tei_sub(header, "profileDesc")
        lang_usage = tei_sub(prof_desc, "langUsage")
        tei_sub(
            lang_usage,
            "language",
            {"ident": "ur-Arab"},
            text="Urdu in Perso-Arabic (Nastaliq) script — primary language of poetry and editorial apparatus.",
        )
        tei_sub(
            lang_usage,
            "language",
            {"ident": "ar-Arab"},
            text="Arabic in Arabic script — Quranic and classical Arabic quotations explicitly tagged in upstream.",
        )
        tei_sub(
            lang_usage,
            "language",
            {"ident": "fa-Arab"},
            text="Persian in Perso-Arabic script — Persian lexical headwords in Qadir Nama and embedded untagged Persian quotations/phrases.",
        )
        tei_sub(
            lang_usage,
            "language",
            {"ident": "en"},
            text="English in Latin script — explicitly tagged modern bibliographic/editorial terms and metadata.",
        )
        return header

    # ------------------------------------------------------------------
    # Full Document Assembly
    # ------------------------------------------------------------------
    def convert(self) -> ET.ElementTree:
        ptree = parse_ptree_file(self.upstream_dir / "index.ptree")
        self._assign_ids_from_ptree(ptree)

        tei_root = tei_el("TEI", {XML_LANG: "ur-Arab"})
        tei_root.append(self._build_tei_header())

        text_el = tei_sub(tei_root, "text")
        front_el = tei_sub(text_el, "front")
        body_el = tei_sub(text_el, "body")
        back_el = tei_sub(text_el, "back")

        # Title page from cover metadata (index.html.pm / template-index.html.p)
        tp = tei_sub(front_el, "titlePage", {XML_ID: "front-titlepage"})
        dt = tei_sub(tp, "docTitle")
        tei_sub(dt, "titlePart", {"type": "main"}, text="کُلّیاتِ غالبؔ")
        tei_sub(
            dt,
            "titlePart",
            {"type": "sub"},
            text="مرزا اسد اللّٰہ خان غالبؔ کا اردو کلام، متداول دیوان اور مستند حوالوں سے ماخوذ۔",
        )
        byline = tei_sub(tp, "byline")
        byline.text = "مُرتّبہ: "
        tei_sub(byline, "docAuthor", text="جویریہ مسعود")
        imprint = tei_sub(tp, "docImprint")
        imprint.text = "پیشکش: "
        tei_sub(imprint, "publisher", text="اردو محفل")
        # Count index.html.pm as accounted for
        self.stats["source_pm_files_processed"] += 1

        for top in ptree:
            p = top.path
            if p == "index.html":
                continue
            elif p in FRONT_ID_MAP:
                xid, dtype = FRONT_ID_MAP[p]
                self.stats["front_divs"] += 1
                pm_path = self.upstream_dir / f"{p}.pm"
                nodes, _ = parse_pm_file(pm_path)
                self.stats["source_pm_files_processed"] += 1
                fn_defs = self._extract_fn_defs(nodes, p)
                fdiv = tei_sub(
                    front_el,
                    "div",
                    {"type": dtype, XML_ID: xid, "source": self._upstream_source_uri(f"{p}.pm")},
                )
                self._emit_prose_blocks(fdiv, nodes, fn_defs, p, emit_heading=True)
            elif p == "دیوان/index.html":
                self._convert_diwan(body_el, top)
            elif p == "ضمیمہ-اول/index.html":
                self._convert_flat_appendix(back_el, top, n="1", xid="z1")
            elif p == "ضمیمہ-دوم/index.html":
                self._convert_flat_appendix(back_el, top, n="2", xid="z2")
            elif p == "ضمیمہ-سوم/index.html":
                self._convert_appendix_3(back_el, top)
            elif p == "ضمیمہ-چہارم/index.html":
                self._convert_appendix_4(back_el, top)
            elif p == "کتابیات.html":
                pm_path = self.upstream_dir / f"{p}.pm"
                nodes, _ = parse_pm_file(pm_path)
                self.stats["source_pm_files_processed"] += 1
                fn_defs = self._extract_fn_defs(nodes, p)
                bdiv = tei_sub(
                    back_el,
                    "div",
                    {
                        "type": "bibliography",
                        XML_ID: "back-kitabiyat",
                        "source": self._upstream_source_uri(f"{p}.pm"),
                    },
                )
                self._emit_prose_blocks(bdiv, nodes, fn_defs, p, emit_heading=True)
            else:
                raise ValueError(f"Unhandled top-level ptree entry: {p!r}")

        self.log.counts = dict(self.stats)
        pretty_format_xml(tei_root, 0)
        return ET.ElementTree(tei_root)

    def _convert_diwan(self, body_el: ET.Element, node: PtreeNode) -> None:
        self.stats["sections"] += 1
        diwan_div = tei_sub(body_el, "div", {"type": "section", "subtype": "diwan", XML_ID: "diwan"})
        self._populate_index_metadata(diwan_div, node.path)

        for ch in node.children:
            p = ch.path
            if p in SINGLE_FILE_DIWAN_ID_MAP:
                xid, kind = SINGLE_FILE_DIWAN_ID_MAP[p]
                if kind == "mutafarriqat":
                    self._convert_multi_entry_file(diwan_div, p, xid, subtype="mutafarriqat")
                else:
                    self._convert_single_poem_file(diwan_div, p, xid, override_type=kind)
            elif p.endswith("/index.html"):
                self._convert_genre_dir(diwan_div, ch)
            else:
                raise ValueError(f"Unexpected child under دیوان: {p!r}")

    def _convert_genre_dir(self, parent_div: ET.Element, node: PtreeNode) -> None:
        self.stats["genres"] += 1
        folder = node.path.split("/")[-2]
        gslug = GENRE_SLUG[folder]
        gid = self.path_to_id[node.path]
        gdiv = tei_sub(parent_div, "div", {"type": "genre", "subtype": gslug, XML_ID: gid})
        self._populate_index_metadata(gdiv, node.path)

        if folder == "غزلیات":
            for rnode in node.children:
                self._convert_radif_dir(gdiv, rnode)
        else:
            for pnode in node.children:
                pid = self.path_to_id[pnode.path]
                self._convert_single_poem_file(gdiv, pnode.path, pid)

    def _convert_radif_dir(self, ghazal_div: ET.Element, node: PtreeNode) -> None:
        self.stats["radifs"] += 1
        folder = node.path.split("/")[-2]
        rid = self.path_to_id[node.path]
        letter = RADIF_LETTER[folder]
        rdiv = tei_sub(ghazal_div, "div", {"type": "radif", "n": letter, XML_ID: rid})
        self._populate_index_metadata(rdiv, node.path)

        for pnode in node.children:
            pid = self.path_to_id[pnode.path]
            self._convert_single_poem_file(rdiv, pnode.path, pid, override_type="ghazal")

    def _convert_flat_appendix(self, back_el: ET.Element, node: PtreeNode, n: str, xid: str) -> None:
        self.stats["sections"] += 1
        adiv = tei_sub(back_el, "div", {"type": "appendix", "n": n, XML_ID: xid})
        self._populate_index_metadata(adiv, node.path)
        for pnode in node.children:
            pid = self.path_to_id[pnode.path]
            self._convert_single_poem_file(adiv, pnode.path, pid, override_type="ghazal")

    def _convert_appendix_3(self, back_el: ET.Element, node: PtreeNode) -> None:
        self.stats["sections"] += 1
        adiv = tei_sub(back_el, "div", {"type": "appendix", "n": "3", XML_ID: "z3"})
        self._populate_index_metadata(adiv, node.path)
        for ch in node.children:
            p = ch.path
            if p in SINGLE_FILE_Z3_ID_MAP:
                xid, subtype = SINGLE_FILE_Z3_ID_MAP[p]
                self._convert_multi_entry_file(adiv, p, xid, subtype=subtype)
            elif p.endswith("/index.html"):
                self._convert_genre_dir(adiv, ch)
            else:
                raise ValueError(f"Unexpected child under ضمیمہ-سوم: {p!r}")

    def _convert_appendix_4(self, back_el: ET.Element, node: PtreeNode) -> None:
        self.stats["sections"] += 1
        adiv = tei_sub(back_el, "div", {"type": "appendix", "n": "4", XML_ID: "z4"})
        pm_path = self.upstream_dir / f"{node.path}.pm"
        nodes, _ = parse_pm_file(pm_path)
        self.stats["source_pm_files_processed"] += 1
        metas = extract_metas(nodes)
        fn_defs = self._extract_fn_defs(nodes, node.path)

        heading_tag = next((nd for nd in nodes if isinstance(nd, TagNode) and nd.name == "سرخی"), None)
        if heading_tag is not None:
            h_el = tei_sub(adiv, "head")
            self._append_inline_nodes(h_el, heading_tag.body or [], node.path, fn_defs)
            self._strip_edge_spaces(h_el)
        else:
            tei_sub(adiv, "head", text=metas["title"])
        if "breadcrumb-label" in metas:
            tei_sub(adiv, "head", {"type": "short"}, text=metas["breadcrumb-label"])

        # Nested <div type="masnavi" xml:id="z4-qadir-nama">
        adiv.set("source", self._upstream_source_uri(f"{node.path}.pm"))
        poem_div = tei_sub(
            adiv,
            "div",
            {
                "type": "masnavi",
                XML_ID: "z4-qadir-nama",
                "source": self._upstream_source_uri(f"{node.path}.pm"),
            },
        )
        self.stats["poems"] += 1
        tei_sub(poem_div, "head", text="قادر نامہ")
        ptag = next(nd for nd in nodes if isinstance(nd, TagNode) and nd.name == "مثنوی")
        self._emit_poetry_into_div(poem_div, "z4-qadir-nama", ptag, fn_defs, node.path, default_stanza_type="couplet")


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Convert saadatm/ghalib Pollen corpus to TEI-P5 XML.")
    parser.add_argument("--upstream", type=Path, required=True, help="Path to pinned upstream saadatm/ghalib repo.")
    parser.add_argument("--output", type=Path, required=True, help="Output TEI-P5 XML path.")
    parser.add_argument("--log", type=Path, required=True, help="Output JSON conversion/normalization log path.")
    args = parser.parse_args(argv)

    conv = Converter(args.upstream)
    tree = conv.convert()

    args.output.parent.mkdir(parents=True, exist_ok=True)
    xml_bytes = ET.tostring(tree.getroot(), encoding="utf-8", xml_declaration=True)
    args.output.write_bytes(xml_bytes + b"\n")

    args.log.parent.mkdir(parents=True, exist_ok=True)
    args.log.write_text(
        json.dumps(conv.log.__dict__, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print(f"Wrote {args.output} ({len(xml_bytes):,} bytes)")
    print(f"Wrote {args.log}")
    print("Summary counts:", json.dumps(conv.log.counts, ensure_ascii=False))
    print(f"Apparatus <app> entries extracted: {len(conv.log.apparatus_entries)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
