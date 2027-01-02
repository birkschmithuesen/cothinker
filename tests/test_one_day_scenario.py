from __future__ import annotations

import json
from pathlib import Path

from plugins.condense.discussion import W_WORDS
from plugins.contrast_pairs.wall_themes import Material, TermIn, validate_round
from shared.instance import load as load_instance
from surfaces.external_display import scenario as scenario_mod

REPO = Path(__file__).resolve().parents[1]
EXAMPLE = REPO / "instances" / "example-workshop"
PHASES = ["0", "0b", "1", "1b", "2", "3", "4", "5", "6", "7", "8", "9"]


def _scen():
    scen = scenario_mod.load(load_instance(EXAMPLE))
    assert scen is not None
    return scen


def test_cumulative_and_kinds():
    scen = _scen()
    at5 = scen.table_intents(PHASES, "5")
    assert [i.id for i in at5["01"]] == ["graph:wall-themes", "condense:discussion"]
    at9 = scen.table_intents(PHASES, "9")
    assert [i.id for i in at9["01"]][-1] == "feedback-round:status"
    kinds = {i.id: i.kind for i in at9["01"]}
    assert kinds == {"graph:wall-themes": "graph", "condense:discussion": "artefact",
                     "write-text:scene_state": "status", "poster:01": "artefact",
                     "feedback-round:status": "status"}
    assert scen.table_intents(PHASES, "4") == {}
    assert [i.id for i in scen.room_intents(PHASES, "8")] == ["talk:feedback"]
    assert scen.poster_bytes("01")[:8] == b"\x89PNG\r\n\x1a\n" and scen.poster_bytes("03") is None


def test_no_scenario_file_is_none(tmp_path):
    (tmp_path / "content").mkdir()
    (tmp_path / "instance.toml").write_text(
        '[instance]\nname = "x"\ntimezone = "UTC"\nlanguages = ["en"]\n'
        'app_format = "a/1"\nposter_format = "p/1"\n', encoding="utf-8")
    assert scenario_mod.load(load_instance(tmp_path)) is None
    assert scenario_mod.load(None) is None


def test_theme_payloads_are_what_the_block_validates_to():
    """The fixture model answer, run through the block's own validation, gives exactly the
    payload the scenario carries (no shape the block cannot emit)."""
    scen = json.loads((EXAMPLE / "fixtures" / "one-day.json").read_text(encoding="utf-8"))
    for nn, table in scen["cues"]["5"]["tables"].items():
        payload = table["graph:wall-themes"]
        wids = sorted(payload["input_ids"])
        quotes = {w: set() for w in wids}
        for c in payload["contrasts"]:
            quotes[c["a"]].add(c["evidence_a"])
            quotes[c["b"]].add(c["evidence_b"])
        material = Material(terms=tuple(TermIn(wid=w, label=w, quotes=tuple(sorted(quotes[w])))
                                        for w in wids))
        raw = {"themes": [{"name": th["name"], "terms": [material.key_of(w) for w in th["term_ids"]]}
                          for th in payload["themes"]],
               "contrasts": [{"a": material.key_of(c["a"]), "b": material.key_of(c["b"]),
                              "evidence_a": c["evidence_a"], "evidence_b": c["evidence_b"]}
                             for c in payload["contrasts"]]}
        got = validate_round(raw, material, scope=nn, now_ms=payload["at_ms"],
                             nearest=lambda wid, themes: 0).to_json()
        assert got == payload, nn


def test_discussion_rows_have_the_block_row_shape():
    scen = json.loads((EXAMPLE / "fixtures" / "one-day.json").read_text(encoding="utf-8"))
    rows = scen["cues"]["5"]["tables"]["01"]["condense:discussion"]["points"]
    assert [r["w"] for r in rows] == list(W_WORDS)
    for r in rows:
        assert set(r) == {"w", "status", "bold", "struck", "open", "replaced"}
        assert r["status"] in {"standing", "disagreement", "open", "none"}
