# Editorial decisions

## Principle

Readings follow the source, including its apparent errors. Decisions about structure are listed here or in `sources/iqbal/editorial.json`, never made silently.

## Both corpora

- JSONL `text` leaves out notes, variant readings and footnote marks, and collapses white space. Nothing else is changed.
- `<app>` is used only for notes that follow a fixed wording and whose lemma is found in the line. All other notes stay as prose in `<note>`.

## Iqbal

**Characters.** Text is in Unicode NFC, which changes the order of some combining marks on 26 lines and joins five hamza sequences. It is canonically equivalent to the source.

**Titles.** Poem titles follow the table of contents of the e-text, which sometimes spells them differently from the heading over the poem. Seven section titles are editorial and marked `<supplied>`.

**Verse units.** Lines are paired in order. An odd last line is a `hemistich`. This is a rule, not a reading of each poem.

**Divided couplets.** Two couplets are shared by two speakers (`part="I"` and `part="F"`).

**Separated poems.** Two quatrains are printed after ghazals without a heading. The table of contents lists them as quatrains 1 and 2, so they are encoded as poems of their own.

**Pen-names.** `<persName type="takhallus">` is used only where the source prints the sign U+0614. Other uses of the name are not tagged.

**Labels.** Speakers, part numbers and stage directions inside a poem are all `<label>`. They are not told apart, because the rules that find them cannot do so reliably.

**Left out.** The two prefaces of 1989, which are in copyright ([Rights](RIGHTS.md)), the editorial board, the tables of contents, repeated section headings and repeated invocations (بسم اللہ).
