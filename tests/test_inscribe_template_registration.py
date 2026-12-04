# CoThinker — regression test: the poster block's registration in
# templates/inscribe/template.toml
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_inscribe_template_registration.py

`blocks/poster` and its route are tested on their own
(`blocks/poster/tests/test_poster.py`), which constructs the block directly.
`shared.session_runtime.SessionRuntime` only loads a block that is both
listed under `[[blocks]]` and named in the current phase's `blocks` in
`templates/inscribe/template.toml`, so a real session built the production
way (`surfaces.inscribe_workshop.room.Room`) would never load an unregistered
block -- `GET /table/{nn}/poster` would 404 forever. This test drives the
real `Room`/`SessionRuntime` construction path and catches that gap. The
last step -- writing the composed poster -- is a strict xfail until the
runtime hands blocks an `artefact_bytes` writer."""
from __future__ import annotations

import io
from pathlib import Path

import pytest

from shared.block_registry import load_block
from shared.templates import load_template
from surfaces.inscribe_workshop.room import Room

REPO = Path(__file__).resolve().parents[1]
TEMPLATE = REPO / "templates" / "inscribe" / "template.toml"

PROLOGUE = {
    "narration": "Ada and Ben meet Cleo in a quiet workshop after the others have left.",
    "lines": [
        {"role": "Ada", "text": "We should have started the lamp an hour ago."},
        {"role": "Ben", "text": "Cleo already fixed it, look."},
    ],
}


def test_poster_block_listed_in_the_workshop_template():
    t = load_template(TEMPLATE, "workshop")
    assert "poster" in [b.id for b in t.blocks]


def _write_raw_image(session_dir: Path, name: str = "tisch-01-v1.png") -> str:
    from PIL import Image
    (session_dir / "artefacts").mkdir(parents=True, exist_ok=True)
    buf = io.BytesIO()
    Image.new("RGB", (120, 170), (210, 198, 176)).save(buf, format="PNG")
    (session_dir / "artefacts" / name).write_bytes(buf.getvalue())
    return name


class _SilentImageGeneration:
    """Stands in for `image-generation` so the test, not the block's
    unconfigured default (`not_configured`), answers the poster's request."""
    id = "image-generation"
    api_version = 1

    def start(self, ctx, config) -> None:
        pass

    def on_event(self, ev):
        return ()

    def stop(self) -> None:
        pass


def _room(tmp_path: Path, load=load_block) -> Room:
    room = Room(template=load_template(TEMPLATE, "workshop"), run_dir=tmp_path, tables=("01",),
                secret="test-secret", base_url="https://example.invalid",  # pragma: allowlist secret
                log=lambda line: None, load=load)
    room.start()
    return room


def test_poster_block_loads_and_requests_its_image_through_room(tmp_path):
    """The real construction path: a `Room` built from the workshop template,
    not a `PosterBlock` constructed directly (that is what
    `blocks/poster/tests/test_poster.py` already covers). At cue `6` the
    poster turns a prologue into an image request, and the table's own
    `image-generation` block answers it under the same ref."""
    room = _room(tmp_path)
    table = room.table("01")
    assert "poster" in table.runtime._blocks

    captured: list[dict] = []
    table.runtime.on_output(captured.append)
    room.advance("6", "operator")
    table.runtime.dispatch("block_output", {"prologue": PROLOGUE})

    requests = [p["image_request"] for p in captured if "image_request" in p]
    assert len(requests) == 1
    ref = requests[0]["ref"]
    assert ref.startswith("poster:01:")
    answers = [p["image"] for p in captured if "image" in p]
    assert [a["ref"] for a in answers] == [ref]


@pytest.mark.xfail(strict=True, reason=(
    "SessionRuntime builds BlockContext without artefact_bytes, so the poster "
    "cannot write poster-<nn>.png on the real Room path yet"))
def test_poster_block_composes_through_room(tmp_path):
    def load(block_id: str):
        return _SilentImageGeneration() if block_id == "image-generation" else load_block(block_id)

    room = _room(tmp_path, load)
    table = room.table("01")
    captured: list[dict] = []
    table.runtime.on_output(captured.append)

    room.advance("6", "operator")
    table.runtime.dispatch("block_output", {"prologue": PROLOGUE})
    ref = [p["image_request"] for p in captured if "image_request" in p][0]["ref"]
    assert table.poster_bytes() is None    # not composed yet

    name = _write_raw_image(table.dir)
    table.runtime.dispatch("block_output", {"image": {"ref": ref, "artefact": name}})
    room.advance("9", "operator")

    assert table.poster_bytes() is not None
