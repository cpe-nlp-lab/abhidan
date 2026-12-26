import copy

import pytest

import check
import dataset

PUBLISHED = dataset.load()


@pytest.fixture
def data():
    return copy.deepcopy(PUBLISHED)


def drop(data, entry):
    for rows in data.volume_files.values():
        if entry in rows:
            rows.remove(entry)
    data.entries.remove(entry)
    data.coverage[str(entry["volume"])]["words"] -= 1


def unreferenced(data):
    linked = {r["id"] for e in data.entries for r in e["cross_refs"]}
    return next(e for e in data.entries if e["id"] not in linked)


def mentions(problems, words):
    return any(words in p for p in problems)


def test_published_data_is_clean(data):
    assert check.problems(data, PUBLISHED) == []


def test_private_field_is_refused(data):
    data.entries[0]["confidence"] = 0.9
    assert mentions(check.problems(data), "confidence")


def test_email_address_is_refused(data):
    data.entries[0]["printed_text"] += " someone@example.com"
    assert mentions(check.problems(data), "does not belong in public data")


def test_shared_id_is_refused(data):
    data.entries[1]["id"] = data.entries[0]["id"]
    assert mentions(check.problems(data), "share this ID")


def test_empty_definition_is_refused(data):
    sense = data.entries[0]["forms"][0]["senses"][0]
    sense["definition"], sense["examples"] = " ", []
    assert mentions(check.problems(data), "no definition")


def test_wrong_order_is_refused(data):
    rows = next(iter(data.volume_files.values()))
    rows[0], rows[-1] = rows[-1], rows[0]
    assert mentions(check.problems(data), "comes after")


def test_lost_word_needs_a_redirect(data):
    lost = unreferenced(data)
    drop(data, lost)
    assert mentions(check.problems(data, PUBLISHED), "disappeared without a redirect")
    data.redirects[lost["id"]] = data.entries[0]["id"]
    assert check.problems(data, PUBLISHED) == []


def test_large_drop_is_refused(data):
    linked = {r["id"] for e in data.entries for r in e["cross_refs"]}
    for entry in [e for e in data.entries if e["id"] not in linked][: len(data.entries) // 20]:
        drop(data, entry)
        data.redirects[entry["id"]] = None
    assert mentions(check.problems(data, PUBLISHED), "shrank")


def test_dead_redirect_is_refused(data):
    data.redirects["w-00"] = "w-01"
    assert mentions(check.problems(data), "does not exist")


def test_summary_names_changed_words(data):
    data.entries[0]["origin"] = "ပါ"
    assert f"Corrected words: 1 ({data.entries[0]['headword']})" in dataset.change_summary(PUBLISHED, data)


@pytest.mark.parametrize("version", ["2026.12.26", "2026.12.26.1"])
def test_versions(version):
    assert dataset.valid_version(version) == version


@pytest.mark.parametrize("version", ["2026.12", "v2026.12.26", "2026.13.01", "2026.02.30", "2026.12.26.0"])
def test_wrong_versions(version):
    with pytest.raises(ValueError):
        dataset.valid_version(version)
