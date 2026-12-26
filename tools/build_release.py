import argparse
import csv
import json
import shutil
import sqlite3
import subprocess
import zipfile
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

import dataset
from dataset import Dataset

OUTPUT = dataset.ROOT / "dist" / "release"
CARD = dataset.ROOT / "tools" / "dataset_card.md"
TEXTS = pa.list_(pa.string())
EXAMPLE = pa.struct([("text", pa.string()), ("source", pa.string()), ("work", pa.string())])
SENSE = pa.struct([("number", pa.int32()), ("labels", TEXTS), ("definition", pa.string()), ("examples", pa.list_(EXAMPLE))])
FORM = pa.struct([("pos", pa.string()), ("pronunciations", TEXTS), ("senses", pa.list_(SENSE))])
CROSS_REF = pa.struct([("target", pa.string()), ("kind", pa.string()), ("id", pa.string())])
COLUMNS = {
    "entries": pa.schema([
        ("id", pa.string()), ("headword", pa.string()), ("homograph", pa.int32()), ("letter", pa.string()), ("medial", pa.string()),
        ("forms", pa.list_(FORM)), ("cross_refs", pa.list_(CROSS_REF)), ("origin", pa.string()), ("printed_text", pa.string()),
        ("volume", pa.int32()), ("page", pa.int32()), ("review", pa.string()),
    ]),
    "cited_works": pa.schema([(name, pa.string()) for name in ("abbreviation", "title", "author", "publication")]),
    "abbreviations": pa.schema([(name, pa.string()) for name in ("abbreviation", "full", "role")]),
}
SIZE_CLASSES = ((1_000, "n<1K"), (10_000, "1K<n<10K"), (100_000, "10K<n<100K"))
SQL = """
CREATE TABLE info (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE entries (id TEXT PRIMARY KEY, position INTEGER, headword TEXT, homograph INTEGER, letter TEXT, medial TEXT, origin TEXT, printed_text TEXT, volume INTEGER, page INTEGER, review TEXT);
CREATE TABLE senses (id INTEGER PRIMARY KEY, entry_id TEXT REFERENCES entries(id), form INTEGER, pos TEXT, pronunciations TEXT, number INTEGER, labels TEXT, definition TEXT);
CREATE TABLE examples (sense_id INTEGER REFERENCES senses(id), text TEXT, source TEXT, work TEXT);
CREATE TABLE cross_refs (entry_id TEXT REFERENCES entries(id), target TEXT, kind TEXT, target_id TEXT);
CREATE TABLE cited_works (abbreviation TEXT PRIMARY KEY, title TEXT, author TEXT, publication TEXT);
CREATE TABLE abbreviations (abbreviation TEXT, full TEXT, role TEXT);
CREATE TABLE redirects (id TEXT PRIMARY KEY, new_id TEXT);
CREATE INDEX entries_headword ON entries(headword);
CREATE INDEX senses_entry ON senses(entry_id);
CREATE INDEX examples_sense ON examples(sense_id);
CREATE INDEX cross_refs_entry ON cross_refs(entry_id);
"""


def tables(data: Dataset) -> dict[str, list[dict]]:
    return {"entries": data.entries, "cited_works": data.cited_works, "abbreviations": data.abbreviations}


def flat_senses(data: Dataset) -> list[dict]:
    return [
        {
            "id": e["id"], "headword": e["headword"], "homograph": e["homograph"], "pos": f["pos"], "pronunciations": " / ".join(f["pronunciations"]),
            "sense": s["number"], "labels": " / ".join(s["labels"]), "definition": s["definition"],
            "examples": "\n".join(f"“{x['text']}” {x['source'] or ''}".strip() for x in s["examples"]),
            "origin": e["origin"], "volume": e["volume"], "page": e["page"], "review": e["review"],
        }
        for e in data.entries for f in e["forms"] for s in f["senses"]
    ]


def write_parquet(data: Dataset, version: str, folder: Path) -> None:
    folder.mkdir(parents=True)
    for name, rows in tables(data).items():
        columns = COLUMNS[name].with_metadata({"version": version})
        pq.write_table(pa.Table.from_pylist(rows, schema=columns), folder / f"{name}.parquet", compression="zstd")


def write_jsonl(data: Dataset, version: str, folder: Path) -> None:
    folder.mkdir(parents=True)
    for name, rows in tables(data).items():
        (folder / f"{name}.jsonl").write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows))
    info = {"version": version, "coverage": data.coverage, "alphabet": data.alphabet, "redirects": data.redirects}
    (folder / "dataset.json").write_text(json.dumps(info, ensure_ascii=False, indent=1) + "\n")


def write_csv(data: Dataset, folder: Path) -> None:
    folder.mkdir(parents=True)
    for name, rows in {"senses": flat_senses(data), "cited_works": data.cited_works, "abbreviations": data.abbreviations}.items():
        with (folder / f"{name}.csv").open("w", encoding="utf-8-sig", newline="") as target:
            writer = csv.DictWriter(target, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)


