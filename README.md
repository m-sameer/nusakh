# nusakh (نسخ)

TEI P5 corpora of Urdu poetry, with line-level JSONL derived from them. Every file can be rebuilt from its source by script.

> [!WARNING]
> **Do not use the Iqbal corpus from version 1.0.0.** It lost text in 59 verse lines and left out 4 verse lines and 106 speaker and section labels. See the [changelog](CHANGELOG.md).

## Contents

<!-- stats:start -->
| Corpus | Poems | Other entries | Couplets | Verse lines | Lines with encoded variants |
|---|---:|---:|---:|---:|---:|
| Ghalib | 522 | 38 | 4,269 | 8,745 | 24 |
| Iqbal | 629 | 0 | 4,732 | 9,473 | 0 |
<!-- stats:end -->

*Other entries* are fragments and stray verses that the source prints in a miscellany. How each unit is counted is defined in [`nusakh/tei.py`](nusakh/tei.py). These figures are generated from the data.

| Corpus | Source | What it is |
|---|---|---|
| Ghalib | [saadatm/ghalib](https://github.com/saadatm/ghalib), commit `03fcabc` | Text collated by Juweria Riaz Masood from earlier editions, with her notes |
| Iqbal | [Iqbal Cyber Library e-text 2332](https://iqbalcyberlibrary.net/txt/2332.txt) | E-text of the Iqbal Academy Pakistan edition |
| Dagh | Not yet published | OCR in progress; see [the workflow](docs/OCR-WORKFLOW.md) |

## What this is, and is not

These are encodings of texts that others edited. They are not new critical editions: nothing here has been collated afresh against manuscripts or printed books. Ghalib carries the source's notes, and only variants that could be recognised with certainty are encoded as `<app>`. Iqbal has no apparatus. Read the [known issues](docs/KNOWN-ISSUES.md) before relying on the data.

## Credits

The Ghalib corpus rests on the work of the volunteers of [Urdu Mahfil](https://www.urduweb.org/mehfil/) (UrduWeb.org) and on the [web edition](https://saadatm.github.io/ghalib/) made from it. This project only encoded their text. Roles follow the edition's own credits page, [اتحادِ عمل](https://github.com/saadatm/ghalib/blob/03fcabc61d8b00dc7415aeaddc009957688e4f8c/%D8%A7%D8%AA%D8%AD%D8%A7%D8%AF-%D8%B9%D9%85%D9%84.html.pm).

| Work | People |
|---|---|
| Arrangement and research; correction and additions | Juweria Riaz Masood (جویریہ ریاض مسعود), Ijaz Ubaid (اعجاز عبید) |
| Typing of the *Diwan*, UrduWeb.org team | Ijaz Ubaid (also known as Ijaz Akhtar, اعجاز اختر), Syeda Shagufta (سیدہ شگفتہ), Nabeel Naqvi (نبیل نقوی), Shoaib Iftikhar (شعیب افتخار), Mohib Alvi (محب علوی), Rizwan (رضوان), Shamshad Ahmad Khan (شمشاد احمد خان) |
| Typing of the Raza edition | Owais Qarni (اویس قرنی) |
| Web edition, 2021 | Saadat Mateen (سعادت متین) |

Most spellings in Latin script are ours; corrections are welcome.

The Iqbal corpus comes from the e-text of the Iqbal Academy Pakistan edition, published by the Iqbal Cyber Library.

## Use

- TEI: `corpora/*/tei/*.xml`
- JSONL: `corpora/*/derived/*.jsonl`, described in the [data dictionary](docs/DATA-DICTIONARY.md)

Cite a line by its `xml:id` and the version of the dataset.

## Rebuild and check

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python -m nusakh fetch      # Ghalib source at the pinned commit
python -m nusakh all        # rebuild TEI, JSONL, manifest and the table above
python -m nusakh validate   # schema, references, fresh-build comparison, metadata
python -m unittest discover -s tests
```

A check that cannot run counts as a failure.

## Documentation

- [Provenance](docs/PROVENANCE.md): where each text comes from and how it was converted
- [Editorial decisions](docs/EDITORIAL.md): every change and interpretation
- [Known issues](docs/KNOWN-ISSUES.md)
- [Rights](docs/RIGHTS.md)
- [OCR workflow](docs/OCR-WORKFLOW.md)

## Citation and licence

See [`CITATION.cff`](CITATION.cff). Please also cite the source editions. Licences differ by component; see [Rights](docs/RIGHTS.md).
