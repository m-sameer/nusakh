# Provenance

## Ghalib

| | |
|---|---|
| Source | https://github.com/saadatm/ghalib |
| Version | commit `03fcabc61d8b00dc7415aeaddc009957688e4f8c` |
| Conversion | `nusakh/ghalib/` |
| Text checked by | `tests/test_ghalib_fidelity.py`: every verse line and all 473 notes against the source |

The source is a web edition by Saadat Mateen of the text collated by Juweria Riaz Masood. That text builds on the Urdu Mahfil edition of 2006–2008. Everyone involved is named in the [README](../README.md#credits). The witnesses it cites are listed in the TEI header. They are cited through the source; this project has not consulted them.

## Iqbal

| | |
|---|---|
| Source | https://iqbalcyberlibrary.net/txt/2332.txt |
| SHA-256 | `23faf3f4bd83eec39ab0bf0e679ad3fb4da2d9430eb3ead5d41e690d9e295ea3` |
| Downloaded | On or before 18 December 2026 |
| Stage 1 | `nusakh/iqbal/segment.py`: e-text to `sources/iqbal/*.xml` |
| Stage 2 | `nusakh/iqbal/to_tei.py`: to TEI, applying `sources/iqbal/editorial.json` |
| Text checked by | `tests/test_iqbal.py`: every line of the body of the e-text is accounted for |

The colophon in the e-text names the Iqbal Academy Pakistan edition, ISBN 969-416-000-6, printings of 1990, 1994 and 2000. It does not say which printing the e-text follows, or how it was made.

The raw e-text is not in the repository. To repeat stage 1, save it as `sources/iqbal/raw/2332.txt` and run `python -m nusakh segment-iqbal`. The program refuses a file with another checksum.

## Dagh

See [the OCR workflow](OCR-WORKFLOW.md).

## Use of AI

AI assistants helped to write and review the software and documentation. No AI-generated transcription is used in a published text. An experimental AI transcription of a few Dagh pages was made in December 2026. It was unusable and is not part of any output.
