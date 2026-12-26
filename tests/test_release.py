import csv
import io
import sqlite3
import zipfile

import build_release
import dataset

VERSION = "2099.01.01"


def test_every_format_holds_every_word(tmp_path):
    data = dataset.load()
    build_release.build(VERSION, tmp_path / "release")
    files = tmp_path / "release" / "files"
    senses = sum(len(f["senses"]) for e in data.entries for f in e["forms"])
    examples = sum(len(s["examples"]) for e in data.entries for f in e["forms"] for s in f["senses"])

    db = sqlite3.connect(files / f"abhidan-{VERSION}.sqlite")
    count = lambda table: db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
    assert (count("entries"), count("senses"), count("examples")) == (len(data.entries), senses, examples)
    assert db.execute("SELECT value FROM info WHERE key = 'version'").fetchone() == (VERSION,)

    with zipfile.ZipFile(files / f"abhidan-{VERSION}-csv.zip") as archive:
        rows = list(csv.DictReader(io.StringIO(archive.read("senses.csv").decode("utf-8-sig"))))
    assert len(rows) == senses

    with zipfile.ZipFile(files / f"abhidan-{VERSION}-jsonl.zip") as archive:
        assert len(archive.read("entries.jsonl").splitlines()) == len(data.entries)

    card = (tmp_path / "release" / "huggingface" / "README.md").read_text()
    assert VERSION in card and "{{" not in card
