# Changelog

## 1.1.1 (2026-12-23)

- Ghalib: credited by name everyone listed on the credits page of the web edition, in the TEI header, README, citation file and Zenodo metadata. Six of the UrduWeb.org typists had appeared only as "volunteers", and Owais Qarni, who typed the Raza edition, was missing.
- The verse text and notes are unchanged in both corpora.

## 1.1.0 (2026-12-23)

### Corrected data: Iqbal

Version 1.0.0 of this corpus is defective. The converter discarded any text that followed a tagged pen-name.

- Restored the text of 59 verse lines.
- Restored 4 missing verse lines: a couplet in the preface to *Bang-e-Dra* and the epigraph to the ghazals of *Bal-e-Jibril*.
- Restored 106 speaker and section labels inside poems, Iqbal's headnote to the first ghazal of the second part of *Bal-e-Jibril*, the footnote on Weimar, and the text in Abdul Qadir's preface to *Bang-e-Dra* that followed a footnote.
- Removed a three-line closing colophon that was written into the script and is not in the source.
- Restored the pen-name sign (U+0614), which had been stripped.
- Separated two quatrains that had been joined to ghazals 2 and 5 of *Bal-e-Jibril*. The corpus now has 629 poems, not 627.
- The file is now valid TEI. Version 1.0.0 had 43 schema errors.

### Removed

- Iqbal: the two prefaces of 1989, by Javid Iqbal and Muhammad Munawwar. They are in copyright and should not have been published under CC0. See `docs/RIGHTS.md`.

### Changed

- Iqbal: every verse line has an `xml:id`. All poem and couplet ids from 1.0.0 are kept.
- Iqbal: single lines are `hemistich`, not `couplet`. Two couplets divided between speakers use `@part`.
- Iqbal: implied stanza wrappers are gone; only stanzas marked in the source remain.
- Ghalib: verse text is unchanged. The header no longer calls the file a critical edition.
- Ghalib: the poem count is 522 plus 38 other entries, not 512. The old count left out the masnavis, sehras, salam, marsiya and mukhammas.
- Ghalib: couplets quoted in notes are no longer counted.
- JSONL: new fields `poem_type`, `label`, `unit_type`, `couplet_part` and `has_note`. `has_apparatus` now means an encoded variant only. Appendix lines now have a `section`.

### Project

- The conversion programs and the intermediate Iqbal source are now in the repository.
- Validation compares the committed files with fresh builds. Before, the schema download failed and was reported as a pass, and the files were regenerated before being checked.
- The TEI schema is stored in the repository at a fixed version (4.12.0).
- Removed the Aruuz checker, whose service address does not exist and whose metre table was wrong, and a tool that produced training data with invented coordinates.

## 1.0.0 (2026-12-22)

First release. Withdrawn from Zenodo on 23 December 2026 because of the text loss in the Iqbal corpus. Its DOI, 10.5281/zenodo.25534149, now leads to a notice of deletion.
