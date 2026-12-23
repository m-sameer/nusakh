"""Stage 1 for Iqbal: segment the plain e-text into semantic XML.

Input is the Iqbal Cyber Library file 2332.txt, checked against a pinned SHA-256.
Line numbers in this module refer to that exact file. Output is sources/iqbal/*.xml.

Changes made to the text, all documented in docs/EDITORIAL.md:
  * Unicode NFC (reorders combining marks; canonically equivalent)
  * runs of spaces and tabs collapsed
  * footnote asterisks removed where the footnote is encoded
Poem titles are taken from the table of contents of the e-text.
"""
import hashlib
import re
import unicodedata
from pathlib import Path
from lxml import etree

CONTENT = Path()
RAW_LINES: list[str] = []
RAW_SHA256 = "23faf3f4bd83eec39ab0bf0e679ad3fb4da2d9430eb3ead5d41e690d9e295ea3"

XML_NS = "http://www.w3.org/XML/1998/namespace"



def clean_text(s: str) -> str:
    """Normalize whitespace and strip any raw tatwil (U+0640) padding hacks."""
    s = unicodedata.normalize("NFC", s)
    s = re.sub(r"\u0640{2,}", "", s)
    s = re.sub(r"[ \t]+", " ", s).strip()
    return s


def norm(s: str) -> str:
    """Normalize Urdu text for reliable TOC-to-body matching."""
    s = re.sub(
        r"[\u064B-\u065F\u0670\u06D6-\u06ED\u0610-\u061A\u0654\u0655\u0674\u060C\u061B\u061F\u06D4]",
        "",
        s,
    )
    s = s.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
    s = (
        s.replace("ۀ", "ہ")
        .replace("ة", "ہ")
        .replace("ھ", "ہ")
        .replace("ه", "ہ")
        .replace("ۃ", "ہ")
    )
    s = s.replace("ي", "ی").replace("ئ", "ی").replace("ے", "ی").replace("ى", "ی")
    s = s.replace("ك", "ک").replace("ﷲ", "اللہ").replace("اﷲ", "اللہ")
    s = re.sub(r"(?<!ا)للہ", "اللہ", s)
    s = s.replace("پنچاب", "پنجاب").replace("میری", "مری").replace("کسی", "کس")
    s = re.sub(r"[٭*ؑؓؐؒؔ]", "", s)
    s = re.sub(r"[^\u0600-\u06FFa-zA-Z0-9]", "", s)
    return s


def strip_toc_num(s: str) -> str:
    s = s.strip()
    s = re.sub(r"^[۰-۹0-9]+\s*[۔.\-)]*\s*", "", s)
    s = re.sub(r"^\([۰-۹0-9]+\)\s*", "", s)
    return clean_text(s)


def is_separator_line(s: str) -> bool:
    st = s.strip()
    return len(st) >= 4 and set(st) <= set("۔-_—– ")


def is_poem_marker_line(s: str) -> bool:
    st = s.strip()
    if st in ("٭", "*"):
        return True
    if re.fullmatch(r"\(\s*[۰-۹0-9]+\s*\)", st):
        return True
    return False


def is_parenthetical(s: str) -> bool:
    st = clean_text(s)
    return (st.startswith("(") and st.endswith(")")) or (st.startswith("﴿") and st.endswith("﴾"))


def is_intro_subtitle_line(s: str) -> bool:
    """Detect 1-line poem introductory descriptions, dates, tazmin notes, children's notes, and parentheticals."""
    st = clean_text(s)
    if not st:
        return False
    if is_parenthetical(st):
        # Numbered stanza markers like (۱) are handled as poem markers, not subtitles
        if is_poem_marker_line(st):
            return False
        return True
    # Standalone year or month-year (e.g., ۱۹۱۲ء, ۱۹۳۶ء, مارچ ۱۹۰۷ء)
    if re.fullmatch(r"(?:[ء-ی]+\s+)?[۰-۹0-9]{4}ء?", st):
        return True
    # Explicit editorial description / occasion / tazmin / children's poem notes
    if any(
        kw in st
        for kw in (
            "بچوں کے لیے",
            "بچّوں کے لیے",
            "تضمین بر",
            "ماخوذ",
            "ترجمہ",
            "کے موقع پر",
            "لکھی گئی",
            "لکھے گئے",
            "لِکھّی گئی",
            "لِکھّے گئے",
            "اشبیلیہ کا بادشاہ",
            "عرب لڑکی جو طرابلس",
            "تاریخ المقری",
            "سرزمینِ اندلس میں",
        )
    ):
        return True
    # Very long prose explanation (> 68 chars) at start of poem
    if len(st) > 68:
        return True
    return False


