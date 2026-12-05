# CoThinker — the workbench and term-board renderers in a real browser.
#
# The node harness in tests/test_inscribe_production_extensions.py stubs the
# DOM; this test drives the real group page over uvicorn in Chromium, because
# a browser's `children` is an HTMLCollection (no `forEach`) and a stub can
# only mimic that. Skips cleanly when playwright or its Chromium is absent.
#
# Run:
#   python3 -m pytest -q surfaces/inscribe_production/tests/test_extensions_chromium.py
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

sync_api = pytest.importorskip("playwright.sync_api")

from shared import instance as shared_instance  # noqa: E402
from shared.surface import ViewIntent  # noqa: E402
from surfaces.contract.check import _ServerThread  # noqa: E402
from surfaces.inscribe_production import app as app_module  # noqa: E402
from surfaces.inscribe_production.session_host import SessionHost  # noqa: E402

GOLDEN = REPO / "tests" / "golden" / "capture_terms" / "board_basics.expected.json"
TOKEN = "link-token-a"


class _NullBlock:
    api_version = 1

    def __init__(self, block_id):
        self.id = block_id

    def start(self, ctx, config):
        pass

    def on_event(self, ev):
        return ()

    def stop(self):
        pass


@pytest.fixture(scope="module")
def browser():
    try:
        with sync_api.sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            yield browser
            browser.close()
    except Exception as exc:  # no chromium binary installed
        pytest.skip(f"chromium unavailable: {exc}")


@pytest.fixture
def base_url(tmp_path):
    host = SessionHost(data_root=tmp_path / "data",
                       instance=shared_instance.load(REPO / "instances" / "example"),
                       tool_url="http://127.0.0.1:9", log=lambda m: None,
                       load=_NullBlock)
    group = host.start_group("group-a", TOKEN, language="en")
    puts = group.runtime.intents.put
    puts(ViewIntent(id="piece:workbench", block="demo", kind="artefact", audience="room", payload={
        "piece_summary": {"scenes": [
            {"order": 1, "phase": "p1", "title": "Opening", "has_gap": False},
            {"order": 2, "phase": "p1", "title": "Middle", "has_gap": True}]},
        "stale": {"scenes": [2]}, "pending_count": 2}))
    entries = json.loads(GOLDEN.read_text(encoding="utf-8"))["entries"]
    puts(ViewIntent(id="terms:board", block="demo", kind="choice_list", audience="room",
                    payload={"terms": entries, "selectable": False}))
    server = _ServerThread(app_module.create_app(host, stream_idle_s=0.1, stream_tick_s=0.01))
    base = server.start()
    yield base
    server.stop()


_DRAWN = """() => ({
  scenes: document.querySelectorAll('.workbench-scenes li').length,
  pending: (document.querySelector('.workbench-pending') || {}).textContent,
  terms: document.querySelectorAll('.term-board-list li').length,
  counts: (document.querySelector('.term-board-counts') || {}).textContent,
})"""


def _assert_drawn(state):
    assert state["scenes"] == 2
    assert state["pending"] == "2"
    assert state["terms"] == 3
    assert state["counts"] == "1/2/0"


def test_renderers_draw_in_chromium_and_after_a_tab_swap(browser, base_url):
    page = browser.new_context().new_page()
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.route("**/fonts/*.woff2", lambda route: route.fulfill(
        status=200, content_type="font/woff2", body=b""))
    page.goto(f"{base_url}/g/{TOKEN}/")
    page.wait_for_function("document.querySelectorAll('.term-board-list li').length > 0",
                           timeout=5000)
    _assert_drawn(page.evaluate(_DRAWN))

    # The page script replaces the panel wholesale; scripts do not re-run, so
    # only the observer can draw the swapped-in, still-empty fragment.
    page.evaluate("""async (url) => {
      const html = await (await fetch(url)).text();
      const body = new DOMParser().parseFromString(html, 'text/html').body;
      const tab = document.querySelector('#tab-buehne');
      tab.innerHTML = body.innerHTML;
    }""", f"{base_url}/g/{TOKEN}/parts/buehne")
    page.wait_for_function("document.querySelectorAll('.term-board-list li').length > 0",
                           timeout=5000)
    _assert_drawn(page.evaluate(_DRAWN))
    assert errors == []
