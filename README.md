# urdu-poetry-tei

**Classical Urdu Poetry TEI-P5 Corpora: Kulliyat-e-Ghalib and Kulliyat-e-Iqbal**

A scholarly, GitHub + Zenodo-ready open-source corpus repository hosting two
deterministic TEI-P5 digital editions of classical Urdu poetry.

## Corpus Summary (v1.0.0)

| Poet | Source Edition | Poems | Couplets | Lines | TEI Size | JSONL Size |
|------|----------------|-------|----------|-------|----------|------------|
| **Mirza Ghalib** | Juweria Riaz Masood (saadatm/ghalib) | 512 | 4,271 | 8,745 | 1.9 MB | 4.0 MB |
| **Allama Iqbal** | Iqbal Academy Pakistan | 627 | 4,741 | 9,469 | 2.0 MB | 4.5 MB |
| **Total** | | **1,139** | **9,012** | **18,214** | 3.9 MB | 8.5 MB |

### Data Integrity Notes

**Ghalib Corpus:**
- TEI contains 8,773 total `<l>` elements
- 28 lines are inside `<note>` elements (editorial footnotes quoting variant verses)
- JSONL correctly excludes these 28 footnote lines → 8,745 primary verse lines
- Couplet count (4,271) reflects leaf `<lg type="couplet">` elements only

**Iqbal Corpus:**
- TEI contains 9,469 `<l>` elements (all primary verses)
- 13 single-line couplets are legitimate structural features (takhallus, standalone verses)
- No footnote leakage; JSONL matches TEI exactly

> Run `python scripts/export_jsonl.py --update-manifest` to regenerate JSONL and checksums.
> Run `python scripts/validate_tei.py` to verify all data integrity constraints.

## Provenance & Credits

