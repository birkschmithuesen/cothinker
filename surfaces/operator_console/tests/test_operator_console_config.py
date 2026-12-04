"""The console's Configuration panel: one row per group with its state
word and the names of missing variables, never a value (sentinel)."""
from __future__ import annotations

from shared.stack_config import VARS
from surfaces.operator.app import create_app
from surfaces.operator.check import _ServerThread
from surfaces.operator.config_backend import ConfigReportingBackend
from surfaces.operator.fixtures import FixtureOperatorBackend, OperatorFrame
from surfaces.operator_console.tests.helpers import TOKEN, empty_status

SENTINEL = "sentinel-secret-4711"


def test_the_panel_shows_every_group_and_never_a_value(surface_url, page, shot_dir):
    environ = {v.name: SENTINEL for v in VARS if v.secret}
    environ.update(COTHINKER_AGENT="api", STT_ENGINE="speechmatics-eu", LLM_BASE_URL="",
                   SPEECHMATICS_API_KEY="")
    backend = ConfigReportingBackend(
        FixtureOperatorBackend(frames=[OperatorFrame(delay_s=0.0, status=empty_status())]), environ)
    server = _ServerThread(create_app(backend, TOKEN, cors_origins=["*"], push_interval_s=0.2))
    api = f"{server.start()}/operator/"
    try:
        page.goto(f"{surface_url}?api={api}&token={TOKEN}")
        page.wait_for_selector('[data-panel="config"] [data-row]')
        rows = page.locator('[data-panel="config"] [data-row]')
        states = {rows.nth(i).get_attribute("data-group"): rows.nth(i).get_attribute("data-state")
                  for i in range(rows.count())}
        assert states == {"agent": "incomplete", "stt": "incomplete", "call": "incomplete",
                          "tokens": "generated"}
        stt = page.locator('[data-panel="config"] [data-group="stt"]').inner_text()
        assert stt == "Speech-to-text: incomplete · missing: SPEECHMATICS_API_KEY"
        assert SENTINEL not in page.content()
        page.screenshot(path=str(shot_dir / "config.png"), full_page=True)
        assert page.console_errors == []
    finally:
        server.stop()
