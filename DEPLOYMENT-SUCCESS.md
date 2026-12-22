# 🎉 Deployment Success!

## ✅ nusakh Published on Zenodo

**DOI:** [`10.5281/zenodo.25534149`](https://doi.org/10.5281/zenodo.25534149)  
**Record:** https://zenodo.org/record/25534149  
**GitHub:** https://github.com/m-sameer/nusakh

---

## 📊 Deployment Summary

| Component | Status | Details |
|-----------|--------|---------|
| **GitHub Repository** | ✅ Complete | https://github.com/m-sameer/nusakh |
| **GitHub Release v1.0.0** | ✅ Complete | https://github.com/m-sameer/nusakh/releases/tag/v1.0.0 |
| **Zenodo Deposition** | ✅ Complete | 25534149 |
| **DOI Assigned** | ✅ Complete | 10.5281/zenodo.25534149 |
| **CI/CD Pipeline** | ✅ Passing | 16/16 tests |
| **Pre-commit Hooks** | ✅ Configured | Auto-generates README |

---

## 📦 Files Uploaded to Zenodo (11 files, 14.6 MB)

| File | Size | Purpose |
|------|------|---------|
| `corpora/ghalib/tei/kulliyat-e-ghalib.xml` | 1.9 MB | Ghalib TEI-P5 source |
| `corpora/ghalib/derived/kulliyat-e-ghalib.jsonl` | 6.1 MB | Ghalib JSONL export |
| `corpora/iqbal/tei/kulliyat-e-iqbal.xml` | 1.9 MB | Iqbal TEI-P5 source |
| `corpora/iqbal/derived/kulliyat-e-iqbal.jsonl` | 4.6 MB | Iqbal JSONL export |
| `README.md` | 22 KB | Documentation |
| `CITATION.cff` | 2 KB | Citation metadata |
| `LICENSE` | 2 KB | Dual licensing |
| `manifest.json` | 1 KB | Checksums & counts |
| `.zenodo.json` | 2 KB | Zenodo metadata |
| `scripts/export_jsonl.py` | 15 KB | JSONL exporter |
| `scripts/validate_tei.py` | 25 KB | Validation suite |

---

## 📈 Corpus Statistics

| Poet | Poems | Couplets | Lines | TEI Size | JSONL Size |
|------|-------|----------|-------|----------|------------|
| **Ghalib** | 512 | 4,271 | 8,745 | 1.9 MB | 6.1 MB |
| **Iqbal** | 627 | 4,741 | 9,469 | 1.9 MB | 4.6 MB |
| **Total** | **1,139** | **9,012** | **18,214** | 3.8 MB | 10.7 MB |

---

## 🔧 Technical Achievements

### Data Integrity Fixes (v1.0.0)

| Issue | Resolution |
|-------|------------|
| Ghalib +207 line surplus | Excluded 28 `<note>` lines; fixed counting |
| Iqbal -13 line deficit | Documented 13 single-line couplets as legitimate |
| JSONL bloat | Compact URLs; 11% size reduction |
| CITATION.cff validation | Fixed YAML structure; removed invalid fields |
| RelaxNG schema download | Added fallback URLs |

### Automation

- ✅ **Pre-commit hooks**: Auto-generate README from `README.md.cog`
- ✅ **CI/CD workflow**: 16 validation tests on every commit
- ✅ **Dynamic README**: Statistics auto-update from `manifest.json`
- ✅ **Zenodo deployment**: Scripted upload with retry logic

---

## 🏛️ Metadata

### Citation (BibTeX)

```bibtex
@dataset{nusakh-v1.0.0,
  author    = {Sameer, Mohammad and Matin, Saadat and Iqbal Academy Pakistan},
  title     = {nusakh (نسخ): Classical Urdu Poetry TEI-P5 Corpora},
  year      = {2026},
  publisher = {Zenodo},
  version   = {v1.0.0},
  doi       = {10.5281/zenodo.25534149},
  url       = {https://github.com/m-sameer/nusakh},
  note      = {Ghalib source: Saadat Matin (saadatm/ghalib); Iqbal source: Iqbal Academy Pakistan}
}
```

### Licensing

| Component | License |
|-----------|---------|
| Original Poetry | Public Domain |
| TEI XML Encoding | CC0 1.0 |
| JSONL Data | CC0 1.0 |
| Python Scripts | MIT License |

---

## 📋 Validation Results (All Passing ✅)

```
✅ PASS: [ghalib] XML Well-formedness
✅ PASS: [ghalib] RelaxNG Schema
✅ PASS: [ghalib] ID Integrity
✅ PASS: [ghalib] Line Counts
✅ PASS: [ghalib] Non-Empty Lines
✅ PASS: [ghalib] No Note Leakage
✅ PASS: [iqbal] XML Well-formedness
✅ PASS: [iqbal] RelaxNG Schema
✅ PASS: [iqbal] ID Integrity
✅ PASS: [iqbal] Line Counts
✅ PASS: [iqbal] Non-Empty Lines
✅ PASS: [iqbal] No Note Leakage
✅ PASS: [metadata] .zenodo.json
✅ PASS: [metadata] CITATION.cff
✅ PASS: [metadata] Manifest Checksums
✅ PASS: [metadata] Manifest Counts
```

---

## 🚀 Quick Start

### For Users

```bash
# Clone repository
git clone https://github.com/m-sameer/nusakh.git
cd nusakh

# Load in Python
python3 << 'EOF'
import json
from pathlib import Path

# Load Ghalib corpus
with open("corpora/ghalib/derived/kulliyat-e-ghalib.jsonl", "r", encoding="utf-8") as f:
    ghalib = [json.loads(line) for line in f]

print(f"Loaded {len(ghalib)} lines")
print(f"Sample: {ghalib[0]['text']}")
EOF
```

### For Developers

```bash
# Setup development environment
./setup.sh

# Or manually:
pip install -r requirements-dev.txt
pre-commit install

# Run validation
python3 scripts/validate_tei.py
```

---

## 📞 Contact & Support

| Role | Contact |
|------|---------|
| **TEI Conversion** | Mohammad Sameer (Universität Osnabrück) |
| **Ghalib Source** | Saadat Matin (https://github.com/saadatm/ghalib) |
| **Iqbal Source** | Iqbal Academy Pakistan (https://www.allamaiqbal.com/) |
| **Issues** | https://github.com/m-sameer/nusakh/issues |

---

## 🎯 Next Steps

### Immediate
- [x] Create GitHub release v1.0.0
- [x] Deploy to Zenodo
- [x] Add DOI to metadata
- [x] Configure pre-commit hooks
- [ ] Share with community

### Future Enhancements
- [ ] Add prosody/meter analysis scripts
- [ ] Include more poets (Mir, Anis, Dabir)
- [ ] Create web interface for browsing
- [ ] Add NLP preprocessing pipelines
- [ ] Integrate with Urdu NLP tools

---

## 📜 Deployment Timeline

| Date | Event |
|------|-------|
| 2026-12-22 15:47 | Repository created as `m-sameer/corpora` |
| 2026-12-22 15:50 | Renamed to `m-sameer/nusakh` |
| 2026-12-22 15:53 | CI/CD pipeline fixed (16/16 tests passing) |
| 2026-12-22 16:02 | Pre-commit hooks configured |
| 2026-12-22 16:05 | Release v1.0.0 created |
| 2026-12-22 17:04 | Zenodo deposition created (ID: 25534149) |
| 2026-12-22 17:06 | **DOI assigned: 10.5281/zenodo.25534149** |
| 2026-12-22 17:07 | DOI added to CITATION.cff and README |

---

## 🏆 Achievement Unlocked!

✅ **Scholarly Digital Edition Published**  
✅ **Open Access (CC0 1.0)**  
✅ **Persistent DOI**  
✅ **Reproducible (deterministic conversion)**  
✅ **Validated (16/16 tests passing)**  
✅ **Archived (Zenodo + GitHub)**  

---

**Deployment Date:** 2026-12-22  
**Institution:** Universität Osnabrück  
**License:** CC0 1.0 (data) / MIT (scripts)  
**DOI:** [10.5281/zenodo.25534149](https://doi.org/10.5281/zenodo.25534149)

---

## 🙏 Acknowledgments

- **Saadat Matin** — Ghalib corpus (saadatm/ghalib)
- **Iqbal Academy Pakistan** — Iqbal corpus
- **Juweria Riaz Masood** — Ghalib collation
- **Ijaz Ubaid** — Community scholarship
- **UrduWeb Community** — Collaborative digitization

---

**🎉 Congratulations! Your classical Urdu poetry corpus is now permanently archived and citable!**
