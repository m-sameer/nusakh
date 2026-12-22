# nusakh (نسخ)

**Digital Critical Editions of Classical Urdu Poetry**

*نسخ — Preserving the Poetic Heritage of Urdu in Digital Form*

A scholarly open-source corpus repository dedicated to creating deterministic,
machine-readable TEI-P5 digital editions of classical Urdu poetry collections.

## 🎯 Mission

*Preserving the poetic heritage of Urdu literature in digital form — verbatim, reproducible, and open.*

This project embodies the spirit of **نسخ** (nusakh) — the traditional art of manuscript transcription — 
applied to the digital age. We create critical editions that:

- **Preserve** every diacritic, ZWNJ, and Perso-Arabic character exactly as in source manuscripts
- **Document** variant readings through scholarly critical apparatus
- **Enable** computational analysis through machine-readable JSONL exports
- **Share** openly under CC0 1.0 / MIT licenses for unrestricted research use
- **Verify** through automated validation (16 tests, all passing)

> 🌹 **Zero LLM Transcription** — All text converted deterministically via Python scripts, 
> preserving the integrity of centuries-old poetic tradition.

## 📊 Corpus Statistics

| Corpus | Poems | Couplets | Lines | TEI Size | JSONL Size |
|--------|-------|----------|-------|----------|------------|
| **Ghalib** | 512 | 4,271 | 8,745 | 1.9 MB | 6.1 MB |
| **Iqbal** | 627 | 4,741 | 9,469 | 1.9 MB | 4.6 MB |
| **Total** | **1,139** | **9,012** | **18,214** | 3.8 MB | 10.7 MB |

> ✨ **Statistics auto-generated** from `manifest.json`

---

## 📚 Current Corpora

This repository currently hosts **2** digital critical editions:

### Ghalib

| Attribute | Details |
|-----------|---------|
| **Poet** | Mirza Asadullah Khan Ghalib (1797–1869) |
| **Source** | [saadatm/ghalib](https://github.com/saadatm/ghalib) by Saadat Matin |
| **Collation** | Juweria Riaz Masood (2019) |
| **Poems** | 512 |
| **Couplets** | 4,271 |
| **Lines** | 8,745 |

> Converted from Saadat Matin's Racket/Pollen web book, preserving all critical apparatus and variant readings from multiple historical editions (Nizami 1862, Raza 1995, Hamidiyah 1821 MS, etc.)

### Iqbal

| Attribute | Details |
|-----------|---------|
| **Poet** | Sir Allama Muhammad Iqbal (1877–1938) |
| **Source** | Iqbal Academy Pakistan Standard Edition |
| **Publisher** | Iqbal Academy Pakistan, Government of Pakistan |
| **Diwans** | Bang-e-Dra, Bal-e-Jibril, Zarb-e-Kalim, Armaghan-e-Hijaz |
| **Poems** | 627 |
| **Couplets** | 4,741 |
| **Lines** | 9,469 |

> Transcribed from the official standard edition published by the Iqbal Academy Pakistan, the authoritative scholarly body for Iqbal's literary legacy.

---

## 🔍 Data Integrity Metrics

| Corpus | TEI Total | In `<note>` | Primary | JSONL | Match |
|--------|-----------|-------------|---------|-------|-------|
| Ghalib | 8,773 | 28 | 8,745 | 8,745 | ✅ |
| Iqbal | 9,469 | 0 | 9,469 | 9,469 | ✅ |
| **Total** | **18,242** | **28** | **18,214** | **18,214** | ✅ |

> **Note:** Lines in `<note>` elements are editorial footnotes quoting variant couplets. 
> They are preserved in TEI for scholarly completeness but excluded from JSONL for primary text analysis.

---

## ✅ Validation Suite

- **Total Tests:** 16
- **Passing:** 16 ✅
- **Failing:** 0 ❌

**Tests include:**
- XML Well-formedness (both corpora)
- TEI-P5 RelaxNG Schema validation
- ID Integrity checks
- Line count verification
- Non-empty line validation
- No note leakage in JSONL
- Metadata file validation (.zenodo.json, CITATION.cff)
- Manifest checksum and count verification

---

## 📦 Repository Metadata

- **Title:** "nusakh (نسخ): Classical Urdu Poetry TEI-P5 Corpora"
- **Version:** 1.0.0
- **DOI:** [10.5281/zenodo.25534149](https://doi.org/10.5281/zenodo.25534149)
- **Schema Version:** 1.0
- **Release:** 1.0.0

**Checksums:**
- **Ghalib TEI:** `13125424fe4a48053742384c6c628655d2f531f675b42ffc4f6f65da23bf4bfd`
- **Ghalib JSONL:** `60ebea4fa673853e434467e914a82252f84e482ca04a68456f85bbbc4cf66a31`
- **Iqbal TEI:** `fa93c0ced971e710fd2037ee1ab5142c898a7391bc48b74844feba82f3824562`
- **Iqbal JSONL:** `7850a04e07efecd8594def3a4e6955d7ca5d43002de9584d03a53cbdd691d5d6`

---

## 📖 Citation

```bibtex
@dataset{nusakh-v1.0.0,
  author    = {Sameer, Mohammad and Matin, Saadat and Iqbal Academy Pakistan},
  title     = {nusakh (نسخ): Classical Urdu Poetry TEI-P5 Corpora},
  year      = {2026},
  publisher = {Zenodo},
  version   = {v1.0.0},
  doi       = {10.5281/zenodo.25534149},
  url       = {https://github.com/m-sameer/nusakh}
}
```

---

## 🛠️ Development

```bash
# Clone repository
git clone https://github.com/m-sameer/nusakh.git
cd nusakh

# Setup development environment
./setup.sh

# Or manually:
pip install -r requirements-dev.txt
pre-commit install

# Generate README (auto-run by pre-commit)
cog -r README.md.cog

# Run validation
python3 scripts/validate_tei.py
```

---

## 📄 License

| Component | License |
|-----------|---------|
| Original Poetry | Public Domain |
| TEI XML Encoding | CC0 1.0 |
| JSONL Data | CC0 1.0 |
| Python Scripts | MIT License |

---

## 🔗 Links

- **GitHub:** https://github.com/m-sameer/nusakh
- **Zenodo:** https://doi.org/10.5281/zenodo.25534149
- **Issues:** https://github.com/m-sameer/nusakh/issues

---

**Last Generated:** 2026-12-22 17:13:19 UTC

> This README is **dynamically generated** using `generate_readme.py`.  
> To regenerate: `python3 generate_readme.py`
