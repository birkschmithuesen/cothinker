"""fixture.load: a JSON fixture becomes the router's two sources (issue #381)."""
from __future__ import annotations

import json

from plugins.release.logic import build_release
from surfaces.guest_view.fixture import load

P = {"narration": "n", "lines": [], "ending": ""}


def test_fixture_intents_phase_override_and_posters(tmp_path):
    r = build_release(version=1, quote=None, prologue=P, table="01", at_ms=1,
                      poster={"artefact": "p.png", "title": "T", "w": 1, "h": 1, "version": 1})
    (tmp_path / "p.png").write_bytes(b"PNG")
    f = tmp_path / "f.json"
    f.write_text(json.dumps({"phase": "5", "phases": ["5", "8"], "releases": [r],
                             "posters": {"01": "p.png"}}), encoding="utf-8")
    source, poster = load(f, phase="8")
    ids = {i.id: i for i in source()}
    assert set(ids) == {"release:01", "phase:bar"} and ids["phase:bar"].payload["current"] == "8"
    assert poster("01") == b"PNG" and poster("02") is None
