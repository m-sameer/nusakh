"""Canonical registry of editors, contributors, and historical textual witnesses.

Every `@xml:id` declared here is emitted into `<teiHeader>` (`<respStmt>` /
`<particDesc>` and `<listWit>`) so all `@resp`, `@wit`, and `@ref` pointers in
the TEI-P5 edition resolve with zero dangling references.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple


@dataclass(frozen=True)
class WitnessSpec:
    xml_id: str
    ur_label: str
    en_label: str
    description: str


# Canonical <listWit> entries matching every witness cited in kitabiyat,
# sukhan-haye-guftani, dibacha, and the 473 footnotes of saadatm/ghalib.
WITNESSES: List[WitnessSpec] = [
    WitnessSpec(
        "nizami",
        "نسخۂ نظامی",
        "Nuskha-e Nizami (1862)",
        "Diwan-e Ghalib, Nizami Press, Kanpur, 1862; proofread by Ghalib himself. Primary base witness for the UrduWeb/Juweria Masood collation.",
    ),
    WitnessSpec(
        "raza",
        "نسخۂ رضا",
        "Nuskha-e Raza (1995)",
        "Kali Das Gupta Raza, Diwan-e Ghalib Kamil (Tarikhi Tartib se), Mumbai: Sakar Publishers, 1995. Primary collation witness for Juweria Masood's Kulliyat-e Ghalib and source of Appendices III & IV.",
    ),
    WitnessSpec(
        "hamid_ali_khan",
        "نسخۂ حامد علی خاں",
        "Nuskha-e Hamid Ali Khan (1969)",
        "Hamid Ali Khan (ed.), Diwan-e Ghalib, Lahore: Punjab University Press, 1969. Major source of apparatus footnotes collated into the edition.",
    ),
    WitnessSpec(
        "mehr",
        "نسخۂ مہر (نوائے سروش)",
        "Nuskha-e Mehr / Nawa-e Sarosh (1967)",
        "Maulana Ghulam Rasul Mehr, Nawa-e Sarosh: Mukammal Diwan-e Ghalib ma'a Sharh, Lahore: Sheikh Ghulam Ali & Sons, 1967. Also source of Appendix I.",
    ),
    WitnessSpec(
        "hamidiyah",
        "نسخۂ حمیدیہ",
        "Nuskha-e Hamidiyah (1821 MS; ed. 1969)",
        "Diwan-e Ghalib (Nuskha-e Hamidiyah / Bhopal MS, 1821), edited by Prof. Hamid Ahmad Khan, Lahore: Majlis-e Taraqqi-e Adab, 1969. Also source of Appendix II.",
    ),
    WitnessSpec(
        "arshi",
        "نسخۂ عرشی",
        "Nuskha-e Arshi",
        "Maulana Imtiyaz Ali Khan Arshi (ed.), Diwan-e Ghalib (Nuskha-e Arshi).",
    ),
    WitnessSpec(
        "hasrat",
        "نسخۂ حسرت موہانی",
        "Nuskha-e Hasrat Mohani",
        "Maulana Hasrat Mohani, Sharh-e Diwan-e Ghalib.",
    ),
    WitnessSpec(
        "tabatabai",
        "نسخۂ طباطبائی",
        "Nuskha-e Nazm Tabatabai",
        "Allama Nazm Tabatabai, Sharh-e Diwan-e Ghalib.",
    ),
    WitnessSpec(
        "malik_ram",
        "نسخۂ مالک رام",
        "Nuskha-e Malik Ram",
        "Malik Ram (ed.), Diwan-e Ghalib.",
    ),
    WitnessSpec(
        "asi",
        "نسخۂ آسی",
        "Nuskha-e Asi (1931)",
        "Allama Abdul Bari Asi, Mukammal Sharh-e Diwan-e Ghalib, Lucknow: Siddiq Book Depot, 1931.",
    ),
    WitnessSpec(
        "alfaz",
        "مکتبۂ الفاظ",
        "Maktaba-e Alfaz Edition",
        "Diwan-e Ghalib, Aligarh: Maktaba-e Alfaz (n.d.).",
    ),
    WitnessSpec(
        "sherani",
        "نسخۂ شیرانی",
        "Nuskha-e Sherani (1826/1827 MS; 1969)",
        "Diwan-e Ghalib (Nuskha-e Sherani), 1826/1827 MS, photo-offset, Lahore: Majlis-e Taraqqi-e Adab, 1969 (cited via Nuskha-e Raza).",
    ),
    WitnessSpec(
        "mubarak_ali",
        "نسخۂ مبارک علی",
        "Nuskha-e Mubarak Ali",
        "Cited via Syed Tasnif Haidar, 'Intikhab-e Nuskha-e Bhopal ki Bazyafat', Mahnamah Aaj Kal, Delhi, February 2007.",
    ),
    WitnessSpec(
        "bekhud",
        "نسخۂ بیخود",
        "Nuskha-e Bekhud",
        "Diwan-e Ghalib (Nuskha-e Bekhud).",
    ),
    WitnessSpec(
        "tahir",
        "نسخۂ طاہر",
        "Nuskha-e Tahir",
        "Diwan-e Ghalib (Tahir Edition), Delhi: Label Art Press (n.d.).",
    ),
    WitnessSpec(
        "bhopal",
        "نسخۂ بھوپال (بخطِ غالبؔ)",
        "Nuskha-e Bhopal ba-Khatt-e Ghalib",
        "Bhopal manuscript in Ghalib's hand (cited via Nuskha-e Raza and Syed Tasnif Haidar).",
    ),
    WitnessSpec(
        "farhang",
        "دیوانِ غالبؔ (فرہنگ کے ساتھ)",
        "Diwan-e Ghalib (with Farhang)",
        "Diwan-e Ghalib (Farhang ke sath), publisher and year unknown.",
    ),
    WitnessSpec(
        "gul_e_rana",
        "گلِ رعنا",
        "Gul-e Ra'na",
        "Ghalib's early bilingual selection Gul-e Ra'na (cited via Nuskha-e Raza).",
    ),
    WitnessSpec(
        "badaun",
        "نسخۂ بدایوں",
        "Nuskha-e Badaun",
        "Cited via Maulana Imtiyaz Ali Khan Arshi's article in Mahnamah Mah-e Nau, Ghalib Number, February 1998.",
    ),
    WitnessSpec(
        "taj",
        "تاج ایڈیشن (۱۹۳۸ء)",
        "Taj Company Edition (1938)",
        "Diwan-e Ghalib (Taj Edition), Lahore: Taj Company Limited, 1938.",
    ),
    WitnessSpec(
        "nawal_kishore",
        "نول کشور پریس",
        "Nawal Kishore Press Edition",
        "Diwan-e Ghalib, Lucknow: Nawal Kishore Press (n.d.).",
    ),
    WitnessSpec(
        "urduweb",
        "نسخۂ اردو ویب (اردو محفل)",
        "Nuskha-e UrduWeb (2006–2008)",
        "Diwan-e Ghalib (Nuskha-e UrduWeb), digitized and collated by volunteers on Urdu Mahfil (Ijaz Ubaid, Juweria Masood, et al., 2006–2008).",
    ),
]

WITNESS_ID_SET = {w.xml_id for w in WITNESSES}

# Surface spellings of witness names in Urdu footnotes -> canonical #xml:id
WITNESS_ALIASES: Dict[str, str] = {
    "نسخۂ رضا": "#raza",
    "نسخۂ رضاؔ": "#raza",
    "نسخہ رضا": "#raza",
    "نسخۂ حمیدیہ": "#hamidiyah",
    "نسخہ حمیدیہ": "#hamidiyah",
    "نسخۂ عرشی": "#arshi",
    "نسخۂ عرشیؔ": "#arshi",
    "نسخۂ مہر": "#mehr",
    "نسخۂ مہرؔ": "#mehr",
    "نسخہ مہر": "#mehr",
    "نوائے سروش": "#mehr",
    "نسخۂ نظامی": "#nizami",
    "نسخہ نظامی": "#nizami",
    "نسخۂ حامد علی خاں": "#hamid_ali_khan",
    "نسخۂ حامد علی خان": "#hamid_ali_khan",
    "نسخۂ آسی": "#asi",
    "نسخۂ آسیؔ": "#asi",
    "نسخۂ علامہ آسی": "#asi",
    "نسخۂ طاہر": "#tahir",
    "نسخۂ شیرانی": "#sherani",
    "نسخۂ بھوپال": "#bhopal",
    "نسخۂ بدایوں": "#badaun",
    "نسخۂ مبارک علی": "#mubarak_ali",
    "نسخۂ حسرت": "#hasrat",
    "نسخۂ حسرتؔ": "#hasrat",
    "نسخۂ حسرت موہانی": "#hasrat",
    "نسخۂ حسرتؔ موہانی": "#hasrat",
    "نسخۂ طباطبائی": "#tabatabai",
    "نسخۂ بیخود": "#bekhud",
    "نسخۂ مالک رام": "#malik_ram",
    "نسخۂ تاج": "#taj",
    "نسخۂ اردو ویب": "#urduweb",
    "مکتبۂ الفاظ": "#alfaz",
    "گلِ رعنا": "#gul_e_rana",
}

# Exact mapping of all `◊حم{...}` footnote-author values observed in the corpus
FOOTNOTE_AUTHOR_RESP: Dict[str, str] = {
    "جویریہ مسعود": "#jm",
    "حامد علی خاں": "#hak",
    "اعجاز عبید": "#iu",
    "نسخۂ رضا": "#raza",
    "پروفیسر حمید احمد خان": "#hhk",
    "حمید احمد خان": "#hhk",
    "اعجاز عبید، جویریہ مسعود": "#iu #jm",
}

# People credited in <titleStmt>. Roles follow the credits page of the web edition
# (اتحاد-عمل.html.pm). The spellings in Latin script are ours unless the source gives one.
EDITORIAL_AGENTS: List[Tuple[str, str, List[Tuple[str, str]]]] = [
    ("iu", "Arrangement and research, correction and additions, with Juweria Riaz Masood; typing",
     [("Ijaz Ubaid (Ijaz Akhtar)", "اعجاز عبید (اعجاز اختر)")]),
    ("urduweb_team", "Typing of the Diwan (UrduWeb.org team, 2006)", [
        ("Syeda Shagufta", "سیدہ شگفتہ"),
        ("Nabeel Naqvi", "نبیل نقوی"),
        ("Shoaib Iftikhar", "شعیب افتخار"),
        ("Mohib Alvi", "محب علوی"),
        ("Rizwan", "رضوان"),
        ("Shamshad Ahmad Khan", "شمشاد احمد خان"),
    ]),
    ("oq", "Typing of the Raza edition", [("Owais Qarni", "اویس قرنی")]),
    ("sm", "Creation of the web edition (2021)", [("Saadat Mateen", "سعادت متین")]),
    ("hak", "Editor of the 1969 Diwan whose notes the web edition includes",
     [("Hamid Ali Khan", "حامد علی خاں")]),
    ("hhk", "Editor of Nuskha-e Hamidiyah (1969)",
     [("Prof. Hamid Ahmad Khan", "پروفیسر حمید احمد خان")]),
]
