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
            def new_page(self, viewport, device_scale_factor=1):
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
            def new_page(self, viewport, device_scale_factor=1):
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
    tool.render_states(tmp_path, REPO / "instances" / "example-workshop", ["phone-0b-login", "phone-5"],
                       wait_ms=0, browser_factory=_recording_browser(seen))
    taps = [s for s in seen if isinstance(s, tuple) and "login-mic-allow" in s[1]]
    assert taps == []                          # 0b is drawn before the browser grants the mic


def test_a_state_with_mic_allow_taps_allow_for_the_microphone(tmp_path):
    seen: list = []
    tool.render_states(tmp_path, REPO / "instances" / "example-workshop", ["phone-0b", "phone-5"],
                       0, _recording_browser(seen))                  # wait_ms, browser (positional)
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
            def new_page(self, viewport, device_scale_factor=1):
                seen.append(viewport)
                return _Page(seen)
        yield B()

    out = tool.render_states(tmp_path, REPO / "instances" / "example-workshop", ["desk-3", "phone-5"],
                             wait_ms=0, browser_factory=fake)
    assert [p.name for p in out] == ["phone-5.png", "desk-3.png"]       # the order of states.toml
    assert {"width": 1280, "height": 800} in seen and {"width": 390, "height": 844} in seen
    assert len([s for s in seen if isinstance(s, str) and "/desk" in s]) == 1


def _viewport_browser(seen):
    @contextmanager
    def fake():
        class B:
            def new_page(self, viewport, device_scale_factor=1):
                seen.append(("page", viewport, device_scale_factor))
                return _Page(seen)
        yield B()
    return fake


def test_compare_uses_the_reference_viewports_and_seat_variants(tmp_path):
    # kills the mutants "phone at dsf 1", "desk at 1280x800", "god not drawn", "one seat only"
    seen: list = []
    shots = tool.render_compare(tmp_path, REPO / "instances" / "example-workshop",
                                tables=["01", "02"], states=["phone-2", "desk-2", "god-2"],
                                seats=(1, 2), wait_ms=0, open_browser=_viewport_browser(seen))
    pages = [s for s in seen if isinstance(s, tuple) and s[0] == "page"]
    assert ("page", {"width": 390, "height": 844}, 2) in pages
    assert ("page", {"width": 1440, "height": 900}, 1) in pages
    assert ("page", {"width": 1920, "height": 1080}, 1) in pages
    assert [(s.surface, s.checkpoint, s.variant) for s in shots] == [
        ("phone", "2", "seat1"), ("phone", "2", "seat2"), ("desk", "2", "tisch-01"), ("gp-desk", "2", "base")]


def test_compare_merges_the_compare_section_for_signed_god_states():
    data = tool.tomllib.loads(tool.STATES.read_text(encoding="utf-8"))
    merged = tool.compare_setup(data, "god-5")
    assert merged["others"] == "held" and merged["scenario_upto"] == "4"
    assert data["setup"]["god-5"].get("others") is None          # the signed setup itself is unchanged


def test_checkpoint_of_strips_the_page_prefix():
    assert tool.checkpoint_of("phone-5-nach-12", {}) == "5-nach-12"
    assert tool.checkpoint_of("god-1b-speak-P3", {}) == "1b-speak-P3"
    assert tool.checkpoint_of("desk-3", {"checkpoint": "3-ask"}) == "3-ask"


def test_the_plain_gate_still_skips_god_states(tmp_path):
    seen: list = []
    out = tool.render_states(tmp_path, REPO / "instances" / "example-workshop", ["god-2", "phone-2"],
                             0, _viewport_browser(seen))             # wait_ms, browser (positional)
    assert [p.name for p in out] == ["phone-2.png"]


def test_scroll_offsets_cover_the_whole_container():
    assert tool.scroll_offsets(800, 800) == [0]
    assert tool.scroll_offsets(2000, 800) == [0, 800, 1200]        # the last one is clamped to the end
    assert tool.scroll_offsets(0, 800) == [0]


def test_stitch_stacks_tiles_and_crops_the_overlap(tmp_path):
    from PIL import Image
    tiles = []
    for i, colour in enumerate(["red", "green", "blue"]):
        p = tmp_path / f"t{i}.png"
        Image.new("RGB", (10, 100), colour).save(p)
        tiles.append(p)
    out = tool.stitch(tiles, client_height_px=100, last_visible_px=40, out=tmp_path / "s.png")
    im = Image.open(out)
    assert im.size == (10, 240)
    assert im.getpixel((5, 239)) == (0, 0, 255)
