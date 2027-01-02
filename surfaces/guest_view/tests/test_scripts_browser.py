# CoThinker — browser tests for the guest view scripts (issue #381)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The carousel and the pan/zoom script, driven in a real browser against the
router served by uvicorn. Skipped when playwright or chromium is absent."""
from __future__ import annotations

import socket
import threading
import time
from pathlib import Path

import pytest
import uvicorn
from fastapi import FastAPI

from plugins.release.logic import build_release
from shared.surface import ViewIntent
from surfaces.guest_view.app import create_router

sync_api = pytest.importorskip("playwright.sync_api")

REPO = Path(__file__).resolve().parents[3]
EXAMPLE = REPO / "instances" / "example-workshop"
PHASES = ["0", "0b", "1", "1b", "2", "3", "4", "5", "6", "7", "8", "9"]
PROLOGUE = {"narration": "A line.", "lines": [{"role": "A", "text": "t", "verbatim": []}], "ending": ""}
GRAPH = {"words": [{"word": "Lantern", "mentions": 3, "persons": ["P1"]},
                   {"word": "Bell", "mentions": 1, "persons": ["P2"]}],
         "themes": {"themes": [{"name": "Light", "term_ids": ["Lantern", "Bell"]}]}}


def _intents():
    out = []
    for nn in ("01", "02", "03"):
        rec = build_release(version=1, quote=None, prologue=PROLOGUE, table=nn, at_ms=1, graph=GRAPH,
                            poster={"artefact": "p.png", "title": f"Title {nn}", "w": 1, "h": 1, "version": 1})
        out.append(ViewIntent(id=f"release:{nn}", block="release", kind="artefact", audience="room",
                              payload={"target": "guest-view", "released": rec}))
    out.append(ViewIntent(id="phase:bar", block="phase", kind="status", audience="room",
                          payload={"current": "8", "phases": [{"id": p, "titles": {}} for p in PHASES]}))
    return out


@pytest.fixture(scope="module")
def base_url():
    items = _intents()
    app = FastAPI()
    app.include_router(create_router(lambda: items, instance_root=EXAMPLE, poster_source=lambda nn: None))
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=5)


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception as exc:  # browser binary not installed
            pytest.skip(f"no chromium: {exc}")
        yield b
        b.close()


@pytest.fixture
def page_at(browser, base_url):
    pages = []

    def open_page(path, width):
        page = browser.new_page(viewport={"width": width, "height": 844})
        pages.append(page)
        page.goto(base_url + path, wait_until="networkidle")
        return page

    yield open_page
    for page in pages:
        page.close()


def test_next_arrow_moves_the_current_dot(page_at):
    page = page_at("/results/", 390)
    page.click(".rg-next")
    page.wait_for_timeout(600)
    assert page.eval_on_selector_all(".rg-dot", "ds => ds.map(d => d.getAttribute('aria-current'))") == [
        "false", "true", "false"]


def test_prev_arrow_is_disabled_on_the_first_slide(page_at):
    assert page_at("/results/", 390).is_disabled(".rg-prev")


def test_arrow_key_moves_the_carousel(page_at):
    page = page_at("/results/", 1440)
    page.keyboard.press("ArrowRight")
    page.wait_for_timeout(600)
    assert page.get_attribute(".rg-dot[data-i='1']", "aria-current") == "true"


def test_hash_starts_on_its_slide(page_at):
    page = page_at("/results/#t-03", 390)
    assert page.get_attribute(".rg-dot[data-i='2']", "aria-current") == "true"


def test_double_tap_resets_the_map(page_at):
    page = page_at("/results/tisch/01/graph/", 390)
    def numbers(v):  # data-view is written by Python ("280.0"), viewBox by the script ("280")
        return [float(x) for x in v.split()]

    home = numbers(page.get_attribute("#tg-svg", "data-view"))
    page.hover("#tg-svg")
    page.mouse.wheel(0, -400)
    page.wait_for_timeout(200)
    assert numbers(page.get_attribute("#tg-svg", "viewBox")) != home
    page.dblclick("#tg-svg")
    assert numbers(page.get_attribute("#tg-svg", "viewBox")) == home
