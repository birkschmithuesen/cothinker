# CoThinker — shared fixtures of the production surface's browser tests.
#
# `group_server` serves a real group page over uvicorn so a test can open it
# in Chromium; `chromium` skips the test cleanly when playwright or its
# browser is absent.
from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

TOKEN = "link-token-a"


class NullPlugin:
    api_version = 1

    def __init__(self, block_id):
        self.id = block_id

    def start(self, ctx, config):
        pass

    def on_event(self, ev):
        return ()

    def stop(self):
        pass


# Module scope: the playwright context must be closed before other test
# modules start their own sync_playwright (it cannot nest in a running loop).
@pytest.fixture(scope="module")
def chromium():
    sync_api = pytest.importorskip("playwright.sync_api")
    try:
        with sync_api.sync_playwright() as playwright:
            # with the fake capture device of the design-gate launcher
            from surfaces.inscribe_production import design_gate
            browser = design_gate.launch_chromium(playwright)
            yield browser
            browser.close()
    except Exception as exc:  # no chromium binary installed
        pytest.skip(f"chromium unavailable: {exc}")


@pytest.fixture
def make_host(tmp_path):
    """A builder: `make_host(load=..., operator_token=..., **more)` -> SessionHost
    on temporary directories with the example instance."""
    from shared import instance as shared_instance
    from surfaces.inscribe_production.session_host import SessionHost

    def build(**kw) -> SessionHost:
        options = {"load": NullPlugin, "operator_token": "operator-token",
                   "tool_url": "http://127.0.0.1:9", "log": lambda m: None}
        options.update(kw)
        return SessionHost(data_root=tmp_path / "data",
                           instance=shared_instance.load(REPO / "instances" / "example"),
                           **options)
    return build


class GroupServer:
    """A running production surface with one group (`TOKEN`)."""

    def __init__(self, base: str, host, group) -> None:
        self.base, self.host, self.group = base, host, group

    @property
    def group_url(self) -> str:
        return f"{self.base}/g/{TOKEN}/"

    @property
    def chat_url(self) -> str:
        return f"{self.base}/g/{TOKEN}/chat"

    def goto_phase(self, phase_id: str) -> None:
        request = urllib.request.Request(
            f"{self.group_url}chat/phase",
            data=json.dumps({"confirmed": True, "phase": phase_id}).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(request, timeout=5) as answer:
            assert answer.status == 200


@pytest.fixture
def group_server(tmp_path):
    from shared import instance as shared_instance
    from surfaces.contract.check import _ServerThread
    from surfaces.inscribe_production import app as app_module
    from surfaces.inscribe_production.session_host import SessionHost

    host = SessionHost(data_root=tmp_path / "data",
                       instance=shared_instance.load(REPO / "instances" / "example"),
                       tool_url="http://127.0.0.1:9", log=lambda m: None,
                       load=NullPlugin)
    group = host.start_group("group-a", TOKEN, language="en")
    server = _ServerThread(app_module.create_app(host, stream_idle_s=0.1, stream_tick_s=0.01))
    base = server.start()
    yield GroupServer(base, host, group)
    server.stop()
