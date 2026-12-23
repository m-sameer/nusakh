"""Conservative, 100%-verifiable deterministic critical apparatus extractor.

Only promotes a footnote to TEI `<app><lem>...</lem><rdg wit="...">...</rdg>
<note type="editorial" subtype="verbatim">...</note></app>` when:
  1. Line-level variant (`'شروع` or `'آخر` anchor on a line with no conflicting
     inline footnotes): single-paragraph note strictly matching a canonical
     witness list + `یہ مصرع(ہ) یوں/اس طرح (درج) ہے: ◊علامت{؏} <reading>` with
     zero trailing discursive commentary.
  2. Word/phrase-level variant (bare inline `◊ح` anchor): single-paragraph note
     strictly matching `<canonical witness(es)> میں "X" کی جگہ "Y" (درج/چھپا/لکھا ہے)۔`
     where `X` appears verbatim immediately before the `◊ح` anchor in the host line.

Every other footnote is preserved 100% verbatim as a typed `<note type="editorial">`.
Even for promoted `<app>` entries, the exact original Urdu footnote is preserved
verbatim in `<note type="editorial" subtype="verbatim">` inside `<app>` so zero
editorial wording is ever lost.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple
import re

from .pollen_parser import PollenNode, TagNode, plain_text
from .witnesses import FOOTNOTE_AUTHOR_RESP, WITNESS_ALIASES


@dataclass
class LineAppMatch:
    wit_refs: List[str]
    reading_text: str
    resp: Optional[str]


@dataclass
class WordAppMatch:
    wit_refs: List[str]
    lemma_text: str
    reading_text: str
    resp: Optional[str]


def _sorted_wit_pattern() -> str:
    return "|".join(re.escape(k) for k in sorted(WITNESS_ALIASES.keys(), key=len, reverse=True))


_WIT_SINGLE = _sorted_wit_pattern()
# One or more canonical witnesses joined by ` اور ` or `، `
_WIT_LIST = rf"(?:{_WIT_SINGLE})(?:(?:\s+اور\s+|،\s*(?:اور\s+)?)(?:{_WIT_SINGLE}))*"

_LINE_PAT_A = re.compile(
    rf"^(?P<wits>{_WIT_LIST})\s+میں\s+(?:یہ\s+مصرعہ?\s+(?:یوں|اس\s+طرح|اِس\s+طرح)(?:\s+درج)?\s+ہے|ہے)\s*[:：]\s*$"
)
_LINE_PAT_B = re.compile(
    rf"^یہ\s+مصرعہ?\s+(?P<wits>{_WIT_LIST})\s+میں\s+(?:یوں|اس\s+طرح|اِس\s+طرح)(?:\s+درج)?\s+ہے\s*[:：]\s*$"
)
_WORD_EXPLICIT_PAT = re.compile(
    rf'^(?P<wits>{_WIT_LIST})\s+میں\s+"(?P<lem>[^"]+)"\s+کی\s+جگہ\s+"(?P<rdg>[^"]+)"(?:\s+(?:درج|چھپا|لکھا)\s+ہے)?[۔.]?$'
)


def parse_witness_list(wits_str: str) -> Optional[List[str]]:
    """Resolve an Urdu witness phrase list strictly to canonical `#xml:id` tokens."""
    parts = re.split(r"\s+اور\s+|،\s*(?:اور\s+)?", wits_str.strip())
    out: List[str] = []
    for p in parts:
        p = p.strip()
        if not p:
            continue
        wid = WITNESS_ALIASES.get(p)
        if not wid:
            return None
        if wid not in out:
            out.append(wid)
    return out or None


def extract_footnote_resps(body_nodes: List[PollenNode]) -> List[str]:
    """Return ordered unique canonical `#resp` IDs from all `◊حم{...}` tags in a footnote."""
    resps: List[str] = []
    for nd in body_nodes:
        if isinstance(nd, TagNode):
            if nd.name == "حم":
                author = plain_text(nd.body).strip()
                if author not in FOOTNOTE_AUTHOR_RESP:
                    raise ValueError(f"Unknown ◊حم author: {author!r}")
                for tok in FOOTNOTE_AUTHOR_RESP[author].split():
                    if tok not in resps:
                        resps.append(tok)
            elif nd.body:
                for tok in extract_footnote_resps(nd.body):
                    if tok not in resps:
                        resps.append(tok)
    return resps


def classify_note_subtype(body_nodes: List[PollenNode], modifier: str) -> str:
    """Assign a scholarly `@subtype` (`provenance` | `variant` | `commentary`) to a note."""
    txt = plain_text(body_nodes).strip()
    if modifier == "ساکت":
        return "provenance"
    has_poetry_or_sign = any(
        isinstance(nd, TagNode) and nd.name in ("علامت", "شعر")
        for nd in body_nodes
    )
    if has_poetry_or_sign:
        return "variant"
    if re.search(
        r"(?:سے\s*(?:مزید\s*)?(?:شعر|اشعار|شامل|اضافہ|لیا\s*گیا|منقول)|"
        r"میں\s*(?:یہ\s*)?(?:شعر|اشعار|غزل)\s*نہیں|"
        r"متداول\s*دیوان\s*میں\s*(?:نہیں|درج\s*نہیں|صرف)|"
        r"کسی\s*نسخے\s*میں\s*نہیں|شامل\s*کردہ|"
        r"شائع\s*ہو(?:ئی|ا)\s*تھ(?:ی|ا)|چھپی\s*تھی|دیوان\s*میں\s*شامل\s*نہیں)",
        txt,
    ):
        return "provenance"
    if re.search(r'کی\s*جگہ|میں\s*["”]|نسخ[ۂہ]\s+[^\s]+.*(?:چھپا|درج|لکھا|ملتا)', txt):
        return "variant"
    return "commentary"


def try_extract_line_app(body_nodes: List[PollenNode], modifier: str) -> Optional[LineAppMatch]:
    """Deterministically detect an unambiguous full-line witness variant."""
    if modifier not in ("شروع", "آخر"):
        return None
    full_plain = plain_text(body_nodes)
    if "\n\n" in full_plain or "مزید:" in full_plain:
        return None

    # Expected sequence (ignoring trailing punctuation/whitespace after ◊حم):
    # [str(intro), TagNode('علامت', body=['؏']), str(reading), optional TagNode('حم'), optional str('۔')]
    # Reject if any other tags exist (e.g., ◊شعر, ◊ربط).
    cleaned: List[PollenNode] = []
    for nd in body_nodes:
        if isinstance(nd, str) and not nd.strip():
            continue
        cleaned.append(nd)

    if len(cleaned) < 3:
        return None
    if not isinstance(cleaned[0], str):
        return None
    if not (isinstance(cleaned[1], TagNode) and cleaned[1].name == "علامت" and plain_text(cleaned[1].body).strip() == "؏"):
        return None
    if not isinstance(cleaned[2], str):
        return None

    # Check tail after cleaned[2]: only optional ◊حم and optional trailing punctuation allowed
    resp_tokens: List[str] = []
    for tail in cleaned[3:]:
        if isinstance(tail, TagNode) and tail.name == "حم":
            author = plain_text(tail.body).strip()
            resp_tokens.extend(FOOTNOTE_AUTHOR_RESP[author].split())
        elif isinstance(tail, str) and tail.strip() in ("", "۔", "."):
            continue
        else:
            return None

    intro = cleaned[0].strip()
    m = _LINE_PAT_A.match(intro) or _LINE_PAT_B.match(intro)
    if not m:
        return None
    wits = parse_witness_list(m.group("wits"))
    if not wits:
        return None

    reading = cleaned[2].strip()
    # Reject if the reading text itself contains trailing editorial commentary
    if not reading or "\n" in reading:
        return None
    if re.search(r"۔\s*\S|ملاحظہ\s*ہو|متن\s*نسخ|ممکن\s*ہے|بعض\s*نسخ|سہوِ\s*کتابت", reading):
        return None
    # Strip a single trailing sentence-closing Urdu period only if no internal prose exists
    # Wait: keep exact reading text verbatim (except surrounding spaces)!
    resp = " ".join(dict.fromkeys(resp_tokens)) if resp_tokens else None
    return LineAppMatch(wit_refs=wits, reading_text=reading, resp=resp)


def try_extract_word_app(
    body_nodes: List[PollenNode],
    modifier: str,
    preceding_text: str,
) -> Optional[WordAppMatch]:
    """Deterministically detect an unambiguous explicit `"X" کی جگہ "Y"` word/phrase variant."""
    if modifier != "inline":
        return None
    full_plain = plain_text(body_nodes)
    if "\n\n" in full_plain or "مزید:" in full_plain:
        return None

    # Must contain only plain text + optional trailing ◊حم
    text_parts: List[str] = []
    resp_tokens: List[str] = []
    for nd in body_nodes:
        if isinstance(nd, str):
            text_parts.append(nd)
        elif isinstance(nd, TagNode) and nd.name == "حم":
            author = plain_text(nd.body).strip()
            resp_tokens.extend(FOOTNOTE_AUTHOR_RESP[author].split())
        else:
            return None

    core = "".join(text_parts).strip()
    m = _WORD_EXPLICIT_PAT.match(core)
    if not m:
        return None
    wits = parse_witness_list(m.group("wits"))
    if not wits:
        return None

    lem = m.group("lem").strip()
    rdg = m.group("rdg").strip()
    if not lem or not rdg:
        return None

    # Strictly verify `lem` appears verbatim immediately before the anchor (ignoring trailing space/punct)
    stripped_before = preceding_text.rstrip(" \t،؟!:")
    if not stripped_before.endswith(lem):
        return None

    resp = " ".join(dict.fromkeys(resp_tokens)) if resp_tokens else None
    return WordAppMatch(wit_refs=wits, lemma_text=lem, reading_text=rdg, resp=resp)
