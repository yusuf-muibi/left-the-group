"""The built online demo, used the way a visitor would, in a real browser.

    python scripts/build_site.py
    pytest tests/browser

Set BROWSER_CHANNEL=msedge or chrome to use a browser that is already installed.
"""

import functools
import http.server
import os
import threading
from pathlib import Path
from typing import ClassVar

import pytest
from playwright.sync_api import expect, sync_playwright

SITE = Path(__file__).resolve().parents[2] / "site"


class Quiet(http.server.SimpleHTTPRequestHandler):
    extensions_map: ClassVar = {**http.server.SimpleHTTPRequestHandler.extensions_map,
                      ".js": "text/javascript", ".mjs": "text/javascript",
                      ".wasm": "application/wasm"}

    served: ClassVar = []

    def log_message(self, *args):
        self.served.append(self.path)


@pytest.fixture(scope="module")
def address():
    server = http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(Quiet, directory=SITE))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/"
    server.shutdown()


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        browser = p.chromium.launch(channel=os.environ.get("BROWSER_CHANNEL"))
        yield browser
        browser.close()


@pytest.fixture
def page(browser, address):
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    problems, elsewhere = [], []
    Quiet.served.clear()
    page.on("pageerror", lambda e: problems.append(str(e)))
    page.on("console", lambda m: problems.append(m.text) if m.type == "error" else None)
    page.on("request", lambda r: elsewhere.append(r.url) if not r.url.startswith(
        (address, "data:", "blob:")) else None)
    page.goto(address, wait_until="load")
    yield page
    page.close()
    assert not problems, problems
    code = [path for path in Quiet.served if path.endswith((".js", ".css", "app.zip"))]
    assert not code, "These would mix two releases"
    big = [path for path in Quiet.served if path.endswith(".wasm")]
    assert len(big) == 1, "Python must be downloaded, and only once"
    assert not elsewhere, "The page must talk to nobody else"


def open_demo(page):
    page.get_by_role("button", name="Open the demo").click()
    expect(page.locator("#tally-go")).to_be_visible(timeout=30_000)
    expect(page.locator(".lane.unsure li button").first).to_be_visible()


def ids(page, lane):
    return page.locator(f".lane.{lane} li:not(.none)").count()


def test_from_the_first_look_to_the_last_goodbye(page):
    open_demo(page)

    # Keep three movie channels, and it offers to keep the rest
    page.locator("#search").fill("movies")
    kept = ids(page, "stay")
    for more in range(1, 4):
        page.locator('.lane li:visible .move[data-move="stay"]').first.click()
        expect(page.locator(".lane.stay li:not(.none)")).to_have_count(kept + more)
    offer = page.locator("#habits .habit")
    expect(offer).to_contain_text("movies")
    offer.locator(".move").click()
    expect(offer).to_have_count(0)
    page.locator("#search").fill("")

    # The keyboard moves a chat too
    before = ids(page, "stay")
    page.locator(".lane.leave li button").first.focus()
    page.keyboard.press("k")
    expect(page.locator(".lane.stay li:not(.none)")).to_have_count(before + 1)

    # Nothing goes without the typed word
    page.locator("#open-leave").click()
    dialog = page.locator("#confirm")
    dialog.get_by_label("Type LEAVE").fill("leave")
    dialog.get_by_role("button", name="Leave them").click()
    expect(dialog.get_by_role("alert")).not_to_be_empty()
    dialog.get_by_label("Type LEAVE").fill("LEAVE")
    dialog.get_by_role("button", name="Leave them").click()

    expect(page.locator("#done-say")).to_contain_text("Telegram confirms it", timeout=60_000)
    page.get_by_role("button", name="Log out", exact=True).last.click()
    page.get_by_role("button", name="Log out and erase everything").click()
    expect(page.get_by_role("button", name="Open the demo")).to_be_visible()
    expect(page.locator("#traces")).to_be_hidden()


@pytest.mark.parametrize("width", [320, 375, 768, 1440, 2200])
def test_nothing_spills_off_the_side(page, width):
    page.set_viewport_size({"width": width, "height": 800})
    open_demo(page)
    assert page.evaluate("document.documentElement.scrollWidth - innerWidth") <= 0