def write_sqlite(data: Dataset, version: str, path: Path) -> None:
    with sqlite3.connect(path) as db:
        db.executescript(SQL)
        db.execute("INSERT INTO info VALUES ('version', ?)", (version,))
        for position, e in enumerate(data.entries, 1):
            db.execute("INSERT INTO entries VALUES (?,?,?,?,?,?,?,?,?,?,?)", (
                e["id"], position, e["headword"], e["homograph"], e["letter"], e["medial"], e["origin"], e["printed_text"], e["volume"], e["page"], e["review"]))
            db.executemany("INSERT INTO cross_refs VALUES (?,?,?,?)", [(e["id"], r["target"], r["kind"], r["id"]) for r in e["cross_refs"]])
            for number, form in enumerate(e["forms"], 1):
                for s in form["senses"]:
                    row = (e["id"], number, form["pos"], " / ".join(form["pronunciations"]), s["number"], " / ".join(s["labels"]), s["definition"])
                    sense_id = db.execute("INSERT INTO senses (entry_id, form, pos, pronunciations, number, labels, definition) VALUES (?,?,?,?,?,?,?)", row).lastrowid
                    db.executemany("INSERT INTO examples VALUES (?,?,?,?)", [(sense_id, x["text"], x["source"], x["work"]) for x in s["examples"]])
        db.executemany("INSERT INTO cited_works VALUES (:abbreviation, :title, :author, :publication)", data.cited_works)
        db.executemany("INSERT INTO abbreviations VALUES (:abbreviation, :full, :role)", data.abbreviations)
        db.executemany("INSERT INTO redirects VALUES (?,?)", data.redirects.items())
    db.close()


def zip_folder(folder: Path, target: Path) -> None:
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(folder.iterdir()):
            archive.write(path, path.name)


def dataset_card(data: Dataset, version: str) -> str:
    words = len(data.entries)
    coverage = "\n".join(f"| {volume} | {row['pages']:,} | {row['words']:,} |" for volume, row in data.coverage.items())
    levels = {level: sum(e["review"] == level for e in data.entries) for level in ("proofread", "checked", "agreed")}
    values = {
        "VERSION": version, "WORDS": f"{words:,}", "WORKS": f"{len(data.cited_works):,}", "COVERAGE": coverage,
        "SIZE": next((name for limit, name in SIZE_CLASSES if words < limit), "100K<n<1M"),
        **{level.upper(): f"{count:,}" for level, count in levels.items()},
    }
    card = CARD.read_text()
    for name, value in values.items():
        card = card.replace("{{" + name + "}}", value)
    return card


def previous_version(version: str) -> str | None:
    merged = subprocess.run(["git", "-C", str(dataset.ROOT), "tag", "--merged", "HEAD", "--sort=-version:refname"], capture_output=True, text=True).stdout.split()
    return next((tag for tag in merged if dataset.VERSION.fullmatch(tag) and tag != version), None)


def verify(data: Dataset, folder: Path) -> None:
    from datasets import load_dataset

    for name, rows in tables(data).items():
        loaded = load_dataset(str(folder), name, split="train", cache_dir=str(folder.parent / "cache"))
        if loaded.num_rows != len(rows) or loaded[0] != rows[0] or loaded[-1] != rows[-1]:
            raise SystemExit(f"{name}: the Hugging Face copy does not match the dataset")


def build(version: str, output: Path) -> None:
    data = dataset.load()
    if output.exists():
        shutil.rmtree(output)
    files = output / "files"
    files.mkdir(parents=True)
    hugging_face = output / "huggingface"
    write_parquet(data, version, hugging_face / "data")
    (hugging_face / "README.md").write_text(dataset_card(data, version))
    write_jsonl(data, version, output / "jsonl")
    write_csv(data, output / "csv")
    write_sqlite(data, version, files / f"abhidan-{version}.sqlite")
    for name, folder in (("jsonl", output / "jsonl"), ("csv", output / "csv"), ("parquet", hugging_face / "data")):
        zip_folder(folder, files / f"abhidan-{version}-{name}.zip")
    before = previous_version(version)
    notes = dataset.change_summary(dataset.load(before) if before else Dataset(), data)
    (output / "notes.md").write_text((f"Changes since {before}\n\n" if before else "First release\n\n") + notes)
    verify(data, hugging_face)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the downloadable dataset files for one version.")
    parser.add_argument("version", type=dataset.valid_version, help="the release date, like 2026.12.26")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    build(args.version, args.output)
    for path in sorted((args.output / "files").iterdir()):
        print(f"{path.name}: {path.stat().st_size / 1e6:.2f} MB")


if __name__ == "__main__":
    main()
