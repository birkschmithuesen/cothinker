# CoThinker — the curation page in headless Chromium (issue #380)
"""python3 -m pytest -q surfaces/quote_wall/tests/test_curation_chromium.py"""
from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi import FastAPI

from surfaces.contract.check import _ServerThread
from surfaces.quote_wall.curation import create_curation_router

PASSWORD = "correct horse"  # pragma: allowlist secret
STATIC = Path(__file__).resolve().parents[1] / "static"
FORBIDDEN = re.compile(
    r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(|font-family:\s*+(?!var\()"
    r"|(?<![\w.-])(?!1px\b)\d*\.?\d+(?:px|rem|em|pt|vh|vw)\b")


def literals(css: str) -> list[str]:
    return [m.group(0) for m in FORBIDDEN.finditer(re.sub(r"/\*.*?\*/", "", css, flags=re.S))]


def test_curation_css_uses_tokens_only():
    assert literals((STATIC / "curation.css").read_text(encoding="utf-8")) == []


class Store:
    def __init__(self):
        self.items = {f"quote-c-{n}": {"id": f"quote-c-{n}", "kind": "quote", "active": True,
                                       "published_at": 1765280190000 + n, "changed_at": 1765280190000 + n,
                                       "payload": {"quote": f"Quote number {n} stays.", "question_id": "q1",
                                                   "question": "Q?", "crew": "Blue Herons"}} for n in (1, 2)}

    def list_items(self):
        return sorted(self.items.values(), key=lambda i: -i["published_at"])

    def set_active(self, item_id, active):
        if item_id not in self.items:
            return None
        self.items[item_id] = {**self.items[item_id], "active": active}
        return self.items[item_id]


@pytest.fixture
def page_and_store():
    sync_api = pytest.importorskip("playwright.sync_api")
    store = Store()
    app = FastAPI()
    app.include_router(create_curation_router(list_items=store.list_items, set_active=store.set_active,
                                              password=PASSWORD))
    server = _ServerThread(app)
    base = server.start()
    with sync_api.sync_playwright() as p:
        try:
            browser = p.chromium.launch(headless=True)
        except Exception as exc:  # noqa: BLE001
            server.stop()
            pytest.skip(f"chromium unavailable: {exc}")
        page = browser.new_page()
        page.goto(f"{base}/curation/")
        yield page, store
        browser.close()
    server.stop()


def login(page, password):
    page.fill("#password", password)
    page.click("#login-button")


@pytest.mark.reaches("M-curation-login-error")
def test_a_wrong_password_shows_the_error_and_no_list(page_and_store):
    page, _ = page_and_store
    login(page, "nope")
    page.wait_for_selector("#login-error:not([hidden])")
    assert page.is_hidden("#list")


@pytest.mark.reaches("M-curation-list")
def test_the_right_password_lists_the_quotes_newest_first(page_and_store):
    page, _ = page_and_store
    login(page, PASSWORD)
    page.wait_for_selector("#list li")
    assert page.eval_on_selector_all("#list li", "els => els.map(e => e.dataset.item)") == ["quote-c-2", "quote-c-1"]


@pytest.mark.reaches("M-curation-item-deactivated")
def test_deactivating_a_row_reaches_the_server_and_marks_the_row(page_and_store):
    page, store = page_and_store
    login(page, PASSWORD)
    page.click('#list li[data-item="quote-c-1"] button')
    page.wait_for_selector('#list li[data-item="quote-c-1"][data-active="false"]', timeout=3000)  # under the 10 s auto-refresh
    assert store.items["quote-c-1"]["active"] is False


@pytest.mark.reaches("M-curation-login")
def test_the_page_opens_on_the_password_form(page_and_store):
    page, _ = page_and_store
    assert (page.is_visible("#login"), page.is_hidden("#list")) == (True, True)


@pytest.mark.reaches("M-curation-list-empty")
def test_a_logged_in_curator_sees_the_empty_text_before_any_quote(page_and_store):
    page, store = page_and_store
    store.items.clear()
    login(page, PASSWORD)
    page.wait_for_function("document.getElementById('status').textContent !== ''")
    assert page.query_selector_all("#list li") == []
