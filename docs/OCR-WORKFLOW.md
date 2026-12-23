# OCR workflow: Dagh Dehlvi

Nothing from this workflow is published yet.

## Settle the source first

The two files in use do not identify a printed edition.

- The title page of volume 1 reads "ترتیب و پیشکش سعید خان" and gives a website. The pages were set on a computer. This is a modern compilation, not a scan of a historical edition.
- The page images inside the PDF are 450 × 900 pixels, about 70 to 100 pixels per inch. Rendering them at 300 dpi enlarges them and adds no detail.
- The pages carry an "All rights reserved" watermark of the Iqbal Cyber Library.

So a perfect transcription would still rest on a text of unknown origin. Before checking 811 pages, look for:

1. **A scan of an identified edition** of Dagh's divans. This is the better base text. The compilation itself (scan page 12) names three early printings to look for: *Mahtab-e Dagh* (Matba-e Aziz-e Dakan, Hyderabad, 1892), *Yadgar-e Dagh* (Islamia Steam Press, Lahore, 1905) and the masnavi *Faryad-e Dagh* (1884). Check these details against a library catalogue.
2. **An existing e-text.** The same library offers plain text for some titles, as it does for Iqbal. That would replace the OCR.

If you keep the present source, prefer `969-416-228-013.pdf` and `-014.pdf`. They have the same image size without the added footer.

Record the choice in `corpora/dagh/source-vol1.json`. The converter stops while a field is empty.

## Steps

1. **Images.** `scripts/ocr/prepare_pages.py`, then `scripts/ocr/remove_watermarks.py` for the copy used by OCR.
2. **Draft.** `scripts/ocr/kraken_batch.py`, with the model from Zenodo 10.5281/zenodo.14574660 and Kraken 7.3 in its own environment.
3. **Check.** Compare every line with the *original* image. Watermark removal can erase faint strokes. Use one editor for the whole volume:
   - `scripts/ocr/verify_app.py`, or
   - LAREX, with folders made by `scripts/ocr/prep_larex_import.py`.
4. **Record.** Pages count as checked only with a record of who checked them:
   - `verify_app.py --export --by "Name"`, or
   - `python -m nusakh verify-page FILES --by "Name"` for LAREX exports.

   Changing a file afterwards cancels its record.
5. **Convert.** `python -m nusakh build-dagh vol1` makes a page transcription in TEI. It stops at any page that is unchecked, changed or empty.
6. **Edit.** Marking poems and couplets needs an editor and is not automated.

Check numbers with special care. On scan page 12 the draft reads 1592 for 1892 and 1176 for 4176.

## Pilot before scaling up

Take ten pages from different parts of the volume through all the steps. Have two people correct them independently, then measure:

```sh
python -m nusakh accuracy corrected-by-A/ ocr-workspace/draft-ocr/   # quality of the OCR
python -m nusakh accuracy corrected-by-A/ corrected-by-B/            # agreement of the correctors
```

Report both figures with the edition. The model's published character error rate is 4.13 %. If errors fell evenly, about four in five 40-character lines would need a correction.