### Kulliyat-e-Ghalib
- **Collation**: Juweria Riaz Masood (2019)
- **Source**: [saadatm/ghalib](https://github.com/saadatm/ghalib) (Racket/Pollen web book)
- **Base Nuskha**: UrduWeb Nuskha-e UrduWeb (2006–2008)
- **Community**: Ijaz Ubaid (Ijaz Akhtar), Juweria Masood, Urdu Mahfil volunteers
- **Critical Apparatus**: Variants from Nizami (1862), Raza (1995), Hamid Ali Khan (1969),
  Mehr (1967), Hamidiyah (1821 MS), Arshi, Hasrat Mohani, Tabatabai, Malik Ram, Asi (1931),
  and other major editions

### Kulliyat-e-Iqbal
- **Source**: [Iqbal Academy Pakistan](https://www.allamaiqbal.com/) standard edition
- **Editor**: Iqbal Academy Pakistan
- **Diwans**: Bang-e-Dra, Bal-e-Jibril, Zarb-e-Kalim, Armaghan-e-Hijaz

### TEI-P5 Conversion
- **Converter**: Mohammad Sameer, Universität Osnabrück
- **Method**: Deterministic Python scripts (lxml.etree)
- **Date**: 2026

## Methodology

### Deterministic, Zero-LLM Conversion

This corpus was converted **deterministically** from upstream sources using
Python scripts (`scripts/export_jsonl.py`, `scripts/validate_tei.py`). Key principles:

1. **Zero Text Modification**: No Urdu verses or editorial notes were manually
   rewritten, normalized, or LLM-transcribed.
2. **Verbatim Unicode Preservation**: All Urdu Unicode characters are preserved
   exactly:
   - Diacritics (aerab): َ ُ ِ ّ ْ ً ٌ ٍ
   - Izafat (eẓāfat): ـِ
   - ZWNJ (Zero-Width Non-Joiner): U+200C
   - Perso-Arabic letters: ک (U+06A9), ی (U+06CC), ے (U+06D2)
   - Punctuation: ، ؛ ؟ ۔ ؏ ؎ ؔ
3. **Inline Editorial Markup**: Critical apparatus (`<app>`, `<note>`, `<rdg>`)
   is preserved in TEI; JSONL export extracts lemma text cleanly while recording
   variants separately.
4. **AI Coding Assistance**: AI was used transparently for script development
   only—**zero LLM transcription** of poetic text.

### JSONL Text Extraction Rules

When extracting `<l>` (line) text for JSONL:

- **Exclude** all `<note>` subtrees completely (preserving tail text)
- Inside `<app>`, include **only** `<lem>` text; exclude `<rdg>` and `<note>`
- **Preserve** `<seg>` and `<foreign>` inner text verbatim
- **Collapse** redundant ASCII spaces from excised inline markup (e.g., `a  b` → `a b`)
- **Never** modify ZWNJ, diacritics, or Perso-Arabic characters

## Quick Start

### Load JSONL in Python

```python
import json
from pathlib import Path

# Load Ghalib corpus
ghalib_jsonl = Path("corpora/ghalib/derived/kulliyat-e-ghalib.jsonl")
with open(ghalib_jsonl, "r", encoding="utf-8") as f:
    ghalib_lines = [json.loads(line) for line in f]

print(f"Loaded {len(ghalib_lines)} lines")
print(f"Sample: {ghalib_lines[0]['text']}")

# Verify checksum against manifest
import hashlib
manifest = json.load(open("manifest.json"))
expected_sha = manifest["corpora"]["ghalib"]["jsonl_sha256"]

with open(ghalib_jsonl, "rb") as f:
    actual_sha = hashlib.sha256(f.read()).hexdigest()

assert expected_sha == actual_sha, "Checksum mismatch!"
print("✅ Checksum verified")
```

### Export JSONL

```bash
cd urdu-poetry-tei
python scripts/export_jsonl.py --update-manifest
```

### Validate Corpus

```bash
# Run full validation suite
python scripts/validate_tei.py --schema schemas/tei_all.rng

# Validate determinism (re-export and diff)
python scripts/export_jsonl.py --check
```

## Validation

The validation suite (`scripts/validate_tei.py`) checks:

1. **XML Well-formedness**: Both TEI files parse cleanly under `http://www.tei-c.org/ns/1.0`
2. **TEI-P5 RelaxNG Schema**: Validates against `tei_all.rng` (if available)
3. **ID Integrity**: Zero duplicate `xml:id`; zero broken `#...` references
4. **Line Counts**: JSONL record count matches `<l>` count in TEI (1:1)
5. **Non-Empty Lines**: Every `<l>` has non-empty cleaned text
6. **Metadata**: `.zenodo.json`, `CITATION.cff`, `manifest.json` are valid
7. **Checksums**: SHA-256 in manifest match actual files byte-for-byte

## Licensing

This repository uses a **dual-licensing** structure:

| Component | License |
|-----------|---------|
| Original poetry (Ghalib, Iqbal) | Public Domain |
| TEI-P5 XML editions, conversion logs, JSONL corpora | [CC0 1.0](LICENSES/CC0-1.0.txt) |
| Scripts (export, validate, CI/CD) | [MIT](LICENSES/MIT.txt) |

See [`LICENSE`](LICENSE) for details.

## Citation

```bibtex
@dataset{sameer2026urdu,
  author    = {Sameer, Mohammad},
  title     = {Classical Urdu Poetry TEI-P5 Corpora: Kulliyat-e-Ghalib and Kulliyat-e-Iqbal},
  year      = {2026},
  publisher = {Zenodo},
  version   = {1.0.0},
  doi       = {10.5281/zenodo.XXXXXXX},  # ← Replace with actual DOI
  url       = {https://github.com/m-sameer/urdu-poetry-tei}
}
```

See [`CITATION.cff`](CITATION.cff) for full citation metadata.

## Repository Structure

```
urdu-poetry-tei/
├── .github/workflows/
│   └── validate.yml          # CI/CD validation
├── .gitignore
├── .zenodo.json              # Zenodo metadata
├── CITATION.cff              # Citation metadata
├── LICENSE                   # Dual-licensing explanation
├── LICENSES/
│   ├── CC0-1.0.txt           # CC0 1.0 Universal
│   └── MIT.txt               # MIT License
├── README.md
├── manifest.json             # Checksums and counts
├── corpora/
│   ├── ghalib/
│   │   ├── tei/
│   │   │   ├── kulliyat-e-ghalib.xml
│   │   │   └── conversion-log.json
│   │   └── derived/
│   │       └── kulliyat-e-ghalib.jsonl
│   └── iqbal/
│       ├── tei/
│       │   ├── kulliyat-e-iqbal.xml
│       │   └── conversion-log.json
│       └── derived/
│           └── kulliyat-e-iqbal.jsonl
└── scripts/
    ├── export_jsonl.py       # JSONL exporter
    └── validate_tei.py       # Validation suite
```

## Manual Deployment Steps

After pushing to GitHub (`github.com/m-sameer/urdu-poetry-tei`):

1. **Enable Zenodo Webhook**:
   - Go to [Zenodo → Account → GitHub](https://zenodo.org/account/settings/github/)
   - Toggle **ON** for `m-sameer/urdu-poetry-tei`

2. **Publish v1.0.0 Release**:
   - Create GitHub release tag `v1.0.0`
   - Zenodo will automatically mint a DOI

3. **Update CITATION.cff and README.md**:
   - Paste Zenodo's **Concept DOI** into `CITATION.cff` and `README.md`
   - Commit and push

---

**Built with** 🫶 **for Urdu Digital Humanities**
