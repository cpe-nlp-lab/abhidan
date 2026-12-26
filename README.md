# Myanmar Abhidan

The concise Myanmar dictionary (မြန်မာအဘိဓာန် အကျဉ်းချုပ်) as a website and a dataset.

- `data/` is the dictionary: one JSON line per word, one file per volume
- `site/` is the website, built from `data/`
- `tools/` checks the data and builds the website and the downloads

It holds a sample of the dictionary for now; `data/coverage.json` lists the pages. The fields are explained in the [dataset card](tools/dataset_card.md).

Found a mistake? Please open an issue with the word, its volume and its page. The files in `data/` are generated, so changes made to them here would be overwritten.

## Licence

The code is under the [MIT licence](LICENSE). The fonts are under the [SIL Open Font License](site/fonts/OFL.txt). The lab's own work on the data is under [CC BY-NC 4.0](data/LICENSE.md). The dictionary text itself is not covered by any of these: its rights have not been cleared.

To run it yourself or publish an update, see [MAINTAINING.md](MAINTAINING.md).
