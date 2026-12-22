# 🎉 Repository Setup Complete!

## ✅ What's Been Done

### 1. GitHub Repository Created
- **URL:** https://github.com/m-sameer/corpora
- **Name:** `corpora`
- **Description:** Urdu Poetry TEI-P5 Corpora: Kulliyat-e-Ghalib & Kulliyat-e-Iqbal — Scholarly Digital Critical Editions
- **Visibility:** Public
- **Default Branch:** `main`

### 2. Initial Commit Pushed
```
commit 46b0c4f: fix: Exclude editorial footnote lines from JSONL export (v1.0.0)

Data integrity audit fixes:
- Exclude 28 <l> elements inside <note> (editorial footnotes)
- Fix couplet counting (leaf lg only, no nested wrappers)
- Compact source URLs (repo-relative paths)
- Add Test 6: No Note Leakage validation
- Ghalib: 8,773 → 8,745 lines (28 excluded)
- Iqbal: 9,469 lines (unchanged, 13 single-line couplets documented)
- JSONL size reduced 11% (12.0 MB → 10.7 MB)
```

### 3. Release Tag v1.0.0 Created
- **Tag:** `v1.0.0`
- **Release URL:** https://github.com/m-sameer/corpora/releases/tag/v1.0.0
- **Status:** ✅ Pushed to GitHub

### 4. Files in Repository (17 files)
```
.github/workflows/validate.yml          # CI/CD workflow
.gitignore                              # Git ignore rules
.zenodo.json                            # Zenodo metadata
CITATION.cff                            # Citation metadata
LICENSE                                 # Dual-licensing explanation
LICENSES/CC0-1.0.txt                    # CC0 1.0 Universal
LICENSES/MIT.txt                        # MIT License
README.md                               # Documentation
manifest.json                           # Checksums & counts
corpora/ghalib/tei/kulliyat-e-ghalib.xml       # Ghalib TEI-P5 (1.9 MB)
corpora/ghalib/derived/kulliyat-e-ghalib.jsonl # Ghalib JSONL (6.1 MB)
corpora/iqbal/tei/kulliyat-e-iqbal.xml         # Iqbal TEI-P5 (2.0 MB)
corpora/iqbal/derived/kulliyat-e-iqbal.jsonl   # Iqbal JSONL (4.6 MB)
scripts/export_jsonl.py                 # JSONL exporter
scripts/validate_tei.py                 # Validation suite
AUDIT-REPORT-v1.0.0.md                  # Data integrity audit
fix_corpus_issues.py                    # Audit fix script
```

---

## 📋 Next Steps

### Step 1: Enable Zenodo Webhook (REQUIRED)

**⚠️ IMPORTANT: Do this BEFORE Zenodo can archive your release!**

1. Go to: **https://zenodo.org/account/settings/github/**
2. Find `m-sameer/corpora` in the repository list
3. **Toggle ON** the repository (click the switch icon)

> This enables Zenodo to automatically detect new GitHub releases and archive them.

---

### Step 2: Verify Release on GitHub

1. Go to: **https://github.com/m-sameer/corpora/releases/tag/v1.0.0**
2. Verify the release shows:
   - Tag: `v1.0.0`
   - Release title: `v1.0.0 - Initial Release`
   - Source code archive (`.zip` and `.tar.gz`)

---

### Step 3: Wait for Zenodo to Archive

After enabling the webhook:

1. Zenodo will automatically detect the `v1.0.0` tag
2. It will archive the repository source code
3. Zenodo will mint a DOI (e.g., `10.5281/zenodo.XXXXXXX`)
4. You'll receive an email from Zenodo when complete

**Typical wait time:** 5-30 minutes

---

### Step 4: Update CITATION.cff with Zenodo DOI

Once Zenodo sends you the DOI:

1. Edit `CITATION.cff`:
   ```yaml
   doi: 10.5281/zenodo.XXXXXXX  # ← Replace with actual DOI from Zenodo
   ```

2. Edit `README.md`:
   ```bibtex
   doi       = {10.5281/zenodo.XXXXXXX},  # ← Replace with actual DOI
   ```

