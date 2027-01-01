import functools
import http.server
import json
import re
import threading

import pytest
from playwright.sync_api import expect, sync_playwright

import build_site
import dataset

DESKTOP, PHONE = {"width": 1280, "height": 800}, {"width": 390, "height": 844}
DATA = dataset.load()
OLD_ID = "w-old"


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


@pytest.fixture(scope="module")
def address(tmp_path_factory):
    folder = tmp_path_factory.mktemp("site") / "abhidan"
    build_site.build(folder, "https://example.test/abhidan")
    reference = folder / "reference.json"
    shared = json.loads(reference.read_text())
    shared["redirects"][OLD_ID] = DATA.entries[0]["id"]
    reference.write_text(json.dumps(shared))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=folder.parent))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/abhidan/"
    server.shutdown()


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as playwright:
        running = playwright.chromium.launch()
        yield running
        running.close()


@pytest.fixture(params=[DESKTOP, PHONE], ids=["desktop", "phone"])
def page(request, browser):
    opened = browser.new_page(viewport=request.param)
    failures = []
    opened.on("pageerror", lambda error: failures.append(str(error)))
    opened.on("requestfailed", lambda r: failures.append(r.url))
    opened.on("response", lambda r: failures.append(f"{r.status} {r.url}") if r.status >= 400 else None)
    opened.on("request", lambda r: failures.append(f"outside request {r.url}") if "127.0.0.1" not in r.url else None)
    yield opened
    opened.close()
    assert failures == []


def test_search_opens_a_word(page, address):
    word = next(e for e in DATA.entries if e["homograph"] is None and len(e["headword"]) > 6)
    page.goto(address)
    page.fill("#q", word["headword"])
    page.locator(".res a").first.click()
    expect(page.locator(".entry h1")).to_have_text(word["headword"])
    expect(page.locator(".entry .def").first).to_be_visible()


def test_meaning_search_finds_words(page, address):
    page.goto(address)
    page.fill("#q", "သစ်ပင်")
    expect(page.locator(".res a").first).to_be_visible()


def test_letter_list_and_next_word(page, address):
    first, second = DATA.entries[:2]
    page.goto(f"{address}#{first['id']}")
    page.locator('a[rel="next"]:visible').first.click()
    expect(page.locator(".entry h1")).to_contain_text(second["headword"])


def test_citation_shows_the_work(page, address):
    word = next(e for e in DATA.entries for f in e["forms"] for s in f["senses"] for x in s["examples"] if x["work"])
    page.goto(f"{address}#{word['id']}")
    page.locator("button.cite").first.click()
    expect(page.locator(".work b").first).to_be_visible()


def test_old_link_leads_to_the_corrected_word(page, address):
    page.goto(f"{address}#{OLD_ID}")
    expect(page.locator(".entry h1")).to_contain_text(DATA.entries[0]["headword"])
    assert page.url.endswith(DATA.entries[0]["id"])


def test_own_fonts_are_used(page, address):
    page.goto(address)
    expect(page.locator(".alpha a").first).to_be_visible()
    loaded = page.evaluate("document.fonts.ready.then(() => [...document.fonts].filter(f => f.status === 'loaded').map(f => f.family))")
    assert any("Serif" in family for family in loaded) and any("Sans" in family for family in loaded)


def test_every_page_credits_the_source(page, address):
    for place in ("", "#l-0", f"#{DATA.entries[0]['id']}"):
        page.goto(f"{address}{place}")
        credit = page.locator(".credit:visible")
        expect(credit).to_have_count(1)
        expect(credit).to_contain_text("မြန်မာစာအဖွဲ့")
        expect(credit.locator("a")).to_have_attribute("href", re.compile(r"/data/LICENSE\.md#"))


@pytest.mark.parametrize("name", ["how-it-works", "progress", "about"])
def test_project_page_opens_from_the_footer(page, address, name):
    page.goto(address)
    page.locator(f'footer a[href="{name}/"]').click()
    expect(page.locator("h1")).to_be_visible()
    assert page.url == f"{address}{name}/"
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator('a[href="../"]').click()
    expect(page.locator("#q")).to_be_visible()


def test_progress_shares_cover_every_entry(page, address):
    page.goto(f"{address}progress/")
    shares = [float(text.rstrip("%")) for text in page.locator(".key b").all_text_contents()]
    assert sum(shares) == pytest.approx(100, abs=0.2)
    assert page.locator("#g i").count() == 100


@pytest.mark.parametrize("name", ["how-it-works", "progress", "about"])
def test_project_page_keeps_the_chosen_theme(page, address, name):
    page.emulate_media(color_scheme="light")
    page.goto(address)
    page.locator("#theme").click()
    page.goto(f"{address}{name}/")
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    page.locator("#theme").click()
    expect(page.locator("html")).to_have_attribute("data-theme", "light")
    page.reload()
    expect(page.locator("html")).to_have_attribute("data-theme", "light")


def test_home_page_has_one_main_heading(page, address):
    page.goto(address)
    expect(page.locator("h1")).to_have_text("မြန်မာအဘိဓာန်")
