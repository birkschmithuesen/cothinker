"""The recorder page driven in chromium with a stubbed microphone and recorder.
Skipped when playwright or chromium is absent."""
import socket
import threading
import time

import pytest
import uvicorn
from fastapi import FastAPI

from surfaces.feedback_recorder.app import create_router

sync_api = pytest.importorskip("playwright.sync_api")

STUB = """
navigator.mediaDevices.getUserMedia = async () => ({getTracks: () => [{stop() {}}]});
window.MediaRecorder = class {
  static isTypeSupported() { return true; }
  constructor() { this.state = 'inactive'; this.mimeType = 'audio/webm'; }
  start() { this.state = 'recording'; }
  stop() { this.state = 'inactive'; this.ondataavailable({data: new Blob(['x'])}); this.onstop(); }
};
"""


@pytest.fixture(scope="module")
def base_url(tmp_path_factory):
    app = FastAPI()
    app.include_router(create_router(tmp_path_factory.mktemp("run"), token="room"))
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
        except Exception as exc:
            pytest.skip(f"no chromium: {exc}")
        yield b
        b.close()


def test_speak_then_done_saves_one(browser, base_url):
    page = browser.new_page()
    page.add_init_script(STUB)
    page.goto(f"{base_url}/feedback/?t=room&table=01&seat=1", wait_until="networkidle")
    assert page.inner_text("#info") == "Table 01 · Seat 1"
    page.click("#speak")
    assert page.is_visible("#done") and not page.is_visible("#speak")
    page.click("#done")
    page.wait_for_function("document.getElementById('saved').textContent === 'Saved (1)'")
    assert page.is_visible("#speak") and not page.is_visible("#retry")
    page.close()


def test_failed_upload_shows_retry(browser, base_url):
    page = browser.new_page()
    page.add_init_script(STUB)
    page.goto(f"{base_url}/feedback/?t=room&table=01&seat=1", wait_until="networkidle")
    page.route("**/feedback/upload*", lambda route: route.fulfill(status=500, body="x"))
    page.click("#speak")
    page.click("#done")
    page.wait_for_selector("#retry", state="visible")
    assert page.inner_text("#saved") == "Saved (0)"
    page.close()
