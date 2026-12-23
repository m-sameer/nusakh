# Known issues

## Iqbal

- **Not collated.** The e-text has not been compared with a printed copy. Some readings look like typing errors, for example `یک لحظ` in `bang-e-dra-bd-3-nazm-054-c2080`, where `یک لحظہ` is expected. They are kept until checked against print.
- **Persian is not marked.** Persian lines carry the language code of Urdu. Do not use `lang` to separate the two languages.
- **Rule-based structure.** Couplet pairing and stanza breaks were not checked poem by poem.
- **Unusual code points.** The e-text writes heh with hamza as U+06C0; standard Urdu text uses U+06C2. It also uses the ligature U+FDF2. Normalise both before searching or comparing.

## Ghalib

- **Few encoded variants.** Only 24 of 473 notes are encoded as `<app>`. An empty `variants` field does not mean that no variant is recorded; see `has_note`.
- **Appendices.** 3,110 of the 8,745 lines come from four appendices, not the received *Diwan*. Use `section` to separate them.

Run `python -m nusakh qa ghalib` or `qa iqbal` for a list of characters to check.
