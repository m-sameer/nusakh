"""List characters and couplets worth a second look. Nothing here changes a file."""

from __future__ import annotations

import unicodedata
from collections import Counter, defaultdict

from .tei import T, XML_ID, Corpus, in_note, parse, reading_text, verse_lines

# Arabic code points that Urdu text normally replaces with another letter.
SUSPECT = {
    "\u064a": "Arabic yeh, Urdu normally uses U+06CC",
    "\u0643": "Arabic kaf, Urdu normally uses U+06A9",
    "\u0647": "Arabic heh, Urdu normally uses U+06C1",
    "\u0649": "alef maksura, Urdu normally uses U+06CC",
    "\u0629": "teh marbuta",
    "\u06c0": "heh with yeh above, Urdu normally uses U+06C2",
}


def report(corpus: Corpus) -> str:
    root = parse(corpus.tei).getroot()
    chars, where = Counter(), defaultdict(list)
    for line in verse_lines(root):
        for ch in reading_text(line):
            chars[ch] += 1
            if len(where[ch]) < 3:
                where[ch].append(line.get(XML_ID))
    out = [f"# {corpus.id}", "", "Unusual code points in verse:"]
    for ch, n in sorted(chars.items()):
        rare = n <= 3 and not ch.isspace()
        if ch in SUSPECT or rare:
            why = SUSPECT.get(ch, "rare")
            label = unicodedata.name(ch, "?")
            out.append(f"  U+{ord(ch):04X} {label} x{n}: {why}; {', '.join(where[ch])}")
    out += ["", "Couplets without two lines (excluding divided couplets):"]
    for lg in root.iter(f"{T}lg"):
        if lg.get("type") == "couplet" and not lg.get("part") and not in_note(lg):
            if len(lg.findall(f"{T}l")) != 2:
                out.append(f"  {lg.get(XML_ID)}")
    return "\n".join(out)
