# JSONL data dictionary

One JSON object per verse line, in document order. Verse quoted inside notes is left out. Missing values are `null`.

| Field | Meaning |
|---|---|
| `corpus_id` | `kulliyat-e-ghalib` or `kulliyat-e-iqbal` |
| `xml_id` | Identifier of the line in the TEI. Unique; use it for citation |
| `section`, `section_head` | Nearest section or appendix, and its title |
| `diwan`, `diwan_head` | Iqbal only: the book |
| `genre`, `radif` | Ghalib only: genre division and radif letter |
| `poem_id`, `poem_title` | The poem or entry |
| `poem_type` | `ghazal`, `nazm`, `rubai`, `entry` and so on |
| `label` | Last speaker or section label before the line, within the poem |
| `unit_type` | `couplet`, `hemistich`, `quatrain`, `quintain` or `sestet` |
| `couplet_id`, `couplet_n` | Identifier and number of that unit |
| `couplet_part` | `I` or `F` for a couplet divided between speakers |
| `line_n` | Position of the line in the unit |
| `lang` | Declared language. Persian in Iqbal is not marked |
| `text` | Reading text |
| `has_apparatus` | The line has an encoded variant |
| `has_note` | The line has an editorial note in the TEI |
| `variants` | List of `wit` (witness ids) and `text` |
| `source` | Ghalib: file in the source repository. Iqbal: poem id in `sources/iqbal` |