# Known dialogue speakers and internal section subheadings inside Iqbal's dramatic/dialogue poems
SPEAKER_OR_SUBHEADING_NORMS = {
    norm(x)
    for x in [
        "رات", "شاعر", "شمع", "پروانہ", "جگنو", "مرید ہندی", "پیر رومی",
        "جبریل", "ابلیس", "شیر", "خچر", "چیونٹی", "عقاب", "یزداں",
        "نسیم", "شبنم", "پھول", "صبح", "سکندر", "قزاق",
        "پہلا مشیر", "دوسرا مشیر", "تیسرا مشیر", "چوتھا مشیر", "پانچواں مشیر",
        "تصویر", "مصور", "مردہ اپنی قبر سے", "قبر", "مردہ", "صدائے غیب", "زمین",
        "جواب خضر", "صحرا نوردی", "زندگی", "سلطنت", "سرمایہ و محنت", "دنیائے اسلام",
        "فرمان خدا", "جواب", "ق",
    ]
}


def classify_internal_heading(s: str) -> str | None:
    """Return heading role ('speaker' or 'rubric') if line is an internal speaker/section label, else None."""
    st = clean_text(s)
    if not st:
        return None
    if re.fullmatch(r"\(\s*[۰-۹0-9]+\s*\)", st):
        return "rubric"
    if is_parenthetical(st) and len(st) <= 40:
        # Stage directions / internal part labels like (جنّت میں), (فلاطُوں), (فرشتوں سے), (اپنے مُشیروں سے)
        if not any(k in st for k in ("ماخوذ", "سعدی")):
            return "rubric"
    if norm(st) in SPEAKER_OR_SUBHEADING_NORMS:
        return "speaker"
    return None


def is_trailing_attribution(s: str) -> bool:
    st = clean_text(s)
    if not st:
        return False
    if is_parenthetical(st) and any(k in st for k in ("ماخوذ", "سعدی", "ترجمہ")):
        return True
    if re.fullmatch(r"(?:[ء-ی]+\s+)?[۰-۹0-9]{4}ء?", st):
        return True
    return False


def is_inline_star_footnote(s: str) -> str | None:
    """Detect standalone footnote lines starting with ٭ or ۔۔۔۔۔۱؎ even without a separate separator line."""
    st = clean_text(s)
    if st.startswith("۔۔۔۔") and ("۱؎" in st or "٭" in st):
        fn = re.sub(r"^[۔\s]+(?:[٭*]+|[۱-۹0-9]+؎)\s*[ـ:۔]*\s*", "", st).strip()
        return fn if fn else None
    if st.startswith("٭") and len(st) > 15:
        fn = re.sub(r"^[٭*]+\s*[ـ:۔]*\s*", "", st).strip()
        return fn if fn else None
    return None


TAKHALLUS = re.compile("اقبال[\u064b-\u0652]?\u0614")


def populate_inline_with_takhallus(elem: etree._Element, text: str) -> bool:
    """Tag the pen-name only where the source prints the takhallus sign (U+0614)."""
    text = clean_text(text)
    last, pos = None, 0
    for m in TAKHALLUS.finditer(text):
        before = text[pos : m.start()]
        if last is None:
            elem.text = before or None
        else:
            last.tail = before or None
        last = etree.SubElement(elem, "takhallus")
        last.text = m.group()
        pos = m.end()
    if last is None:
        elem.text = text
        return False
    last.tail = text[pos:] or None
    return True


def extract_radif_sort_key(first_line: str) -> tuple[str, str]:
    cleaned = re.sub(r"[^\u0600-\u06FF\s]", "", first_line).strip()
    words = cleaned.split()
    last_word = words[-1] if words else ""
    sort_key = last_word[-1] if last_word else ""
    return last_word, sort_key


