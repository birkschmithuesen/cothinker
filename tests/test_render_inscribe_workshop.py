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


def test_chromium_draws_text_without_font_hinting():
    # hinted glyph advances at device scale factor 2 gave uneven letter spacing in every sheet
    assert "--font-render-hinting=none" in tool.CHROMIUM_ARGS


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


def _manifest(*rows):
    return {"states": [{"surface": s, "state": c, "variant": v, "png": f"{s}/{c}__{v}.png",
                        "viewport": {"width": 1, "height": 1, "device_scale_factor": 1}} for s, c, v in rows]}


def test_pair_matches_surface_checkpoint_variant_and_lists_the_rest():
    shots = [tool.Shot("phone-3-ask", "phone", "3-ask", "seat1", Path("n.png"))]
    pairs, unpaired = tool.pair(_manifest(("phone", "3-ask", "seat1"), ("desk", "3-ask", "tisch-01"),
                                          ("feedback", "8", "seat1-phone"), ("wall", "8", "full")), shots)
    assert [(p["surface"], p["checkpoint"], p["variant"]) for p in pairs] == [("phone", "3-ask", "seat1")]
    reasons = {u["surface"]: u["reason"] for u in unpaired}
    assert reasons["desk"] == "no new render for this checkpoint"
    assert "G-19" in reasons["feedback"] and "#382" in reasons["wall"]


def test_write_sheets_exits_1_on_an_unpaired_desk_and_0_otherwise(tmp_path):
    from PIL import Image
    old = tmp_path / "old"
    for rel in ("phone/2__seat1.png", "desk/2__tisch-01.png"):
        (old / rel).parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (20, 40), "white").save(old / rel)
    new = tmp_path / "n.png"
    Image.new("RGB", (20, 40), "black").save(new)
    (old / "manifest.json").write_text(tool.json.dumps(_manifest(("phone", "2", "seat1"),
                                                                 ("desk", "2", "tisch-01"))))
    shots = [tool.Shot("phone-2", "phone", "2", "seat1", new)]
    assert tool.write_sheets(old, shots, tmp_path / "out") == 1
    data = tool.json.loads((tmp_path / "out" / "pairs.json").read_text())
    assert len(data["pairs"]) == 1 and data["unpaired"][0]["surface"] == "desk"
    assert (tmp_path / "out" / "phone__2__seat1.png").is_file()
    shots.append(tool.Shot("desk-2", "desk", "2", "tisch-01", new))
    assert tool.write_sheets(old, shots, tmp_path / "out2") == 0


def test_an_original_missing_on_disk_is_unpaired_not_a_crash(tmp_path):
    # Reason: final review -- a manifest naming a PNG that is not there raised mid-run and lost pairs.json
    from PIL import Image
    old = tmp_path / "old"
    (old / "phone").mkdir(parents=True)
    Image.new("RGB", (20, 40), "white").save(old / "phone/2__seat1.png")
    new = tmp_path / "n.png"
    Image.new("RGB", (20, 40), "black").save(new)
    (old / "manifest.json").write_text(tool.json.dumps(_manifest(("phone", "2", "seat1"),
                                                                 ("desk", "2", "tisch-01"))))
    shots = [tool.Shot("phone-2", "phone", "2", "seat1", new), tool.Shot("desk-2", "desk", "2", "tisch-01", new)]
    assert tool.write_sheets(old, shots, tmp_path / "out") == 1
    data = tool.json.loads((tmp_path / "out" / "pairs.json").read_text())
    assert [p["surface"] for p in data["pairs"]] == ["phone"]
    assert data["unpaired"][0]["surface"] == "desk" and "missing" in data["unpaired"][0]["reason"]


def test_side_by_side_puts_the_original_left_at_the_same_height(tmp_path):
    from PIL import Image
    a, b = tmp_path / "a.png", tmp_path / "b.png"
    Image.new("RGB", (100, 200), "white").save(a)
    Image.new("RGB", (50, 100), "black").save(b)
    out = tool.side_by_side(a, b, "phone · 3-ask · seat1", tmp_path / "s.png")
    im = Image.open(out)
    assert im.height > 200 and im.getpixel((10, im.height - 10)) == (255, 255, 255)


def test_a_broken_manifest_exits_2(tmp_path):
    (tmp_path / "manifest.json").write_text("{}")
    assert tool.write_sheets(tmp_path, [], tmp_path / "out") == 2


def test_capture_scroll_shows_each_pinned_zone_once(tmp_path):
    """The tiles are full-viewport screenshots, so a pinned (fixed) header or action zone would
    repeat in every tile and cover the content under it: the header stays in the first tile, the
    action zone in the last, and the tiles between show neither."""
    calls: list = []

    class Page:
        def evaluate(self, script, arg=None):
            if script is tool.SCROLL_PROBE:
                return {"scrollHeight": 2500, "clientHeight": 1000}
            if script is tool.PINNED_SHOW:
                calls.append(("pin", tuple(arg)))
            elif script is tool.SCROLL_TO:
                calls.append(("scroll", arg))
            return None

        def wait_for_timeout(self, ms):
            pass

        def screenshot(self, path):
            from PIL import Image
            Image.new("RGB", (10, 1000), "red").save(path)
            calls.append(("shot",))

    out, _ = tool._capture_scroll(Page(), 1, tmp_path / "x.png")
    shots = [c for c in calls if c != ("shot",) and c[0] == "pin"]
    # three tiles (0, 1000, 1500): first keeps the top, middle none, last the bottom; then all restored
    assert [c[1] for c in shots] == [("top",), (), ("bottom",), ("top", "bottom")]
    assert out is not None
