---
pretty_name: Myanmar Abhidan
language:
- my
license: other
license_name: cc-by-nc-4.0-except-dictionary-text
license_link: https://github.com/cpe-nlp-lab/abhidan/blob/main/data/LICENSE.md
size_categories:
- {{SIZE}}
tags:
- dictionary
- burmese
- myanmar
- lexicon
configs:
- config_name: entries
  default: true
  data_files: data/entries.parquet
- config_name: cited_works
  data_files: data/cited_works.parquet
- config_name: abbreviations
  data_files: data/abbreviations.parquet
---

# Myanmar Abhidan (မြန်မာအဘိဓာန် အကျဉ်းချုပ်)

A Burmese-to-Burmese dictionary as structured data, read from scans of the five printed volumes of the concise Myanmar dictionary. This is version **{{VERSION}}** with {{WORDS}} words and {{WORKS}} cited works.

```python
from datasets import load_dataset

words = load_dataset("cpe-kmutt-nlp/abhidan", "entries", split="train", revision="{{VERSION}}")
```

## What it covers

It is not the whole dictionary yet.

| Volume | Pages | Words |
|---|---|---|
{{COVERAGE}}

## How it was made

AI models read each scanned page separately. People who read Burmese settled the places where the readings differed. Each word says how far it was checked, in `review`:

| Value | Meaning | Words |
|---|---|---|
| `proofread` | A person compared the whole page with the scan | {{PROOFREAD}} |
| `checked` | A person checked this word where there was doubt | {{CHECKED}} |
| `agreed` | The separate readings agreed, or a rule settled them; no person looked at it | {{AGREED}} |

## Fields

**entries**, one row per word, in book order

| Field | Meaning |
|---|---|
| `id` | Stable ID. If a spelling is corrected, the old ID leads to the new one in `redirects` |
| `headword`, `homograph` | The word, and its number when several words are spelled alike |
| `letter`, `medial` | The consonant and medial it is filed under |
| `forms` | One item per part of speech: `pos`, `pronunciations`, `senses` |
| `forms.senses` | `number`, usage `labels`, `definition`, and quoted `examples` |
| `forms.senses.examples` | `text`, the `source` as printed, and `work`, its key in `cited_works` |
| `cross_refs` | `target` as printed, `kind` (`see`, `see_also`, `same`, `compare`) and the target's `id` when it is in this dataset |
| `origin` | Abbreviation of the language the word comes from |
| `printed_text` | The entry as printed. `⟨?⟩` marks print that cannot be read |
| `volume`, `page` | Where it is printed |
| `review` | How far it was checked, see above |

**cited_works** gives the title, author and publication behind each abbreviation in `work`. **abbreviations** spells out the codes in `pos`, `labels` and `origin`.

JSONL, CSV and SQLite copies, the alphabet order, the `redirects` and the changes in each version are on [GitHub](https://github.com/cpe-nlp-lab/abhidan/releases).

## Known limits

- The spelling is the book's own, including old spellings inside quotations. It is not corrected to modern usage.
- The error rate of the published text has not been measured on its own yet.
- Where print was damaged and a reviewer could tell what it said, `forms` has the restored text and `printed_text` keeps the gap.

Please report mistakes as [GitHub issues](https://github.com/cpe-nlp-lab/abhidan/issues), with the word and its volume and page.

## Licence

The CPE NLP Lab's own work on this dataset (its structure, field markup, links, IDs and review labels) is under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/).

The dictionary text itself comes from the printed book. Its rights have not been cleared, so this licence does not cover it.

## Citation

> Myanmar Abhidan dataset, version {{VERSION}}. CPE NLP Lab. https://github.com/cpe-nlp-lab/abhidan
