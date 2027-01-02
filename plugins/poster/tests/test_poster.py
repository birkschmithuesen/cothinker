# CoThinker — tests for plugins/poster (issue #98): the poster block
# driven by the block host, plus the workshop surface's poster route.
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q plugins/poster/tests

No title/motif/image backend is called over the network anywhere here: the
text turns are faked (a fixed JSON reply per prompt kind) and the image is a
small synthetic PNG written straight into the table's `artefacts/`
directory, the same place `plugins/image_generation` would have written it.
The layout/motif/strip golden fixtures (`tests/golden/poster/`) were
recorded once from this block's own code with invented input, not
regenerated per run (see `plugins/poster/poster.py`'s module docstring).
"""
from __future__ import annotations

import io
import json
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from plugins.poster.poster import PosterPlugin, build_image_prompt, compose_poster, render_strip
from shared.kernel import PluginContext
from shared.modules import CoreEvent, StateStore
from shared.templates import load_template
from surfaces.inscribe_workshop import links
from surfaces.inscribe_workshop.app import create_app
from surfaces.inscribe_workshop.room import Room

REPO = Path(__file__).resolve().parents[3]
TEMPLATE = REPO / "templates" / "inscribe" / "template.toml"
GOLDEN = REPO / "tests" / "golden" / "poster"

TITLE_PROMPT = (
    "## system\nGive a title.\n\n## user\n{narration}\n\n{lines}\n")
MOTIF_PROMPT = (
    "## system\nGive a motif.\n\n## user\nTitle: {title}\n\n"
    "Narration:\n{narration}\n\nDialogue:\n{lines}\n")

PROLOGUE = {
    "narration": "Ada and Ben meet Cleo in a quiet workshop after the others have left.",
    "lines": [
        {"role": "Ada", "text": "We should have started the lamp an hour ago."},
        {"role": "Ben", "text": "Cleo already fixed it, look."},
        {"role": "Cleo", "text": "It only needed a steadier hand."},
    ],
}
TITLE_REPLY = "A Quiet Evening"
MOTIF_REPLY = "A lit workshop table at night, two chairs facing each other, a lamp just repaired."


def fake_compose(system: str, user: str) -> str:
    if "Give a title" in system:
        return json.dumps({"title": TITLE_REPLY})
    return json.dumps({"motif": MOTIF_REPLY})


def make_plugin(session_dir: Path, *, compose=fake_compose, config: dict | None = None):
    emitted: list = []
    cfg = {"style": "A plain, generic illustration style: simple geometric shapes, flat colors, "
                    "no text.", "title_prompt": TITLE_PROMPT, "motif_prompt": MOTIF_PROMPT}
    cfg.update(config or {})
    session_dir.mkdir(parents=True, exist_ok=True)
    artefacts: dict[str, bytes] = {}

    def artefact_bytes(name: str, data: bytes) -> None:
        artefacts[name] = data
        (session_dir / "artefacts").mkdir(exist_ok=True)
        (session_dir / "artefacts" / name).write_bytes(data)

    ctx = PluginContext(
        instance=None, session_dir=session_dir, state=StateStore(session_dir / "poster"),
        agent=None, llm=None, language="en", clock=lambda: 0.0,
        emit=lambda intent: emitted.append(intent),
        artefact=lambda name, text: None, artefact_bytes=artefact_bytes)
    block = PosterPlugin(compose=compose)
    block.start(ctx, cfg)
    return block, session_dir, emitted, artefacts


def write_raw_image(session_dir: Path, name: str = "tisch-01-v1.png") -> str:
    from PIL import Image
    import io
    (session_dir / "artefacts").mkdir(exist_ok=True)
    buf = io.BytesIO()
    Image.new("RGB", (120, 170), (210, 198, 176)).save(buf, format="PNG")
    (session_dir / "artefacts" / name).write_bytes(buf.getvalue())
    return name


def test_motif_matches_golden():
    expected = json.loads((GOLDEN / "motif.expected.json").read_text(encoding="utf-8"))
    style = "A plain, generic illustration style: simple geometric shapes, flat colors, no text."
    prompt = build_image_prompt(MOTIF_REPLY, style, 768, 1088)
    assert prompt == expected["prompt"]


def _pixels(png: bytes) -> tuple[str, tuple[int, int], bytes]:
    with Image.open(io.BytesIO(png)) as img:
        return img.mode, img.size, img.tobytes()


def test_strip_matches_golden():
    case = json.loads((GOLDEN / "strip.input.json").read_text(encoding="utf-8"))
    expected = (GOLDEN / "strip.expected.png").read_bytes()
    strip = render_strip(case["width"], case["strip_h"], case["title"], tuple(case["band_rgb"]))
    buf = io.BytesIO()
    strip.save(buf, format="PNG")
    assert _pixels(buf.getvalue()) == _pixels(expected)


def test_poster_layout_matches_golden():
    case = json.loads((GOLDEN / "layout.input.json").read_text(encoding="utf-8"))
    base = (GOLDEN / "layout.input.png").read_bytes()
    expected = (GOLDEN / "layout.expected.png").read_bytes()
    assert _pixels(compose_poster(base, case["title"])) == _pixels(expected)


def test_poster_waits_for_image(tmp_path):
    block, session_dir, emitted, artefacts = make_plugin(tmp_path / "tables" / "01")

    assert block.on_event(CoreEvent("phase", {"to": "6"})) == ()
    out = block.on_event(CoreEvent("block_output", {"prologue": PROLOGUE}))

    assert len(out) == 1
    request = out[0].payload["image_request"]
    assert request["prompt"]
    ref = request["ref"]
    assert emitted == []                    # not offered yet: no image, no release
    assert artefacts == {}

    # A second prologue before the image lands changes nothing (one attempt in flight).
    assert block.on_event(CoreEvent("block_output", {"prologue": PROLOGUE})) == ()

    name = write_raw_image(session_dir)
    out2 = block.on_event(CoreEvent("block_output", {"image": {"ref": ref, "artefact": name}}))
    assert out2 == ()
    assert list(artefacts) == ["poster-01.png"]
    assert len(emitted) == 1                # offered at once: the group is finished
    intent = emitted[0]
    assert intent.id == "poster:01"
    assert intent.kind == "artefact"
    assert intent.payload == {"artefact": "poster-01.png", "title": TITLE_REPLY,
                              "w": 768, "h": 1088, "version": 1}

    # Cue 9 offers nothing new (guest publication is the release block's own action).
    assert block.on_event(CoreEvent("phase", {"to": "9"})) == ()
    assert len(emitted) == 1


def test_poster_route_serves_artefact(tmp_path):
    secret = "test-secret"  # pragma: allowlist secret
    room = Room(template=load_template(TEMPLATE, "workshop"), run_dir=tmp_path, tables=("01",),
               secret=secret, base_url="https://example.invalid", log=lambda line: None)
    client = TestClient(create_app(room))
    token = links.table_token(secret, "01")

    assert client.get(f"/table/01/poster?t={token}").status_code == 404   # nothing composed yet

    block, session_dir, _emitted, _artefacts = make_plugin(room.table("01").dir)
    block.on_event(CoreEvent("phase", {"to": "6"}))
    out = block.on_event(CoreEvent("block_output", {"prologue": PROLOGUE}))
    ref = out[0].payload["image_request"]["ref"]
    name = write_raw_image(room.table("01").dir)
    block.on_event(CoreEvent("block_output", {"image": {"ref": ref, "artefact": name}}))

    served = client.get(f"/table/01/poster?t={token}")
    assert served.status_code == 200
    assert served.headers["content-type"] == "image/png"
    assert served.content == (room.table("01").dir / "artefacts" / "poster-01.png").read_bytes()
    assert client.get(f"/table/01/poster?t=wrong").status_code == 404
