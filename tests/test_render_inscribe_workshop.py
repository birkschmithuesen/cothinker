from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path

from tools.design_gate import render_inscribe_workshop as tool

REPO = Path(__file__).resolve().parents[1]


class _Page:
    def __init__(self, log):
        self.log = log

    def goto(self, url):
        self.log.append(url)

    def wait_for_timeout(self, ms):
        pass

    def evaluate(self, script):
        return None

    def screenshot(self, path):
        Path(path).write_bytes(b"png")

    def close(self):
        pass


def test_render_states_opens_the_seat_url_per_state(tmp_path):
    seen: list = []

    @contextmanager
    def fake():
        class B:
            def new_page(self, viewport):
                seen.append(viewport)
                return _Page(seen)
        yield B()

    out = tool.render_states(tmp_path, REPO / "instances" / "example-workshop",
                             ["phone-5", "phone-8"], wait_ms=0, browser_factory=fake)
    assert [p.name for p in out] == ["phone-5.png", "phone-8.png"]
    assert seen[0] == {"width": 390, "height": 844}
    assert "/table/01/" in seen[1] and "seat=1" in seen[1]


def test_poster_resolution_line_states_the_rule_for_both_densities():
    from tools.design_gate.render_inscribe_workshop import poster_resolution_line
    line = poster_resolution_line({"naturalWidth": 900, "naturalHeight": 1200, "clientWidth": 358,
                                   "clientHeight": 477, "dpr": 1})
    assert "naturalWidth 900 vs clientWidth*dpr 358*1=358 -> ok" in line
    assert "358*3=1074 -> BELOW the rule" in line
    assert poster_resolution_line(None) is None


def _recording_browser(seen):
    class P(_Page):
        def evaluate(self, script):
            seen.append(("evaluate", script))
            return None

    @contextmanager
    def fake():
        class B:
            def new_page(self, viewport):
                return P(seen)
        yield B()
    return fake


def test_the_page_opens_once_and_before_the_cue_moves(tmp_path, monkeypatch):
    seen: list = []
    order: list = []
    from surfaces.inscribe_workshop import __main__ as launcher
    real = launcher.setup_state

    def spy(room, template, setup, tables, base, attach=None):
        def wrapped(url):
            order.append("attach")
            attach(url)
        return real(room, template, setup, tables, base, attach=wrapped if attach else None)

    monkeypatch.setattr(launcher, "setup_state", spy)
    tool.render_states(tmp_path, REPO / "instances" / "example-workshop", ["phone-3", "phone-5"],
                       wait_ms=0, browser_factory=_recording_browser(seen))
    urls = [s for s in seen if isinstance(s, str)]
    assert len(urls) == 2                      # one page load per state, never a reload
    assert order == ["attach", "attach"]       # a seated table: the phone joins first


def test_the_login_state_shows_the_connect_button_untapped(tmp_path):
    seen: list = []
    tool.render_states(tmp_path, REPO / "instances" / "example-workshop", ["phone-0b", "phone-5"],
                       wait_ms=0, browser_factory=_recording_browser(seen))
    taps = [s for s in seen if isinstance(s, tuple) and "login-mic-allow" in s[1]]
    assert taps == []                          # 0b is drawn before the browser grants the mic


def test_a_state_with_mic_allow_taps_allow_for_the_microphone(tmp_path, monkeypatch):
    states = tmp_path / "states.toml"
    states.write_text(tool.STATES.read_text(encoding="utf-8").replace(
        'phase = "0b"\n', 'phase = "0b"\nmic = "allow"\n', 1), encoding="utf-8")
    monkeypatch.setattr(tool, "STATES", states)
    seen: list = []
    tool.render_states(tmp_path, REPO / "instances" / "example-workshop", ["phone-0b", "phone-5"],
                       wait_ms=0, browser_factory=_recording_browser(seen))
    taps = [s for s in seen if isinstance(s, tuple) and "login-mic-allow" in s[1]]
    assert len(taps) == 1                      # only the state that asks for it


def test_chromium_is_launched_with_a_fake_microphone():
    assert "--use-fake-ui-for-media-stream" in tool.CHROMIUM_ARGS
    assert "--use-fake-device-for-media-stream" in tool.CHROMIUM_ARGS


def test_a_desk_state_is_drawn_at_the_desk_size_and_opened_once(tmp_path):
    seen: list = []

    @contextmanager
    def fake():
        class B:
            def new_page(self, viewport):
                seen.append(viewport)
                return _Page(seen)
        yield B()

    out = tool.render_states(tmp_path, REPO / "instances" / "example-workshop", ["desk-3", "phone-5"],
                             wait_ms=0, browser_factory=fake)
    assert [p.name for p in out] == ["phone-5.png", "desk-3.png"]       # the order of states.toml
    assert {"width": 1280, "height": 800} in seen and {"width": 390, "height": 844} in seen
    assert len([s for s in seen if isinstance(s, str) and "/desk" in s]) == 1