def parse_toc_items(ts: int, te: int) -> list[tuple[int, str]]:
    items = []
    for ln in range(ts, te + 1):
        s = RAW_LINES[ln - 1].strip()
        if not s:
            continue
        if ln == 8590 and "۱۰۸" in s:
            parts = s.split("۱۰۸")
            items.append((ln, strip_toc_num(parts[0])))
            items.append((ln, strip_toc_num("۱۰۸" + parts[1])))
            continue
        if ln in (5797, 8477):
            items[-1] = (items[-1][0], clean_text(items[-1][1] + " " + s))
            continue
        items.append((ln, strip_toc_num(s)))
    return items


def match_section_poems(
    toc_items: list[tuple[int, str]],
    bs: int,
    be: int,
    incipit: bool,
) -> list[tuple[int, str, bool]]:
    pos = bs - 1
    results = []
    for tln, title in toc_items:
        n_full = norm(title)
        m_paren = re.search(r"\(([^)]+)\)", title)
        n_paren = norm(m_paren.group(1)) if m_paren else ""
        n_before_paren = norm(re.sub(r"\([^)]*\)", "", title))

        found = None
        consumed = not incipit
        for idx in range(pos, be):
            raw_line = RAW_LINES[idx].strip()
            if not raw_line:
                continue
            nl = norm(raw_line)
            if not nl:
                continue

            if tln == 208 and nl == norm("ہلالِ عید"):
                found = idx
                consumed = True
                break

            if not incipit and raw_line.startswith("(") and raw_line.endswith(")") and not title.startswith("("):
                continue

            if incipit:
                if len(n_full) >= 6 and (
                    nl == n_full
                    or n_full in nl
                    or (len(nl) >= len(n_full) * 0.7 and nl in n_full)
                    or (len(n_full) >= 10 and nl[:9] == n_full[:9])
                ):
                    found = idx
                    consumed = False
                    break
                if n_paren and len(n_paren) >= 8 and (n_paren[:10] in nl):
                    found = idx
                    consumed = False
                    break
            else:
                if nl == n_full:
                    found = idx
                    consumed = True
                    break
                if n_before_paren and len(n_before_paren) >= 3 and nl == n_before_paren:
                    if n_paren and len(n_paren) >= 6:
                        nxt = ""
                        for k in range(idx + 1, min(idx + 4, be)):
                            if RAW_LINES[k].strip():
                                nxt = norm(RAW_LINES[k])
                                break
                        if n_paren[:8] in nxt or nxt[:8] in n_paren or n_paren[-8:] in nxt:
                            found = idx
                            consumed = True
                            break
                    else:
                        found = idx
                        consumed = True
                        break
                if n_paren and len(n_paren) >= 8 and (n_paren[:10] in nl):
                    found = idx
                    consumed = False
                    break
                if len(n_full) >= 12 and (n_full in nl or nl[:10] == n_full[:10]):
                    found = idx
                    consumed = True
                    break

        if found is not None:
            clean_title = re.sub(r"\s*[٭*]\s*$", "", title).strip()
            results.append((found, clean_title, consumed))
            pos = found + 1
        else:
            print(f"  [NOTE] TOC L{tln} not present in body: {title}")

    return results


def append_verse_lines_as_bayts(
    parent: etree._Element,
    lines: list[str],
    poem_genre: str,
    is_first_block: bool,
    is_last_block: bool,
):
    """Pair verse lines into <bayt><misra pos='1'>...</misra><misra pos='2'>...</misra></bayt>."""
    i = 0
    total = len(lines)
    while i < total:
        bayt = etree.SubElement(parent, "bayt")
        has_takhallus = False
        if i + 1 < total:
            m1 = etree.SubElement(bayt, "misra", pos="1")
            has_takhallus |= populate_inline_with_takhallus(m1, lines[i])
            m2 = etree.SubElement(bayt, "misra", pos="2")
            has_takhallus |= populate_inline_with_takhallus(m2, lines[i + 1])
            if poem_genre == "ghazal" and is_first_block and i == 0:
                bayt.set("role", "matla")
            elif has_takhallus and is_last_block and i + 2 >= total:
                bayt.set("role", "maqta")
            i += 2
        else:
            bayt.set("role", "fard")
            m1 = etree.SubElement(bayt, "misra", pos="1")
            populate_inline_with_takhallus(m1, lines[i])
            i += 1


