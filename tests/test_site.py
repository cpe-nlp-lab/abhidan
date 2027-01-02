import base64
import functools
import http.server
import json
import threading

import pytest
from playwright.sync_api import expect, sync_playwright

import build_site
import dataset

DESKTOP, PHONE = {"width": 1280, "height": 800}, {"width": 390, "height": 844}
DATA = dataset.load()
OLD_ID = "w-old"
ONE_PIXEL = base64.b64decode("UklGRhoAAABXRUJQVlA4TA0AAAAvAAAAEAcQERGIiP4HAA==")


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def serve(folder):
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=folder.parent))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_port}/{folder.name}/"


@pytest.fixture(scope="module")
def address(tmp_path_factory):
    folder = tmp_path_factory.mktemp("site") / "abhidan"
    build_site.build(folder, "https://example.test/abhidan")
    reference = folder / "reference.json"
    shared = json.loads(reference.read_text())
    shared["redirects"][OLD_ID] = DATA.entries[0]["id"]
    reference.write_text(json.dumps(shared))
    server, url = serve(folder)
    yield url
    server.shutdown()


@pytest.fixture(scope="module")
def address_with_pictures(tmp_path_factory):
    pictures = tmp_path_factory.mktemp("pictures")
    for entry in DATA.entries:
        (pictures / f"{entry['id']}.webp").write_bytes(ONE_PIXEL)
    (pictures / "sizes.json").write_text(json.dumps({e["id"]: [800, 1600] for e in DATA.entries}))
    folder = tmp_path_factory.mktemp("site") / "abhidan"
    build_site.build(folder, "https://example.test/abhidan", pictures)
    server, url = serve(folder)
    yield url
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


def test_footer_credits_the_source_and_links_the_license(page, address):
    for place in ("", "#groups", "#t-ပါ"):
        page.goto(f"{address}{place}")
        footer = page.locator("footer:visible")
        expect(footer).to_contain_text("မြန်မာစာအဖွဲ့")
        expect(footer.locator('a[href*="/data/LICENSE.md#"]')).to_be_visible()


def test_word_names_the_printed_book_without_the_footer(page, address):
    page.goto(f"{address}#{DATA.entries[0]['id']}")
    expect(page.locator(".entry-col")).to_contain_text("မြန်မာအဘိဓာန် အကျဉ်းချုပ် · အတွဲ")
    expect(page.locator("footer")).to_be_hidden()


@pytest.mark.parametrize("name", ["how-it-works", "progress"])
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


@pytest.mark.parametrize("name", ["how-it-works", "progress"])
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


def words_with(test):
    return [e for e in DATA.entries if test(e)]


def quotes(entry, work):
    return any(x["work"] == work for f in entry["forms"] for s in f["senses"] for x in s["examples"])


def marked(entry, tag):
    origins = [part.strip() for part in (entry["origin"] or "").split("၊")]
    labels = [label.strip() for f in entry["forms"] for s in f["senses"] for label in s["labels"]]
    return tag in origins + labels


def test_language_on_a_word_opens_all_its_words(page, address):
    words = words_with(lambda e: marked(e, "ပါ"))
    page.goto(f"{address}#{next(e for e in words if e['origin'] == 'ပါ')['id']}")
    page.locator(".origin a").click()
    expect(page.locator("h1")).to_have_text("ပါဠိ")
    expect(page.locator(".res a")).to_have_count(len(words))


def test_citation_opens_every_word_quoting_the_work(page, address):
    words = words_with(lambda e: quotes(e, "ကိုး"))
    page.goto(f"{address}#{words[0]['id']}")
    page.locator('button.cite[data-work="ကိုး"]').first.click()
    page.locator(".work a").click()
    expect(page.locator(".res a")).to_have_count(len(words))


def test_list_search_stays_inside_the_list_and_survives_going_back(page, address):
    words = words_with(lambda e: marked(e, "ပါ"))
    page.goto(f"{address}#groups")
    page.locator(".glist a", has_text="ပါဠိ").first.click()
    expect(page.locator("h1")).to_have_text("ပါဠိ")
    page.fill("#lq", "ခေတ်")
    found = page.locator(".res a").count()
    assert 0 < found < len(words)
    page.locator(".res a").first.click()
    expect(page.locator(".entry h1")).to_be_visible()
    page.go_back()
    expect(page.locator("#lq")).to_have_value("ခေတ်")
    expect(page.locator(".res a")).to_have_count(found)


def test_going_back_returns_to_the_same_place_in_a_list(page, address):
    page.goto(f"{address}#t-ပါ")
    page.locator(".res a").nth(40).scroll_into_view_if_needed()
    before = page.evaluate("scrollY")
    assert before > 0
    page.locator(".res a").nth(40).click()
    expect(page.locator(".entry h1")).to_be_visible()
    page.go_back()
    expect(page.locator("#lq")).to_be_visible()
    page.wait_for_function("y => Math.abs(scrollY - y) < 5", arg=before)