3. Commit and push:
   ```bash
   cd /Users/sameer/Downloads/Library/corpora
   git add CITATION.cff README.md
   git commit -m "docs: Add Zenodo DOI after v1.0.0 release"
   git push
   ```

---

## 📊 Corpus Statistics (v1.0.0)

| Poet | Poems | Couplets | Lines | TEI Size | JSONL Size |
|------|-------|----------|-------|----------|------------|
| **Ghalib** | 512 | 4,271 | 8,745 | 1.9 MB | 6.1 MB |
| **Iqbal** | 627 | 4,741 | 9,469 | 2.0 MB | 4.6 MB |
| **Total** | **1,139** | **9,012** | **18,214** | 3.9 MB | **10.7 MB** |

---

## 🔍 Verification Commands

### Check Repository Status
```bash
cd /Users/sameer/Downloads/Library/corpora
git remote -v
git branch -a
git tag -l
```

### View Repository on Web
```bash
# Open GitHub repository
gh repo view m-sameer/corpora --web

# Open release page
gh release view v1.0.0 --web
```

### Run Validation (Local)
```bash
python3 scripts/validate_tei.py
```

### Check Determinism
```bash
python3 scripts/export_jsonl.py --check
```

---

## 🔗 Important Links

| Resource | URL |
|----------|-----|
| **GitHub Repository** | https://github.com/m-sameer/corpora |
| **Release v1.0.0** | https://github.com/m-sameer/corpora/releases/tag/v1.0.0 |
| **Zenodo GitHub Settings** | https://zenodo.org/account/settings/github/ |
| **Zenodo Uploads** (after archiving) | https://zenodo.org/deposit |
| **Audit Report** | `AUDIT-REPORT-v1.0.0.md` (in repo) |

---

## 📝 Data Integrity Summary

### Issues Fixed in v1.0.0

| Issue | Resolution |
|-------|------------|
| **Iqbal: -13 line deficit** | Documented as 13 legitimate single-line couplets (takhallus) |
| **Ghalib: +207 line surplus** | Excluded 28 `<note>` lines; fixed counting logic |
| **JSONL bloat** | Compact source URLs (11% size reduction) |

### Validation Tests: ✅ ALL 16 PASS

- ✅ XML Well-formedness (Ghalib & Iqbal)
- ✅ RelaxNG Schema Validation
- ✅ ID Integrity (no duplicates, no broken refs)
- ✅ Line Counts (JSONL matches TEI primary lines)
- ✅ Non-Empty Lines
- ✅ **No Note Leakage** (NEW - critical test)
- ✅ .zenodo.json Valid
- ✅ CITATION.cff Valid
- ✅ Manifest Checksums
- ✅ Manifest Counts

---

## 🎯 Quick Reference

### Add Zenodo DOI (After Archiving)
```bash
cd /Users/sameer/Downloads/Library/corpora

# Edit CITATION.cff - add DOI line
nano CITATION.cff

# Edit README.md - add DOI to bibtex
nano README.md

# Commit and push
git add CITATION.cff README.md
git commit -m "docs: Add Zenodo DOI"
git push
```

### View GitHub Actions (CI/CD)
```bash
gh run list --repo m-sameer/corpora
gh run watch --repo m-sameer/corpora
```

### Clone Repository (Fresh)
```bash
git clone https://github.com/m-sameer/corpora.git
cd corpora
python3 scripts/validate_tei.py
```

---

## ✅ Checklist

- [x] GitHub repository created (`m-sameer/corpora`)
- [x] Initial commit pushed
- [x] Release tag v1.0.0 created and pushed
- [x] CI/CD workflow enabled
- [ ] **Zenodo webhook enabled** ← DO THIS NOW
- [ ] Zenodo DOI received
- [ ] DOI added to `CITATION.cff`
- [ ] DOI added to `README.md`

---

**Setup completed:** 2026-12-22  
**Repository:** https://github.com/m-sameer/corpora  
**Release:** v1.0.0  
**Status:** ✅ Ready for Zenodo archiving