def build_poem_element(
    poem_id: str,
    title: str,
    poem_genre: str,
    body_lines: list[str],
    incipit: bool,
    pre_subtitles: list[str] | None = None,
) -> etree._Element:
    poem_el = etree.Element("poem", id=poem_id, genre=poem_genre)

    # 1. Extract footnotes (both separator-delimited blocks and standalone ٭ / ۔۔۔۔۔۱؎ lines)
    main_lines: list[str] = []
    footnotes: list[str] = []
    i = 0
    while i < len(body_lines):
        line = body_lines[i]
        if is_separator_line(line):
            i += 1
            while i < len(body_lines):
                cand = body_lines[i].strip()
                if not cand:
                    i += 1
                    break
                if re.match(r"^(?:[٭*]+|[۱-۹0-9]+؎)", cand):
                    fn = re.sub(r"^(?:[٭*]+|[۱-۹0-9]+؎)\s*[ـ:۔]*\s*", "", cand).strip()
                    if fn:
                        footnotes.append(clean_text(fn))
                    i += 1
                else:
                    break
            continue
        inline_fn = is_inline_star_footnote(line)
        if inline_fn is not None:
            footnotes.append(inline_fn)
            i += 1
            continue
        main_lines.append(line)
        i += 1

    # Remove leading/trailing blanks and stray ٭ markers
    while main_lines and (not main_lines[0].strip() or is_poem_marker_line(main_lines[0])):
        main_lines.pop(0)
    while main_lines and (not main_lines[-1].strip() or main_lines[-1].strip() in ("٭", "*")):
        main_lines.pop()

    # 2. Extract introductory 1-to-2 line descriptions/dates/subtitles at the start of the poem
    intro_subtitles: list[str] = list(pre_subtitles or [])
    while main_lines and is_intro_subtitle_line(main_lines[0]):
        cand = clean_text(main_lines.pop(0))
        # Skip duplicate second line of wrapped title ("سرزمینِ اندلس میں") since it's already in the poem heading
        if norm(cand) == norm("سرزمینِ اندلس میں") and norm("سرزمینِ اندلس میں") in norm(title):
            continue
        intro_subtitles.append(cand)
        while main_lines and not main_lines[0].strip():
            main_lines.pop(0)

    # 3. Extract trailing attribution/date lines at the very end of the poem
    trailing_attrs: list[str] = []
    while main_lines and is_trailing_attribution(main_lines[-1]):
        trailing_attrs.insert(0, clean_text(main_lines.pop()))
        while main_lines and (not main_lines[-1].strip() or main_lines[-1].strip() in ("٭", "*")):
            main_lines.pop()

    # 4. Add <heading> (for titled poems) and radif/sort-key metadata (for ghazals)
    if not incipit:
        h = etree.SubElement(poem_el, "heading", role="title")
        h.text = clean_text(title)
    else:
        if main_lines:
            radif, sort_key = extract_radif_sort_key(main_lines[0])
            if radif and poem_genre == "ghazal":
                poem_el.set("radif", radif)
            if sort_key and poem_genre == "ghazal":
                poem_el.set("sort-key", sort_key)

    # Add introductory <subtitle> elements
    for sub_txt in intro_subtitles:
        sub = etree.SubElement(poem_el, "subtitle")
        sub.text = sub_txt

    # 5. Segment remaining lines into stanzas & internal speaker/rubric headings
    # Each segment is either ("heading", role, text) or ("verses", [line1, line2, ...])
    segments: list[tuple] = []
    cur_verses: list[str] = []

    def flush_verses():
        nonlocal cur_verses
        if cur_verses:
            segments.append(("verses", cur_verses))
            cur_verses = []

    for line in main_lines:
        st = clean_text(line)
        if not st or st in ("٭", "*"):
            flush_verses()
            continue
        h_role = classify_internal_heading(st)
        if h_role is not None:
            flush_verses()
            segments.append(("heading", h_role, st))
        else:
            cur_verses.append(st)
    flush_verses()

    verse_seg_indices = [idx for idx, seg in enumerate(segments) if seg[0] == "verses"]
    first_v = verse_seg_indices[0] if verse_seg_indices else -1
    last_v = verse_seg_indices[-1] if verse_seg_indices else -1

    for idx, seg in enumerate(segments):
        if seg[0] == "heading":
            _, role, text = seg
            h_el = etree.SubElement(poem_el, "heading", role=role)
            h_el.text = text
        else:
            _, v_lines = seg
            if len(verse_seg_indices) <= 1 and len(segments) == 1:
                append_verse_lines_as_bayts(poem_el, v_lines, poem_genre, True, True)
            else:
                stanza_el = etree.SubElement(poem_el, "stanza", type="band")
                append_verse_lines_as_bayts(
                    stanza_el,
                    v_lines,
                    poem_genre,
                    idx == first_v,
                    idx == last_v,
                )

    for attr_txt in trailing_attrs:
        sub = etree.SubElement(poem_el, "subtitle", role="attribution")
        sub.text = attr_txt

    for fn in footnotes:
        h_el = etree.SubElement(poem_el, "hashiya", target=poem_id, type="historical")
        h_el.text = fn

    return poem_el