def test_list_search_survives_leaving_through_the_header(page, address):
    page.goto(f"{address}#t-ပါ")
    page.fill("#lq", "ခေတ်")
    page.locator("#nav-browse").click()
    expect(page.locator("#lq")).to_have_count(0)
    page.go_back()
    expect(page.locator("#lq")).to_have_value("ခေတ်")
    page.locator(".clear").click()
    page.locator("#nav-browse").click()
    expect(page.locator("#lq")).to_have_count(0)
    page.go_back()
    expect(page.locator("#lq")).to_have_value("")


def test_enter_in_an_empty_list_search_stays_on_the_list(page, address):
    page.goto(f"{address}#t-ပါ")
    page.locator("#lq").press("Enter")
    page.wait_for_timeout(200)
    expect(page.locator("h1")).to_have_text("ပါဠိ")


def test_arrow_keys_show_the_chosen_book(page, address):
    page.goto(f"{address}#groups")
    page.locator("#lq").press("ArrowDown")
    page.locator("#lq").press("ArrowDown")
    chosen = page.locator("#results .glist a").nth(1)
    assert chosen.evaluate("a => getComputedStyle(a).backgroundColor") != "rgba(0, 0, 0, 0)"
    target = chosen.get_attribute("href")
    page.locator("#lq").press("Enter")
    page.wait_for_function("h => decodeURIComponent(location.hash) === decodeURIComponent(h)", arg=target)


def test_word_from_a_list_ignores_an_old_home_search(page, address):
    page.goto(address)
    page.fill("#q", "ခါး")
    page.locator("#nav-groups").click()
    page.locator(".glist a", has_text="ပါဠိ").first.click()
    page.locator(".res a").nth(3).click()
    expect(page.locator(".entry h1")).to_be_visible()
    expect(page.locator("#pq")).to_have_value("")


def test_groups_page_finds_a_work_by_title(page, address):
    page.goto(f"{address}#groups")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.fill("#lq", "ကိုးခဏ်း")
    page.locator("#results .glist a").first.click()
    expect(page.locator("h1")).to_have_text("ကိုးခဏ်းပျို့")


def test_unknown_group_shows_the_groups_page(page, address):
    page.goto(f"{address}#t-nothing")
    expect(page.locator("h1")).to_have_text("အမျိုးအစား")


def test_top_bar_fits_on_one_line(page, address):
    page.set_viewport_size({"width": min(page.viewport_size["width"], 320), "height": 740})
    page.goto(address)
    boxes = [item.bounding_box() for item in page.locator(".top > *:visible").all()]
    assert all(left["x"] + left["width"] <= right["x"] + 1 for left, right in zip(boxes, boxes[1:]))
    assert max(box["height"] for box in boxes) < 56
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def test_printed_page_sits_at_the_bottom_of_a_short_word(page, address):
    word = min(DATA.entries, key=lambda e: len(e["printed_text"]))
    page.goto(f"{address}#{word['id']}")
    place, entry = page.locator(".place").bounding_box(), page.locator(".entry").bounding_box()
    assert place["y"] - (entry["y"] + entry["height"]) > 100
    assert place["y"] + place["height"] <= page.viewport_size["height"]
    assert page.evaluate("document.documentElement.scrollHeight <= innerHeight + 1")


def test_printed_page_opens_and_closes_the_picture_of_the_word(page, address_with_pictures):
    word = DATA.entries[0]
    asked = []
    page.on("request", lambda r: asked.append(r.url) if "/words/" in r.url else None)
    page.goto(f"{address_with_pictures}#{word['id']}")
    place = page.locator("button.place")
    expect(place).to_have_attribute("aria-expanded", "false")
    assert asked == []
    place.click()
    expect(page.locator(".scan img")).to_be_in_viewport()
    expect(page.locator(".scan figcaption")).to_have_text("မူရင်း")
    expect(place).to_have_attribute("aria-expanded", "true")
    assert page.wait_for_function("document.querySelector('.scan img').naturalWidth > 0")
    line, bar = place.bounding_box(), page.locator(".pn-top").bounding_box()
    assert line["y"] + line["height"] <= page.viewport_size["height"]
    assert bar["y"] < line["y"] or line["y"] + line["height"] <= bar["y"]
    assert len(asked) == 1
    place.click()
    expect(page.locator(".scan")).to_have_count(0)
    expect(place).to_have_attribute("aria-expanded", "false")


def test_site_without_pictures_keeps_the_printed_page_as_plain_text(page, address):
    page.goto(f"{address}#{DATA.entries[0]['id']}")
    expect(page.locator("p.place")).to_be_visible()
    expect(page.locator("button.place")).to_have_count(0)


def test_normal_build_holds_no_scans(tmp_path):
    build_site.build(tmp_path / "site", "")
    assert not (tmp_path / "site" / "words").exists()
    assert '"pic"' not in (tmp_path / "site" / "entries.json").read_text()
