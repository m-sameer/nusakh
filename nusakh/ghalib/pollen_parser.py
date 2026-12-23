"""Recursive-descent parser for Racket/Pollen lozenge (`◊`) markup and `.ptree` files.

Zero regex-based tag scraping: parses nested `◊tag[racket-args]{body}`,
`◊(s-expr)`, `◊;{block comment}`, `◊;line comment`, and balanced literal braces
exactly according to Scribble/Pollen `@`-expression rules.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Tuple, Union
import re

CMD_CHAR = "◊"
DELIM_CHARS = set(" \t\r\n()[]{}\"',`;#|" + CMD_CHAR)


@dataclass
class TagNode:
    name: str
    args: Optional[str] = None
    body: Optional[List["PollenNode"]] = None
    pos: int = 0


@dataclass
class SExprNode:
    text: str
    pos: int = 0


@dataclass
class CommentNode:
    text: str
    is_block: bool = True
    pos: int = 0


PollenNode = Union[str, TagNode, SExprNode, CommentNode]


def _is_ident_char(ch: str) -> bool:
    return ch not in DELIM_CHARS


def _parse_balanced(s: str, i: int, open_ch: str, close_ch: str) -> Tuple[str, int]:
    """Parse balanced (...) or [...] respecting Racket string literals, `;` comments, and `{...}`."""
    start = i
    if s[i] != open_ch:
        raise ValueError(f"Expected {open_ch!r} at offset {i}")
    i += 1
    depth = 1
    n = len(s)
    while i < n and depth > 0:
        c = s[i]
        if c == '"':
            i += 1
            while i < n:
                if s[i] == "\\":
                    i += 2
                elif s[i] == '"':
                    i += 1
                    break
                else:
                    i += 1
        elif c == ";":
            nl = s.find("\n", i)
            i = n if nl == -1 else nl + 1
        elif c == open_ch:
            depth += 1
            i += 1
        elif c == close_ch:
            depth -= 1
            i += 1
        elif c == "{":
            i += 1
            bdepth = 1
            while i < n and bdepth > 0:
                if s[i] == "{":
                    bdepth += 1
                elif s[i] == "}":
                    bdepth -= 1
                i += 1
            if bdepth != 0:
                raise ValueError(f"Unclosed '{{' inside {open_ch}...{close_ch} at offset {start}")
        else:
            i += 1
    if depth != 0:
        raise ValueError(f"Unclosed {open_ch!r} starting at offset {start}")
    return s[start:i], i


def parse_pollen_body(s: str, i: int = 0, stop_brace: bool = False) -> Tuple[List[PollenNode], int]:
    """Parse a Pollen text body until EOF or matching `}`."""
    nodes: List[PollenNode] = []
    buf: List[str] = []
    n = len(s)

    def flush() -> None:
        if buf:
            nodes.append("".join(buf))
            buf.clear()

    while i < n:
        c = s[i]
        if stop_brace and c == "}":
            flush()
            return nodes, i + 1
        if c == CMD_CHAR:
            flush()
            cmd_pos = i
            if i + 1 >= n:
                raise ValueError(f"Dangling {CMD_CHAR!r} at EOF (offset {i})")
            nxt = s[i + 1]
            if nxt == ";":
                if i + 2 < n and s[i + 2] == "{":
                    j = i + 3
                    bdepth = 1
                    while j < n and bdepth > 0:
                        if s[j] == "{":
                            bdepth += 1
                        elif s[j] == "}":
                            bdepth -= 1
                        j += 1
                    if bdepth != 0:
                        raise ValueError(f"Unclosed ◊;{{ comment at offset {cmd_pos}")
                    nodes.append(CommentNode(text=s[i + 3 : j - 1], is_block=True, pos=cmd_pos))
                    i = j
                else:
                    nl = s.find("\n", i + 2)
                    j = n if nl == -1 else nl + 1
                    nodes.append(CommentNode(text=s[i + 2 : j], is_block=False, pos=cmd_pos))
                    i = j
            elif nxt == "(":
                expr, j = _parse_balanced(s, i + 1, "(", ")")
                nodes.append(SExprNode(text=expr, pos=cmd_pos))
                i = j
            elif _is_ident_char(nxt):
                j = i + 1
                while j < n and _is_ident_char(s[j]):
                    j += 1
                tag_name = s[i + 1 : j]
                args: Optional[str] = None
                body: Optional[List[PollenNode]] = None
                if j < n and s[j] == "[":
                    args, j = _parse_balanced(s, j, "[", "]")
                if j < n and s[j] == "{":
                    body, j = parse_pollen_body(s, j + 1, stop_brace=True)
                nodes.append(TagNode(name=tag_name, args=args, body=body, pos=cmd_pos))
                i = j
            else:
                raise ValueError(f"Unexpected character {nxt!r} after {CMD_CHAR!r} at offset {cmd_pos}")
        elif stop_brace and c == "{":
            buf.append("{")
            i += 1
            inner, i = parse_pollen_body(s, i, stop_brace=True)
            flush()
            nodes.extend(inner)
            buf.append("}")
        else:
            buf.append(c)
            i += 1

    if stop_brace:
        raise ValueError("Unclosed '{' reached EOF")
    flush()
    return nodes, i


def parse_pm_text(text: str, source_name: str = "<string>") -> List[PollenNode]:
    m = re.match(r"^#lang\s+pollen[^\n]*\n?", text)
    if not m:
        raise ValueError(f"Missing '#lang pollen' header in {source_name}")
    nodes, end = parse_pollen_body(text, m.end(), stop_brace=False)
    if end != len(text):
        raise ValueError(f"Incomplete parse of {source_name}: stopped at {end}/{len(text)}")
    return nodes


def parse_pm_file(path: Path) -> Tuple[List[PollenNode], str]:
    raw = path.read_text(encoding="utf-8")
    return parse_pm_text(raw, str(path)), raw


def unescape_racket_string(s: str) -> str:
    """Decode Racket double-quoted string escapes."""
    out: List[str] = []
    i = 0
    n = len(s)
    while i < n:
        if s[i] == "\\" and i + 1 < n:
            nxt = s[i + 1]
            if nxt == "n":
                out.append("\n")
            elif nxt == "t":
                out.append("\t")
            elif nxt == "r":
                out.append("\r")
            else:
                out.append(nxt)
            i += 2
        else:
            out.append(s[i])
            i += 1
    return "".join(out)


def extract_metas(nodes: List[PollenNode]) -> dict[str, str]:
    """Extract all `(define-meta key "val" ...)` pairs from top-level SExprNodes."""
    metas: dict[str, str] = {}
    for nd in nodes:
        if isinstance(nd, SExprNode) and nd.text.startswith("(define-meta"):
            inner = nd.text[len("(define-meta") : -1].strip()
            # Tokenize alternating bare symbol and Racket string literal
            pos = 0
            n = len(inner)
            while pos < n:
                while pos < n and inner[pos].isspace():
                    pos += 1
                if pos >= n:
                    break
                # Read key symbol
                kstart = pos
                while pos < n and not inner[pos].isspace():
                    pos += 1
                key = inner[kstart:pos]
                while pos < n and inner[pos].isspace():
                    pos += 1
                if pos >= n or inner[pos] != '"':
                    raise ValueError(f"Expected quoted string value for meta {key!r} in {nd.text!r}")
                pos += 1
                vstart = pos
                while pos < n:
                    if inner[pos] == "\\":
                        pos += 2
                    elif inner[pos] == '"':
                        break
                    else:
                        pos += 1
                val = unescape_racket_string(inner[vstart:pos])
                pos += 1  # consume closing quote
                metas[key] = val
    return metas


@dataclass
class PtreeNode:
    path: str
    children: List["PtreeNode"] = field(default_factory=list)


def parse_ptree_file(path: Path) -> List[PtreeNode]:
    """Parse `index.ptree` into a nested PtreeNode tree."""
    nodes, _ = parse_pm_file(path)

    def build(nds: List[PollenNode]) -> List[PtreeNode]:
        items: List[PtreeNode] = []
        for nd in nds:
            if isinstance(nd, str):
                for tok in nd.split():
                    items.append(PtreeNode(path=tok))
            elif isinstance(nd, TagNode):
                items.append(PtreeNode(path=nd.name, children=build(nd.body or [])))
            elif isinstance(nd, CommentNode):
                continue
            else:
                raise ValueError(f"Unexpected node in ptree: {nd!r}")
        return items

    return build(nodes)


def plain_text(nodes: Optional[List[PollenNode]]) -> str:
    """Recursively extract all plain text from a list of Pollen nodes (ignoring comments/S-exprs)."""
    out: List[str] = []
    for nd in nodes or []:
        if isinstance(nd, str):
            out.append(nd)
        elif isinstance(nd, TagNode):
            out.append(plain_text(nd.body))
    return "".join(out)