def write_xml(path: Path, root: etree._Element):
    path.parent.mkdir(parents=True, exist_ok=True)
    tree = etree.ElementTree(root)
    tree.write(str(path), encoding="utf-8", xml_declaration=True, pretty_print=True)


def segment(raw: Path, out: Path) -> None:
    global CONTENT, RAW_LINES
    data = raw.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != RAW_SHA256:
        raise ValueError(f"{raw} is not the pinned e-text (sha256 {digest})")
    RAW_LINES = [
        unicodedata.normalize("NFC", l.rstrip("\r"))
        for l in data.decode("utf-8-sig").split("\n")
    ]
    CONTENT = out
    CONTENT.mkdir(parents=True, exist_ok=True)
    total_poems = 0
    total_subtitles = 0

    # --- Frontmatter pieces ---
    pesh = etree.Element("preface", id="peshguftar", role="foreword")
    pesh.set(f"{{{XML_NS}}}lang", "ur")
    etree.SubElement(pesh, "heading", role="title").text = "پیشگُفتار"
    for ln in range(56, 59):
        etree.SubElement(pesh, "p").text = clean_text(RAW_LINES[ln - 1])
    write_xml(CONTENT / "00-frontmatter/01-peshguftar.xml", pesh)

    muq = etree.Element("preface", id="muqaddama", role="introduction")
    muq.set(f"{{{XML_NS}}}lang", "ur")
    etree.SubElement(muq, "heading", role="title").text = "مُقدَّمہ"
    for ln in range(62, 72):
        st = clean_text(RAW_LINES[ln - 1])
        if st:
            etree.SubElement(muq, "p").text = st
    write_xml(CONTENT / "00-frontmatter/02-muqaddama.xml", muq)

    # --- Bang-e-Dra Dibacha (prose section) ---
    dib = etree.Element("section", id="bd-dibacha", genre="prose")
    dib.set(f"{{{XML_NS}}}lang", "ur")
    etree.SubElement(dib, "heading", role="title").text = "دیباچہ"
    for ln in range(298, 318):
        st = clean_text(RAW_LINES[ln - 1])
        if not st:
            continue
        if ln == 302:
            fn_text = clean_text(re.sub(r"^[٭*\s]+", "", RAW_LINES[11283].strip()))
            p = etree.SubElement(dib, "p")
            parts = st.split("٭", 1)
            p.text = parts[0]
            h_el = etree.SubElement(p, "hashiya", type="historical")
            h_el.text = fn_text
            if len(parts) > 1:
                h_el.tail = parts[1]
        elif ln == 313:
            b = etree.SubElement(dib, "bayt")
            etree.SubElement(b, "misra", pos="1").text = clean_text(RAW_LINES[312])
            etree.SubElement(b, "misra", pos="2").text = clean_text(RAW_LINES[313])
        elif ln == 314:
            continue
        else:
            etree.SubElement(dib, "p").text = st
    write_xml(CONTENT / "01-bang-e-dra/00-dibacha.xml", dib)

    # --- Poetry Sections ---
    poetry_specs = [
        ("01-bang-e-dra/01-hissa-awwal-nazmein.xml", "bd-1-nazm", "حصّہ اوّل (تا ۱۹۰۵ء) — نظمیں", "nazm", "nazm", (87, 135), (322, 1966), False, None),
        ("01-bang-e-dra/02-hissa-awwal-ghazaliyat.xml", "bd-1-ghazal", "حصّہ اوّل — غزلیات", "ghazal-collection", "ghazal", (137, 149), (1968, 2211), True, None),
        ("01-bang-e-dra/03-hissa-dom-nazmein.xml", "bd-2-nazm", "حصّہ دوم (۱۹۰۵ء سے ۱۹۰۸ء تک) — نظمیں", "nazm", "nazm", (152, 175), (2214, 2711), False, None),
        ("01-bang-e-dra/04-hissa-dom-ghazaliyat.xml", "bd-2-ghazal", "حصّہ دوم — غزلیات", "ghazal-collection", "ghazal", (177, 183), (2713, 2851), True, None),
        ("01-bang-e-dra/05-hissa-som-nazmein.xml", "bd-3-nazm", "حصّہ سوم (۱۹۰۸ء کے بعد) — نظمیں", "nazm", "nazm", (186, 255), (2854, 5360), False, None),
        ("01-bang-e-dra/06-hissa-som-ghazaliyat.xml", "bd-3-ghazal", "حصّہ سوم — غزلیات", "ghazal-collection", "ghazal", (257, 264), (5362, 5468), True, None),
        ("01-bang-e-dra/07-zarifana.xml", "bd-zarifana", "ظریفانہ", "zarifana", "zarifana", (266, 294), (5470, 5658), True, None),
        ("02-bal-e-jibril/01-ghazaliyat-awwal.xml", "bj-ghazal-1", "غزلیات (حصّہ اوّل)", "ghazal-collection", "ghazal", (5670, 5685), (5860, 6109), True, (RAW_LINES[5855:5857], clean_text(RAW_LINES[5857]))),
        ("02-bal-e-jibril/02-ghazaliyat-dom.xml", "bj-ghazal-2", "غزلیات (حصّہ دوم)", "ghazal-collection", "ghazal", (5687, 5748), (6111, 6988), True, None),
        ("02-bal-e-jibril/03-rubaiyat.xml", "bj-rubaiyat", "رُباعیات", "rubaiyat", "rubai", (5750, 5791), (6990, 7186), True, None),
        ("02-bal-e-jibril/04-manzumat.xml", "bj-manzumat", "منظومات", "nazm", "nazm", (5793, 5854), (7188, 8463), False, None),
        ("03-zarb-e-kalim/00-tamheed.xml", "zk-tamheed", "تمہید", "nazm", "nazm", (8476, 8479), (8687, 8721), False, None),
        ("03-zarb-e-kalim/01-islam-aur-musalman.xml", "zk-islam", "اسلام اور مسلمان", "nazm", "nazm", (8481, 8547), (8726, 9375), False, None),
        ("03-zarb-e-kalim/02-taleem-o-tarbiyat.xml", "zk-taleem", "تعلیم و تربیت", "nazm", "nazm", (8549, 8576), (9377, 9665), False, None),
        ("03-zarb-e-kalim/03-aurat.xml", "zk-aurat", "عورت", "nazm", "nazm", (8578, 8586), (9667, 9733), False, None),
        ("03-zarb-e-kalim/04-adabiyat-funoon-e-latifa.xml", "zk-adabiyat", "ادبیات، فنونِ لطیفہ", "nazm", "nazm", (8588, 8629), (9735, 10139), False, None),
        ("03-zarb-e-kalim/05-siyasiyat-e-mashriq-o-maghrib.xml", "zk-siyasiyat", "سیاسیاتِ مشرق و مغرب", "nazm", "nazm", (8631, 8665), (10141, 10430), False, None),
        ("03-zarb-e-kalim/06-mehrab-gul-afghan.xml", "zk-mehrab", "محراب گُل افغان کے افکار", "nazm", "nazm", (8667, 8686), (10435, 10647), True, None),
        ("04-armaghan-e-hijaz/01-urdu-nazmein.xml", "ah-nazm", "اُردو نظمیں", "nazm", "nazm", (10655, 10662), (10702, 11012), False, None),
        ("04-armaghan-e-hijaz/02-rubaiyat.xml", "ah-rubaiyat", "رُباعیات", "rubaiyat", "rubai", (10664, 10676), (11014, 11068), True, None),
        ("04-armaghan-e-hijaz/03-mulla-zada-zaigham.xml", "ah-mullazada", "مُلّا زادہ ضیغمؔ لولابی کشمیری کا بیاض", "nazm", "nazm", (10678, 10696), (11070, 11253), True, None),
        ("04-armaghan-e-hijaz/04-mutafarriqat.xml", "ah-mutafarriq", "متفرقات", "nazm", "nazm", (10698, 10700), (11254, 11283), False, None),
    ]

    for rel_path, sec_id, sec_title, sec_genre, poem_genre, toc_r, body_r, incipit, epigraph in poetry_specs:
        sec_el = etree.Element("section", id=sec_id, genre=sec_genre)
        sec_el.set(f"{{{XML_NS}}}lang", "ur")
        etree.SubElement(sec_el, "heading", role="title").text = sec_title

        if epigraph:
            ep_lines, ep_src = epigraph
            ep_el = etree.SubElement(sec_el, "epigraph", source=ep_src)
            append_verse_lines_as_bayts(ep_el, [clean_text(x) for x in ep_lines], "qita", True, True)

        toc_items = parse_toc_items(*toc_r)
        matches = match_section_poems(toc_items, body_r[0], body_r[1], incipit)

        # Precompute any pre-incipit parenthetical subtitle lines belonging to each poem
        pre_subs_map: dict[int, list[str]] = {}
        poem_ends: dict[int, int] = {}
        for idx, (start_i, title, consumed) in enumerate(matches):
            if idx + 1 < len(matches):
                end_i = matches[idx + 1][0]
                next_pre: list[str] = []
                while end_i > start_i + 1:
                    prev = RAW_LINES[end_i - 1].strip()
                    if not prev or is_poem_marker_line(prev):
                        end_i -= 1
                    elif not matches[idx + 1][2] and prev in ("قطعہ", "غزل"):
                        end_i -= 1
                    elif not matches[idx + 1][2] and is_parenthetical(prev) and end_i - 2 >= start_i and is_poem_marker_line(RAW_LINES[end_i - 2]):
                        # e.g., "(۵)\n(لندن میں لکھے گئے)\n<first verse of poem 5>"
                        next_pre.insert(0, clean_text(prev))
                        end_i -= 1
                    elif matches[idx + 1][1] == "غرّۃٔ شوال یا ہلالِ عید" and norm(prev) in (norm("یا"), norm("غرّۀ شوّال")):
                        # Wrapped title lines before ہلالِ عید
                        end_i -= 1
                    else:
                        break
                if next_pre:
                    pre_subs_map[idx + 1] = next_pre
                poem_ends[idx] = end_i
            else:
                poem_ends[idx] = body_r[1]

        for idx, (start_i, title, consumed) in enumerate(matches):
            end_i = poem_ends[idx]
            p_start = start_i + 1 if consumed else start_i
            p_lines = RAW_LINES[p_start:end_i]
            p_id = f"{sec_id}-p{idx + 1:03d}"
            p_genre = "qita" if title.startswith("قطعہ") or title.startswith("(قطعہ)") else poem_genre
            p_el = build_poem_element(p_id, title, p_genre, p_lines, incipit, pre_subs_map.get(idx))
            sec_el.append(p_el)
            total_subtitles += len(p_el.xpath("subtitle"))

        write_xml(CONTENT / rel_path, sec_el)
        total_poems += len(matches)
        print(f"Wrote content/{rel_path:52s} ({len(matches):3d} poems)")

    # --- Master content/kulliyat.xml ---
    root = etree.Element("kulliyat", id="kulliyat-e-iqbal-ur", dir="rtl")
    root.set(f"{{{XML_NS}}}lang", "ur")

    meta = etree.SubElement(root, "metadata")
    t = etree.SubElement(meta, "title")
    t.set(f"{{{XML_NS}}}lang", "ur")
    t.text = "کُلیّاتِ اِقبال"
    etree.SubElement(meta, "subtitle").text = "اُردو"
    etree.SubElement(meta, "author", takhallus="اقبال").text = "علاّمہ محمد اِقبالؒ"
    cmeta = etree.SubElement(meta, "colophon-meta")
    for ln in range(6, 23):
        st = clean_text(RAW_LINES[ln - 1])
        if st:
            etree.SubElement(cmeta, "item").text = st

    fm = etree.SubElement(root, "frontmatter")
    sd = etree.SubElement(fm, "shamsa-dedication")
    p_bism = etree.SubElement(sd, "p")
    p_bism.set(f"{{{XML_NS}}}lang", "ar")
    p_bism.text = "بسم اللہ الرحمن الرحیم"
    etree.SubElement(sd, "p").text = "کُلیّاتِ اِقبال (اُردو)"
    etree.SubElement(sd, "p").text = "علاّمہ محمد اِقبالؒ"
    etree.SubElement(fm, "include", src="00-frontmatter/01-peshguftar.xml")
    etree.SubElement(fm, "include", src="00-frontmatter/02-muqaddama.xml")

    corpus = etree.SubElement(root, "corpus")

    b1 = etree.SubElement(corpus, "book", id="bang-e-dra", type="diwan")
    etree.SubElement(b1, "heading", role="title").text = "بانگِ درا"
    for inc in [
        "01-bang-e-dra/00-dibacha.xml",
        "01-bang-e-dra/01-hissa-awwal-nazmein.xml",
        "01-bang-e-dra/02-hissa-awwal-ghazaliyat.xml",
        "01-bang-e-dra/03-hissa-dom-nazmein.xml",
        "01-bang-e-dra/04-hissa-dom-ghazaliyat.xml",
        "01-bang-e-dra/05-hissa-som-nazmein.xml",
        "01-bang-e-dra/06-hissa-som-ghazaliyat.xml",
        "01-bang-e-dra/07-zarifana.xml",
    ]:
        etree.SubElement(b1, "include", src=inc)

    b2 = etree.SubElement(corpus, "book", id="bal-e-jibril", type="diwan")
    etree.SubElement(b2, "heading", role="title").text = "بالِ جبریل"
    ep2 = etree.SubElement(b2, "epigraph")
    append_verse_lines_as_bayts(ep2, [clean_text(RAW_LINES[5664]), clean_text(RAW_LINES[5665])], "qita", True, True)
    for inc in [
        "02-bal-e-jibril/01-ghazaliyat-awwal.xml",
        "02-bal-e-jibril/02-ghazaliyat-dom.xml",
        "02-bal-e-jibril/03-rubaiyat.xml",
        "02-bal-e-jibril/04-manzumat.xml",
    ]:
        etree.SubElement(b2, "include", src=inc)

    b3 = etree.SubElement(corpus, "book", id="zarb-e-kalim", type="diwan")
    etree.SubElement(b3, "heading", role="title").text = "ضربِ کلیم"
    etree.SubElement(b3, "subtitle").text = "یعنی اعلانِ جنگ، دَورِ حاضر کے خلاف"
    ep3 = etree.SubElement(b3, "epigraph")
    append_verse_lines_as_bayts(ep3, [clean_text(RAW_LINES[i]) for i in range(8468, 8472)], "rubai", True, True)
    for inc in [
        "03-zarb-e-kalim/00-tamheed.xml",
        "03-zarb-e-kalim/01-islam-aur-musalman.xml",
        "03-zarb-e-kalim/02-taleem-o-tarbiyat.xml",
        "03-zarb-e-kalim/03-aurat.xml",
        "03-zarb-e-kalim/04-adabiyat-funoon-e-latifa.xml",
        "03-zarb-e-kalim/05-siyasiyat-e-mashriq-o-maghrib.xml",
        "03-zarb-e-kalim/06-mehrab-gul-afghan.xml",
    ]:
        etree.SubElement(b3, "include", src=inc)

    b4 = etree.SubElement(corpus, "book", id="armaghan-e-hijaz", type="diwan")
    etree.SubElement(b4, "heading", role="title").text = "ارمغانِ حجاز (اردو)"
    for inc in [
        "04-armaghan-e-hijaz/01-urdu-nazmein.xml",
        "04-armaghan-e-hijaz/02-rubaiyat.xml",
        "04-armaghan-e-hijaz/03-mulla-zada-zaigham.xml",
        "04-armaghan-e-hijaz/04-mutafarriqat.xml",
    ]:
        etree.SubElement(b4, "include", src=inc)

    write_xml(CONTENT / "kulliyat.xml", root)
    print(f"\nGenerated pure semantic XML corpus: {total_poems} poems, {total_subtitles} poem <subtitle> elements")

