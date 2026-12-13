"""Level 3 (ADR 0022) of issue #314: two headless browsers on two screen
names, one order each, a screenshot of each.

Real: the contract app with its content route, the actions spool and
reader, the block host with the real `screens` block, the call lane, the
real page in two separate Chromium instances (separate browsers, separate
cookies, different viewports). Fake: the agent, which answers with a fixed
text per order (`tests/screens_harness.py`).

Screenshots go to `$COTHINKER_SCREENSHOT_DIR` when set, else to the test's
temp folder.

    python3 -m pytest -q surfaces/screens/tests/test_screens_browsers.py
"""
from __future__ import annotations

import http.server
import os
import threading
import time
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

from surfaces.contract.check import _ServerThread, _StaticServerThread
from surfaces.contract.__main__ import build_live_app
from tests.screens_harness import Session, fence

SURFACE_DIR = Path(__file__).resolve().parents[1]
SETTLE_S = 10.0

BIG_TEXT = """<!doctype html><title>Big sentence</title>
<style>html,body{margin:0;height:100%;display:flex;align-items:center;justify-content:center;
background:#102a43;color:#fff;font:700 9vw/1.1 sans-serif;text-align:center}</style>
<body><p>Friday we ship.</p></body>"""

DIAGRAM = """<!doctype html><title>Flow</title>
<style>html,body{margin:0;height:100%;background:#fff;font:600 4vw sans-serif}svg{width:100%;height:100%}</style>
<svg viewBox="0 0 400 600" xmlns="http://www.w3.org/2000/svg">
<rect x="100" y="40" width="200" height="80" rx="12" fill="#2f6f4f"/>
<text x="200" y="90" fill="#fff" text-anchor="middle" font-size="28">Listen</text>
<path d="M200 120v100" stroke="#333" stroke-width="6"/>
<rect x="100" y="220" width="200" height="80" rx="12" fill="#a8541f"/>
<text x="200" y="270" fill="#fff" text-anchor="middle" font-size="28">Decide</text>
<path d="M200 300v100" stroke="#333" stroke-width="6"/>
<rect x="100" y="400" width="200" height="80" rx="12" fill="#1f4f8f"/>
<text x="200" y="450" fill="#fff" text-anchor="middle" font-size="28">Show</text></svg>"""

# Everything an agent page could try; it reports through postMessage to its
# parent (the one channel the sandbox leaves open).
PROBE = """<!doctype html><title>probe</title><body><script>
const r = {violations: []};
document.addEventListener("securitypolicyviolation", e => r.violations.push(e.violatedDirective));
try { r.cookie = "read:" + document.cookie; } catch (e) { r.cookie = "blocked:" + e.name; }
try { r.parent = "read:" + parent.document.title; } catch (e) { r.parent = "blocked:" + e.name; }
try { r.storage = "read:" + localStorage.length; } catch (e) { r.storage = "blocked:" + e.name; }
const img = new Image(); img.src = "http://127.0.0.1:9/pixel.png";
fetch("/snapshot").then(() => { r.fetch = "reached"; }).catch(() => { r.fetch = "blocked"; })
  .finally(() => setTimeout(() => parent.postMessage(r, "*"), 300));
</script></body>"""


@pytest.fixture
def running(tmp_path):
    session = Session(tmp_path)
    stop = threading.Event()

    def pump():
        while not stop.is_set():
            session.reader.poll()
            time.sleep(0.15)

    thread = threading.Thread(target=pump, daemon=True)
    thread.start()
    api = _ServerThread(session.app(cors_origins=["*"]))
    static = _StaticServerThread(SURFACE_DIR)
    api_base, static_base = api.start(), static.start()
    yield session, f"{static_base}/index.html?api={api_base}/&name="
    stop.set()
    thread.join(timeout=2)
    api.stop()
    static.stop()


def _open(playwright, url, width, height):
    browser = playwright.chromium.launch(headless=True)
    context = browser.new_context(viewport={"width": width, "height": height})
    page = context.new_page()
    page.route("**/fonts/*.woff2", lambda r: r.fulfill(status=200, content_type="font/woff2", body=b""))
    page.console_log = []
    page.on("console", lambda m: page.console_log.append(f"{m.type}: {m.text}"))
    page.on("pageerror", lambda e: page.console_log.append(f"pageerror: {e}"))
    page.goto(url)
    return browser, page


def _wait_connected(session, names):
    deadline = time.monotonic() + SETTLE_S
    while time.monotonic() < deadline:
        if {s["name"] for s in session.blocks.get("screens").connected()} >= set(names):
            return
        time.sleep(0.1)
    raise AssertionError(f"screens not connected: {session.blocks.get('screens').connected()}")


def _content_text(page):
    """The text the agent's page shows; None while the screen shows none."""
    if page.get_attribute("#content", "src") is None:
        return None
    try:
        return page.frame_locator("#content").locator("body").inner_text(timeout=1000)
    except Exception:       # noqa: BLE001 -- still loading
        return ""


