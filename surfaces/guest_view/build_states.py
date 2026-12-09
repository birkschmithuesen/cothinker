# CoThinker — surfaces/guest_view/build_states.py: design gate state pages from the example fixture (issue #381)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Renders every guest view state through the real router, over `fixtures/example.json`
(one variant per state), and writes each as a static page that opens from `file://`:
`python3 -m surfaces.guest_view.build_states`."""
from __future__ import annotations

import copy
import json
import re
import tempfile
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from . import fixture
from .app import create_router

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
EXAMPLE = HERE / "fixtures" / "example.json"
INSTANCE = REPO / "instances" / "example-workshop"
ICONS = REPO / "stage" / "static" / "workshop"
OUT = HERE / "static" / "states"

# state id -> (path, phase, fixture variant)
STATES: dict[str, tuple[str, str | None, str]] = {
    "landing": ("/", "5", "no-release"),
    "overview-empty": ("/results/", None, "no-release"),
    "overview-one": ("/results/", None, "one"),
    "overview-pending": ("/results/", None, "pending"),
    "overview-all": ("/results/", None, "all"),
    "root-overview": ("/", "8", "all"),
    "prologue-pending": ("/results/tisch/01/", None, "one-pending"),
    "prologue": ("/results/tisch/01/", None, "one"),
    "graph": ("/results/tisch/01/graph/", None, "all"),
    "graph-no-themes": ("/results/tisch/01/graph/", None, "no-themes"),
    "graph-empty": ("/results/tisch/01/graph/", None, "no-terms"),
}


def _variant(data: dict, name: str) -> dict:
    data = copy.deepcopy(data)
    rel = data["releases"]
    if name == "no-release":
        rel.clear()
    elif name in ("one", "one-pending"):
        del rel[1:]
    if name in ("pending", "one-pending"):
        for r in rel:
            r["poster"] = None
    if name == "no-themes":
        for r in rel:
            r["graph"]["themes"] = []
    elif name == "no-terms":
        for r in rel:
            r["graph"] = {"terms": [], "themes": [], "persons": []}
    return data


def render_state(state_id: str) -> str:
    path, phase, variant = STATES[state_id]
    data = _variant(json.loads(EXAMPLE.read_text(encoding="utf-8")), variant)
    data["posters"] = {nn: str(EXAMPLE.parent / rel) for nn, rel in data["posters"].items()}
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "fixture.json"
        f.write_text(json.dumps(data), encoding="utf-8")
        source, poster_source = fixture.load(f, phase=phase if phase is not None else "0")
    app = FastAPI()
    app.include_router(create_router(source, instance_root=INSTANCE, poster_source=poster_source,
                                     icon_dir=ICONS))
    resp = TestClient(app, follow_redirects=True).get(path)
    assert resp.status_code == 200, (state_id, resp.status_code)
    return resp.text


ASSET = re.compile(r'(?P<attr>\b(?:href|src)=")(?:/results/|(?:\.\./)*)'
                   r'(?P<name>tokens\.css|guest_view\.css|results\.js|results-graph\.js)"')
POSTER = re.compile(r'(?P<attr>\bsrc=")(?:/results/|(?:\.\./)*)plakat/tisch-(?P<nn>\d{2})-v[A-Za-z0-9.]+-titled\.png"')


def relativize(state_id: str, html: str) -> str:
    """Points the page's assets at the files beside it, so it opens as `file://`
    from `static/states/<id>/index.html`."""
    def asset(m):
        name = m["name"]
        return f'{m["attr"]}{"../../../" if name == "tokens.css" else "../../"}{name}"'

    html = ASSET.sub(asset, html)
    return POSTER.sub(lambda m: f'{m["attr"]}../../../fixtures/posters/poster-{m["nn"]}.png"', html)


def main() -> None:
    for state_id in STATES:
        page = OUT / state_id / "index.html"
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_text(relativize(state_id, render_state(state_id)), encoding="utf-8")
        print(f"wrote static/states/{state_id}/index.html")


if __name__ == "__main__":
    main()
