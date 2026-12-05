"""Screenshots of the meet-dev page in its two data modes (issue #312):

    python -m surfaces.meet_dev.screenshots <out_dir>

Writes `fixture.png` (the contract's fixture mode, `/api-fixtures/`) and
`live-replay.png` (the live contract app reading a session's `buehne.json`),
both through `tools.design_gate.render`. Needs Playwright with Chromium."""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from surfaces.contract.__main__ import build_live_app
from surfaces.contract.app import create_app
from surfaces.contract.check import _ServerThread, _StaticServerThread
from surfaces.contract.player import ScenarioPlayer
from surfaces.meet_dev import sample_states
from tools.design_gate.render import render_state

SURFACE_DIR = Path(__file__).resolve().parent


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__)
        return 2
    out = Path(argv[0])
    static = _StaticServerThread(SURFACE_DIR)
    base = static.start()
    frames = sample_states.frames()
    fixture = _ServerThread(create_app(ScenarioPlayer(frames, frames[0].snapshot), cors_origins=["*"]))
    with tempfile.TemporaryDirectory() as session:
        (Path(session) / "buehne.json").write_text(sample_states.snapshot().model_dump_json(), encoding="utf-8")
        live = _ServerThread(build_live_app(Path(session), cors_origins=["*"]))
        try:
            for name, api in (("fixture", fixture.start()), ("live-replay", live.start())):
                render_state(f"{base}/index.html?api={api}/", out / f"{name}.png",
                             width=1280, height=640, wait_ms=800)
                print("wrote", out / f"{name}.png")
        finally:
            fixture.stop()
            live.stop()
            static.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
