import argparse
import json
import re
import sys
import unicodedata
from collections import Counter

from jsonschema import Draft202012Validator

import dataset
from dataset import Dataset

SCHEMA = json.loads((dataset.ROOT / "tools" / "schema.json").read_text())
LARGEST_DROP = 0.01
SHOWN_PROBLEMS = 50
PRIVATE_TEXT = re.compile(r"[\w.+-]+@[\w-]+\.\w+|https?://|/Users/|<\?>")


def schema_problems(name: str, rows: list[dict], kind: str) -> list[str]:
    validator = Draft202012Validator({"$ref": f"#/$defs/{kind}", "$defs": SCHEMA["$defs"]})
    found = []
    for number, row in enumerate(rows, 1):
        for error in validator.iter_errors(row):
            found.append(f"{name} line {number}: {'.'.join(map(str, error.absolute_path)) or 'row'}: {error.message[:160]}")
    return found


def format_problems(data: Dataset) -> list[str]:
    found = [] if data.entries else ["data/entries has no words"]
    for name, rows in data.volume_files.items():
        found += schema_problems(name, rows, "entry")
    found += schema_problems("data/cited_works.jsonl", data.cited_works, "cited_work")
    return found + schema_problems("data/abbreviations.jsonl", data.abbreviations, "abbreviation")


def text_problems(data: Dataset) -> list[str]:
    found = []
    for name, rows in {**data.volume_files, "data/cited_works.jsonl": data.cited_works}.items():
        for number, row in enumerate(rows, 1):
            text = json.dumps(row, ensure_ascii=False)
            if private := PRIVATE_TEXT.search(text):
                found.append(f"{name} line {number}: {private.group()!r} does not belong in public data")
            if not unicodedata.is_normalized("NFC", text):
                found.append(f"{name} line {number}: text is not in normal Unicode form (NFC)")
    return found


def definition_problems(data: Dataset) -> list[str]:
    return [
        f"{e['id']} {e['headword']}: a sense has no definition and no quote"
        for e in data.entries for f in e["forms"] for s in f["senses"] if not s["definition"].strip() and not s["examples"]
    ]


def id_problems(data: Dataset) -> list[str]:
    counts = Counter(e["id"] for e in data.entries)
    found = [f"{key}: {count} words share this ID" for key, count in counts.items() if count > 1]
    for source, target in data.redirects.items():
        if source in counts:
            found.append(f"redirects.json: {source} is still a word")
        if target and target not in counts:
            found.append(f"redirects.json: {source} leads to {target}, which does not exist")
    return found


def link_problems(data: Dataset) -> list[str]:
    words, works = set(data.by_id), {w["abbreviation"] for w in data.cited_works}
    found = []
    for e in data.entries:
        found += [f"{e['id']} {e['headword']}: cross-reference to missing word {r['id']}" for r in e["cross_refs"] if r["id"] and r["id"] not in words]
        cited = {x["work"] for f in e["forms"] for s in f["senses"] for x in s["examples"] if x["work"]}
        found += [f"{e['id']} {e['headword']}: cited work {work} is not listed" for work in sorted(cited - works)]
    return found


def order_problems(data: Dataset) -> list[str]:
    ranks = {letter: rank for rank, letter in enumerate(data.alphabet.get("consonants", []))}
    found = []
    for name, rows in data.volume_files.items():
        volume = int(re.search(r"v(\d)", name).group(1))
        found += [f"{name}: {e['headword']} says volume {e['volume']}" for e in rows if e["volume"] != volume]
        for before, after in zip(rows, rows[1:]):
            if after["page"] < before["page"]:
                found.append(f"{name}: {after['headword']} (page {after['page']}) comes after page {before['page']}")
            if None not in (before["letter"], after["letter"]) and ranks[after["letter"]] < ranks[before["letter"]]:
                found.append(f"{name}: {after['headword']} ({after['letter']}) comes after {before['headword']} ({before['letter']})")
    return found


def coverage_problems(data: Dataset) -> list[str]:
    counts = Counter(str(e["volume"]) for e in data.entries)
    claimed = {volume: row["words"] for volume, row in data.coverage.items()}
    return [] if dict(counts) == claimed else [f"coverage.json says {claimed}, the files hold {dict(counts)}"]


def change_problems(old: Dataset, new: Dataset) -> list[str]:
    before, after = old.by_id, new.by_id
    found = [
        f"{key} {e['headword']}: a published word disappeared without a redirect"
        for key, e in before.items() if key not in after and key not in new.redirects
    ]
    found += [f"redirects.json: the redirect from {key} was removed" for key in old.redirects if key not in new.redirects and key not in after]
    if len(after) < len(before) * (1 - LARGEST_DROP):
        found.append(f"the dataset shrank from {len(before):,} to {len(after):,} words")
    return found


def problems(data: Dataset, old: Dataset | None = None) -> list[str]:
    if found := format_problems(data):
        return found
    checks = (text_problems, definition_problems, id_problems, link_problems, order_problems, coverage_problems)
    return [p for check in checks for p in check(data)] + (change_problems(old, data) if old else [])


def main() -> None:
    parser = argparse.ArgumentParser(description="Check the dataset, and compare it with a published version.")
    parser.add_argument("--base", help="git commit, branch or tag to compare with")
    args = parser.parse_args()
    data, old = dataset.load(), dataset.load(args.base) if args.base else Dataset()
    found = problems(data, old)
    if found:
        print(f"{len(found):,} problems:")
        print("\n".join(f"- {p}" for p in found[:SHOWN_PROBLEMS]))
        sys.exit(1)
    print(dataset.change_summary(old, data))


if __name__ == "__main__":
    main()
