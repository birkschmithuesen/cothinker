# CoThinker — contract models and fixture scenario of the quote wall (issue #380)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_quote_wall_contract_models.py"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from pydantic import TypeAdapter, ValidationError

from surfaces.contract.__main__ import build_app
from surfaces.contract.fixtures import load_scenario
from surfaces.contract.generate_spec import check_specs
from surfaces.contract.models import StageStateSnapshot, ViewIntent
from surfaces.contract.quote_wall import QuoteWallIntent, StationState, TickerLine


def test_the_view_intent_union_accepts_the_quote_wall_kind():
    intent = TypeAdapter(ViewIntent).validate_python({"kind": "quote_wall", "id": "quote_wall:room"})
    assert isinstance(intent, QuoteWallIntent)


def test_a_snapshot_without_quote_wall_still_validates():
    frame = load_scenario("meeting")[0]
    assert StageStateSnapshot.model_validate(frame.snapshot.model_dump()).quote_wall is None


def test_station_state_rejects_an_unknown_phase():
    with pytest.raises(ValidationError):
        StationState(phase="dance", questions=[])


def test_the_ticker_holds_at_most_six_lines():
    with pytest.raises(ValidationError):
        QuoteWallIntent(ticker=[TickerLine(text="x", at="2026-12-09T10:00:00Z")] * 7)


def test_every_quote_wall_frame_pushes_its_full_snapshot():
    for frame in load_scenario("quote_wall"):
        (intent,) = [i for i in frame.view_intents if i.kind == "quote_wall"]
        assert intent.model_dump(exclude={"kind", "id"}) == frame.snapshot.quote_wall.model_dump()


def test_the_scenario_drops_a_poster_between_two_frames():
    ids = [[p.id for p in f.snapshot.quote_wall.posters] for f in load_scenario("quote_wall")]
    assert ["quote-c-1765280300000-2", "quote-c-1765280000000-1"] in ids and ["quote-c-1765280300000-2"] in ids


def test_fixture_mode_serves_the_quote_wall_snapshot():
    body = TestClient(build_app("quote_wall")).get("/snapshot").json()
    assert body["quote_wall"]["station"]["phase"] == "choose"


def test_the_committed_specs_match_the_models():
    assert check_specs() == []


from surfaces.contract.generate_spec import QUOTE_WALL_OPENAPI_PATH, generate_quote_wall_openapi  # noqa: E402


def test_the_quote_wall_document_names_every_page_route():
    paths = set(generate_quote_wall_openapi()["paths"])
    assert {"/station/actions", "/station/health", "/station/contributions/{cid}/chunks/{seq}",
            "/station/contributions/{cid}/complete", "/curation/api/items",
            "/curation/api/items/{item_id}/active", "/feed/v1/quotes"} <= paths
    assert QUOTE_WALL_OPENAPI_PATH.name == "quote-wall.openapi.json"
