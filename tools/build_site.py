import argparse
import hashlib
import json
import shutil
from pathlib import Path

import dataset
from dataset import Dataset

SITE = dataset.ROOT / "site"
OUTPUT = dataset.ROOT / "dist" / "site"
BURMESE_DIGITS = str.maketrans("0123456789", "၀၁၂၃၄၅၆၇၈၉")
DATA_FILES = ("entries.json", "reference.json")
ADDRESS = "{{ADDRESS}}"
HASH_LENGTH = 10


def site_entry(entry: dict, consonants: list[str], marks: list[str]) -> dict:
    forms = [
        {
            "pos": form["pos"],
            "pronunciation": " / ".join(form["pronunciations"]) or None,
            "senses": [
                {**sense, "examples": [{key: value for key, value in x.items() if value} for x in sense["examples"]]}
                for sense in form["senses"]
            ],
        }
        for form in entry["forms"]
    ]
    return {
        "id": entry["id"],
        "headword": entry["headword"],
        "homograph": entry["homograph"],
        "forms": forms,
        "cross_refs": [r["target"] for r in entry["cross_refs"]],
        "origin": entry["origin"],
        "vol": entry["volume"],
        "page": str(entry["page"]).translate(BURMESE_DIGITS),
        "c": consonants.index(entry["letter"]) if entry["letter"] else None,
        "m": marks.index(entry["medial"]) + 1 if entry["medial"] else 0,
    }


def site_files(data: Dataset) -> dict[str, str]:
    consonants = data.alphabet["consonants"]
    medials = data.alphabet["medials"]
    entries = [site_entry(e, consonants, [m["mark"] for m in medials]) for e in data.entries]
    shared = {
        "pages": sum(volume["pages"] for volume in data.coverage.values()),
        "consonants": consonants,
        "medials": [[m["mark"], m["name"]] for m in medials],
        "abbr": {a["abbreviation"]: a["full"] for a in data.abbreviations},
        "roles": {a["abbreviation"]: a["role"] for a in data.abbreviations},
        "works": {w["abbreviation"]: {key: w[key] or "" for key in ("title", "author", "publication")} for w in data.cited_works},
        "redirects": {source: target for source, target in data.redirects.items() if target},
    }
    return {name: json.dumps(content, ensure_ascii=False, separators=(",", ":")) for name, content in zip(DATA_FILES, (entries, shared))}


def with_versions(page: str, files: dict[str, str]) -> str:
    for name, content in files.items():
        if name not in page:
            raise ValueError(f"site/index.html never loads {name}")
        page = page.replace(name, f"{name}?v={hashlib.sha256(content.encode()).hexdigest()[:HASH_LENGTH]}")
    return page


def add_pictures(files: dict[str, str], pictures: Path) -> None:
    sizes = json.loads((pictures / "sizes.json").read_text())
    entries = json.loads(files["entries.json"])
    missing = [e["headword"] for e in entries if e["id"] not in sizes]
    if missing:
        raise ValueError(f"{len(missing)} words have no picture, such as {missing[0]}")
    for entry in entries:
        entry["pic"] = sizes[entry["id"]]
    files["entries.json"] = json.dumps(entries, ensure_ascii=False, separators=(",", ":"))


def build(output: Path, address: str, pictures: Path | None = None) -> None:
    files = site_files(dataset.load())
    if pictures:
        add_pictures(files, pictures)
    if output.exists():
        shutil.rmtree(output)
    shutil.copytree(SITE, output, ignore=shutil.ignore_patterns(".DS_Store"))
    if pictures:
        shutil.copytree(pictures, output / "words", ignore=shutil.ignore_patterns("*.json"))
    for name, content in files.items():
        (output / name).write_text(content)
    page = with_versions((SITE / "index.html").read_text(), files)
    (output / "index.html").write_text(page.replace(ADDRESS, address.rstrip("/")))


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the website from the dataset.")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--address", default="", help="public address of the site, used by link previews")
    parser.add_argument("--pictures", type=Path, help="folder of word pictures cut from the printed book; for a local copy only, until the scans are cleared for publishing")
    args = parser.parse_args()
    build(args.output, args.address, args.pictures)
    size = sum(p.stat().st_size for p in args.output.rglob("*") if p.is_file())
    print(f"{args.output}: {size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