def _wait_text(page, expected, session=None):
    deadline = time.monotonic() + SETTLE_S
    while time.monotonic() < deadline:
        if expected in (_content_text(page) or ""):
            return
        time.sleep(0.1)
    raise AssertionError(
        f"{expected!r} not shown; got {_content_text(page)!r}; frames "
        f"{[f.url for f in page.frames]}; console {page.console_log}; "
        f"dom {page.evaluate('document.body.innerHTML')[:600]}; "
        f"shown {session.blocks.get('screens')._shown if session else None}; "
        f"logs {session.logs[-8:] if session else None}")


def test_two_browsers_two_screens_one_order_each(running, tmp_path):
    session, url = running
    shots = Path(os.environ.get("COTHINKER_SCREENSHOT_DIR") or tmp_path / "shots")
    shots.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        left_browser, left = _open(pw, url + "1", 1920, 1080)
        right_browser, right = _open(pw, url + "2", 1080, 1920)
        try:
            _wait_connected(session, ["1", "2"])
            lines = session.blocks.get("screens").screen_lines()
            assert lines == [
                "screen 1: 1920x1080 landscape, showing nothing",
                "screen 2: 1080x1920 portrait, showing nothing"]

            session.order("Left wall is yours.\n" + fence("1", BIG_TEXT))
            _wait_text(left, "Friday we ship.", session)
            assert _content_text(right) is None          # the other screen did not move
            left.screenshot(path=str(shots / "1.png"))
            (shots / "1.html").write_text(BIG_TEXT, encoding="utf-8")  # the picture's source

            session.order("Portrait wall.\n" + fence("2", DIAGRAM))
            _wait_text(right, "Listen")
            assert "Friday we ship." in _content_text(left)    # untouched by the second order
            right.screenshot(path=str(shots / "2.png"))
            (shots / "2.html").write_text(DIAGRAM, encoding="utf-8")
        finally:
            left_browser.close()
            right_browser.close()
    assert session.blocks.get("screens")._shown["1"]["revision"] == 1
    assert session.blocks.get("screens")._shown["2"]["revision"] == 1
    assert (shots / "1.png").stat().st_size > 1000
    assert (shots / "2.png").stat().st_size > 1000


def test_all_reaches_both_browsers_with_one_start_time(running):
    session, url = running
    with sync_playwright() as pw:
        left_browser, left = _open(pw, url + "1", 1280, 720)
        right_browser, right = _open(pw, url + "2", 720, 1280)
        try:
            _wait_connected(session, ["1", "2"])
            session.order(fence("all", BIG_TEXT))
            _wait_text(left, "Friday we ship.", session)
            _wait_text(right, "Friday we ship.")
            starts = {p.get_attribute("#content", "src").split("#start=")[1]
                      for p in (left, right)}
            assert len(starts) == 1, starts
        finally:
            left_browser.close()
            right_browser.close()


def test_agent_html_cannot_read_cookies_the_parent_the_api_or_call_out(running):
    session, url = running
    with sync_playwright() as pw:
        browser, page = _open(pw, url + "3", 1024, 768)
        try:
            page.evaluate("""() => { window.__probe = null;
              window.addEventListener('message', e => { window.__probe = e.data; }); }""")
            _wait_connected(session, ["3"])
            session.order(fence("3", PROBE))
            deadline = time.monotonic() + SETTLE_S
            probe = None
            while time.monotonic() < deadline and probe is None:
                probe = page.evaluate("() => window.__probe")
                time.sleep(0.1)
        finally:
            browser.close()
    assert probe is not None, "the probe page never reported"
    assert probe["cookie"].startswith("blocked:"), probe
    assert probe["parent"].startswith("blocked:"), probe
    assert probe["storage"].startswith("blocked:"), probe
    assert probe["fetch"] == "blocked", probe
    assert "connect-src" in probe["violations"], probe
    assert "img-src" in probe["violations"], probe


class _Outside:
    """A local HTTP server standing in for 'the outside world'; records paths."""

    def __init__(self):
        seen = self.seen = []

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                seen.append(self.path)
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.end_headers()
                self.wfile.write(b"<p>EXTERNAL</p>")

            def log_message(self, *args):
                pass

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


NAV_PROBES = {
    "script": "<script>location.href='http://127.0.0.1:{port}/loc?d=secret'</script><p>stays</p>",
    "meta-refresh": "<meta http-equiv=refresh content='0;url=http://127.0.0.1:{port}/meta'><p>stays</p>",
}


@pytest.mark.parametrize("probe", sorted(NAV_PROBES))
def test_agent_html_cannot_navigate_out_of_the_sandbox(running, probe):
    """F1: the frame may not navigate itself to a foreign URL (data leaves in
    the query string)."""
    session, url = running
    outside = _Outside()
    try:
        with sync_playwright() as pw:
            browser, page = _open(pw, url + "3", 1024, 768)
            try:
                _wait_connected(session, ["3"])
                session.order(fence("3", NAV_PROBES[probe].format(port=outside.port)))
                page.wait_for_selector("#content[src]", state="attached", timeout=SETTLE_S * 1000)
                time.sleep(2.5)                      # a navigation would have happened by now
                assert "EXTERNAL" not in (_content_text(page) or "")
            finally:
                browser.close()
    finally:
        outside.close()
    assert outside.seen == [], f"the sandboxed frame reached the outside: {outside.seen}"


