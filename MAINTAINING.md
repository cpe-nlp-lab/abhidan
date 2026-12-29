# Maintaining

## Publish new or corrected words

1. In the private repository, choose the pages in `config/public.json` and run:

   ```bash
   .venv/bin/python -m abhidan.export --pull-request
   ```

   It stops if a page is not fully reviewed, or if a published word disappears without a replacement.
2. Read the pull request. It lists the new, corrected and removed words.
3. Merge it when the check is green. The website updates a few minutes later; visitors may see the old one for about ten minutes more.

Without `--pull-request`, the export only writes the files here, so you can look at them first.

If the export lists a word that is gone for good, run it again with `--retire ID`.

## Release the dataset

Tag a commit on `main` with the date. A second release on one day ends in `.1`.

```bash
git tag 2026.12.26
```

```bash
git push origin 2026.12.26
```

GitHub builds the files and uploads them to Hugging Face, and makes a public GitHub release when those are on.

**Public releases are off** until the repository variable `DATASET_RELEASE` is `on`. Leave it off until the rights to the text are cleared. Until then, uploads only go to a private Hugging Face dataset; a public one is refused.

## Undo

- Website: press **Revert** on the merged pull request, add the label `undo` to the new one, and merge it. The label lets words and links added by the bad update disappear again; every other check still runs.
- Dataset: never change a published version. Fix the data and release a new one.

## Fix a mistake someone reported

Fix it in the private repository, then export. Never edit `data/` here.

## Change the website

Edit `site/index.html`, then:

```bash
.venv/bin/python tools/build_site.py && .venv/bin/python -m http.server 8160 -d dist/site
```

## Update the progress numbers

`site/progress/index.html` is a dated snapshot. After reviewers' answers are applied in the private repository, change the numbers and the date together in a pull request. Show totals only, never a reviewer's own numbers.

## Run the checks

```bash
python3.12 -m venv .venv && .venv/bin/pip install -r requirements-test.txt && .venv/bin/playwright install chromium
```

```bash
.venv/bin/python tools/check.py --base main && .venv/bin/python -m pytest -q
```

## One-time setup on GitHub

1. Settings → Pages → Source: **GitHub Actions**.
2. Settings → Branches: protect `main` and require the **check** job.
3. Issues → Labels: add a label named `undo`.
4. For dataset releases, once the rights are cleared: Settings → Secrets and variables → Actions → Variables, add `DATASET_RELEASE` = `on`. Extend the licence to the dictionary text, as far as the permission allows, in `data/LICENSE.md`, `README.md` and `tools/dataset_card.md`.
5. For Hugging Face: add the variable `HF_DATASET` = `organization/name` and the secret `HF_TOKEN`, a token that can write to that organization's repositories. The first upload creates the dataset as private.
