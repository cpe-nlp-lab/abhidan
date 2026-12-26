import json
import re
import subprocess
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION = re.compile(r"(\d{4})\.(\d{2})\.(\d{2})(?:\.([1-9]\d*))?")
LISTED_WORDS = 40


@dataclass
class Dataset:
    entries: list[dict] = field(default_factory=list)
    volume_files: dict[str, list[dict]] = field(default_factory=dict)
    cited_works: list[dict] = field(default_factory=list)
    abbreviations: list[dict] = field(default_factory=list)
    alphabet: dict = field(default_factory=dict)
    redirects: dict = field(default_factory=dict)
    coverage: dict = field(default_factory=dict)

    @property
    def by_id(self) -> dict[str, dict]:
        return {e["id"]: e for e in self.entries}


def git(*arguments: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *arguments], capture_output=True, text=True, check=True).stdout


def load(commit: str | None = None) -> Dataset:
    if commit:
        names = git("ls-tree", "-r", "--name-only", commit, "data/").split()
        read = lambda name: git("show", f"{commit}:{name}")
    else:
        names = sorted(str(p.relative_to(ROOT)) for p in (ROOT / "data").rglob("*.json*"))
        read = lambda name: (ROOT / name).read_text()

    def rows(name: str) -> list[dict]:
        return [json.loads(line) for line in read(name).splitlines()] if name in names else []

    def content(name: str) -> dict:
        return json.loads(read(name)) if name in names else {}

    volume_files = {name: rows(name) for name in sorted(names) if name.startswith("data/entries/")}
    return Dataset(
        entries=[e for found in volume_files.values() for e in found],
        volume_files=volume_files,
        cited_works=rows("data/cited_works.jsonl"),
        abbreviations=rows("data/abbreviations.jsonl"),
        alphabet=content("data/alphabet.json"),
        redirects=content("data/redirects.json"),
        coverage=content("data/coverage.json"),
    )


def valid_version(version: str) -> str:
    match = VERSION.fullmatch(version)
    if not match:
        raise ValueError(f"{version!r} is not a version; use the date, like 2026.12.26 or 2026.12.26.1")
    date(*map(int, match.groups()[:3]))
    return version


def word_list(entries: list[dict]) -> str:
    names = "၊ ".join(e["headword"] for e in entries[:LISTED_WORDS])
    return names + (f" and {len(entries) - LISTED_WORDS:,} more" if len(entries) > LISTED_WORDS else "")


def change_summary(old: Dataset, new: Dataset) -> str:
    before, after = old.by_id, new.by_id
    renamed = [after[target] for source, target in new.redirects.items() if source in before and target in after]
    arrived = {e["id"] for e in renamed}
    groups = {
        "New words": [e for key, e in after.items() if key not in before and key not in arrived],
        "Corrected words": [e for key, e in after.items() if key in before and before[key] != e],
        "Words with a corrected spelling": renamed,
        "Removed words": [e for key, e in before.items() if key not in after and not new.redirects.get(key)],
    }
    lines = [f"**{len(after):,} words** from {sum(v['pages'] for v in new.coverage.values()):,} pages.", ""]
    lines += [f"- {title}: {len(found):,}" + (f" ({word_list(found)})" if found and before else "") for title, found in groups.items()]
    return "\n".join(lines) + "\n"