@pytest.mark.parametrize("a_orders", [3, 1])
def test_a_session_switch_replaces_content_even_with_a_lower_revision(tmp_path, a_orders):
    """F2/G1: revisions count per session. Session A reached revision 3 (or 1);
    after the pointer moves to session B, B's revision 1 must replace A's
    content, also when both revisions are equal (A=1/B=1: the content URL
    would be byte-identical and no navigation would happen).

    Mutant (G1): drop the per-session `&s=` from the content URL in app.js
    `show()` -> the a_orders=1 case is red (empty wall).

    F2c: the old `if (!sameSession && shownSession !== null)
    frame.removeAttribute("src");` was removed, not pinned: it cleared and
    re-set `src` in one task, which is unobservable (and the page learns of a
    switch only when B plays, so "A cleared before B plays" cannot hold).
    The observable guarantee is the one asserted here: B replaces A.
    """
    spool = tmp_path / "spool"
    a = Session(tmp_path / "a", name="2026-12-05-a", spool_dir=spool)
    b = Session(tmp_path / "b", name="2026-12-05-b", spool_dir=spool)
    pointer = tmp_path / "pointer"
    pointer.write_text(str(a.session_dir), encoding="utf-8")
    stop = threading.Event()

    def pump():
        while not stop.is_set():
            a.reader.poll()
            b.reader.poll()
            time.sleep(0.15)

    thread = threading.Thread(target=pump, daemon=True)
    thread.start()
    api = _ServerThread(build_live_app(session_pointer=pointer, cors_origins=["*"],
                                       spool_dir=spool))
    static = _StaticServerThread(SURFACE_DIR)
    api_base, static_base = api.start(), static.start()
    try:
        with sync_playwright() as pw:
            browser, page = _open(pw, f"{static_base}/index.html?api={api_base}/&name=3",
                                  1024, 768)
            try:
                _wait_connected(a, ["3"])
                for n in range(1, a_orders + 1):
                    a.order(fence("3", f"<p>A rev {n}</p>"))
                    _wait_text(page, f"A rev {n}")
                pointer.write_text(str(b.session_dir), encoding="utf-8")
                time.sleep(1.0)                      # the player follows the pointer
                page.set_viewport_size({"width": 1000, "height": 700})   # re-registers
                _wait_connected(b, ["3"])
                b.order(fence("3", "<p>B rev 1</p>"))
                _wait_text(page, "B rev 1")
            finally:
                browser.close()
    finally:
        stop.set()
        thread.join(timeout=2)
        api.stop()
        static.stop()


def _restart_contract(session, api, while_down=lambda: None):
    """Stops the contract app and starts a fresh one on the same port: what a
    stack restart does to an open page. `while_down` runs in between."""
    port = int(api.url.rsplit(":", 1)[1])
    api._server.force_exit = True       # a killed process: open streams drop at once
    api.stop()
    while_down()
    import uvicorn
    config = uvicorn.Config(session.app(cors_origins=["*"]), host="127.0.0.1",
                            port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 5
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.01)
    assert server.started, "the restarted contract did not come up"
    return server, thread


def test_a_screen_reconnects_after_a_contract_restart_and_then_shows_an_order(
        tmp_path):
    """ADR 0037 rule 4: no page reload. The block forgets the screen while the
    contract is down (as after the connection timeout); the open page has to
    register again on its own, quicker than its 15 s heartbeat, and then show
    an order."""
    session = Session(tmp_path)
    stop = threading.Event()

    def pump():
        while not stop.is_set():
            session.reader.poll()
            time.sleep(0.15)

    pump_thread = threading.Thread(target=pump, daemon=True)
    pump_thread.start()
    api = _ServerThread(session.app(cors_origins=["*"]))
    api.url = api.start()
    static = _StaticServerThread(SURFACE_DIR)
    url = f"{static.start()}/index.html?api={api.url}/&name=1"
    restarted = None
    try:
        with sync_playwright() as pw:
            browser, page = _open(pw, url, 1280, 720)
            try:
                _wait_connected(session, ["1"])
                session.order(fence("1", BIG_TEXT))
                _wait_text(page, "Friday we ship.", session)
                # Take the heartbeat out of the picture: only a re-register on
                # reconnect may bring the screen back within the wait below.
                page.evaluate("""() => { for (let i = 1; i < 10000; i++) clearInterval(i); }""")

                def forget():       # the gap outlasted the connection timeout
                    with session.blocks.get("screens")._lock:
                        session.blocks.get("screens")._seen.clear()

                restarted = _restart_contract(session, api, while_down=forget)
                assert session.blocks.get("screens").connected() == []
                _wait_connected(session, ["1"])         # on its own; no goto, no reload

                session.order(fence("1", DIAGRAM))
                _wait_text(page, "Listen", session)
            finally:
                browser.close()
    finally:
        stop.set()
        pump_thread.join(timeout=2)
        if restarted:
            restarted[0].should_exit = True
            restarted[1].join(timeout=5)
        static.stop()
