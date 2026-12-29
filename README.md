# Myanmar Abhidan

The concise Myanmar dictionary (မြန်မာအဘိဓာန် အကျဉ်းချုပ်) as a website and a dataset.

- `data/` is the dictionary: one JSON line per word, one file per volume
- `site/` is the website, built from `data/`
- `tools/` checks the data and builds the website and the downloads

It holds a sample of the dictionary for now; `data/coverage.json` lists the pages. The fields are explained in the [dataset card](tools/dataset_card.md).

Found a mistake? Please open an issue with the word, its volume and its page. The files in `data/` are generated, so changes made to them here would be overwritten.

## License and copyright

[မြန်မာဘာသာဖြင့် ဖတ်ရန်](data/LICENSE.md#မူပိုင်ခွင့်နှင့်-အသုံးပြုခွင့်လိုင်စင်)

The dictionary is the work of the Myanmar Language Commission (မြန်မာစာအဖွဲ့), published 1978–1980. Its content remains the property of its copyright holders, who have not yet authorized its release, and this project claims no ownership of it.

| Part | License |
|---|---|
| Original dictionary content | None given yet; see the [full statement](data/LICENSE.md) |
| The project's own work on the data | [CC BY-NC 4.0](data/LICENSE.md) |
| Code | [MIT](LICENSE) |
| Fonts | SIL Open Font License: [Noto](site/fonts/OFL.txt), [Libre Franklin](site/fonts/OFL-LibreFranklin.txt) |

To run it yourself or publish an update, see [MAINTAINING.md](MAINTAINING.md).
