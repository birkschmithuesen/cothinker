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
