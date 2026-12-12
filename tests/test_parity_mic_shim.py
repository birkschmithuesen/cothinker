# tests/test_parity_mic_shim.py
"""Mic shim modes in a real Chromium page (skips without Playwright/Chromium)."""
import http.server
import threading
from pathlib import Path

import pytest

SHIM = Path(__file__).resolve().parents[1] / "tools" / "parity" / "fakes" / "mic_shim.js"
ARGS = ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"]
OPEN = """async () => { try { const s = await navigator.mediaDevices.getUserMedia({audio: true});
  window.__ac = new AudioContext(); return "ok:" + s.getAudioTracks().length; }
  catch (e) { return "err:" + e.name; } }"""


@pytest.fixture(scope="module")
def page():
    pw_api = pytest.importorskip("playwright.sync_api")
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), http.server.SimpleHTTPRequestHandler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        pw = pw_api.sync_playwright().start()
        browser = pw.chromium.launch(args=ARGS)
    except Exception as exc:  # noqa: BLE001
        srv.shutdown()
        pytest.skip(f"chromium unavailable: {exc}")
    ctx = browser.new_context()
    ctx.add_init_script(path=str(SHIM))
    pg = ctx.new_page()
    pg.goto(f"http://127.0.0.1:{srv.server_address[1]}/")
    yield pg
    browser.close()
    pw.stop()
    srv.shutdown()


def test_allowed_opens(page):
    page.evaluate("m => window.__parityMic(m)", "allowed")
    assert page.evaluate(OPEN) == "ok:1"


def test_blocked_rejects_not_allowed(page):
    page.evaluate("m => window.__parityMic(m)", "blocked")
    assert page.evaluate(OPEN) == "err:NotAllowedError"


def test_busy_rejects_not_readable(page):
    page.evaluate("m => window.__parityMic(m)", "busy")
    assert page.evaluate(OPEN) == "err:NotReadableError"


def test_hang_never_settles(page):
    page.evaluate("m => window.__parityMic(m)", "hang")
    got = page.evaluate("""async () => Promise.race([navigator.mediaDevices.getUserMedia({audio: true})
        .then(() => "settled", () => "settled"), new Promise(r => setTimeout(() => r("pending"), 300))])""")
    assert got == "pending"


def test_suspended_stops_tracks_and_contexts(page):
    page.evaluate("m => window.__parityMic(m)", "allowed")
    assert page.evaluate(OPEN) == "ok:1"
    page.evaluate("m => window.__parityMic(m)", "suspended")
    page.wait_for_timeout(100)
    st = page.evaluate("() => window.__parityMicState()")
    assert st["liveTracks"] == 0 and "suspended" in st["contexts"] and st["mode"] == "allowed"


def test_resume_allows_again(page):
    page.evaluate("m => window.__parityMic(m)", "resume")
    assert page.evaluate(OPEN) == "ok:1"
