# CoThinker — the quote-pick block's model wiring (issue #380)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_quote_wall_llm_wiring.py"""
from __future__ import annotations

from types import SimpleNamespace

from plugins.quote_pick.reply import REPLY_SCHEMA
from gateway.block_host_wiring import CONDENSE_MODEL, InfomaniakLlm, default_llm_for


class FakeClient:
    def __init__(self):
        self.calls = []

    def chat(self, model, system, user, schema, *, schema_name, max_tokens, request_timeout_s):
        self.calls.append({"model": model, "schema": schema, "schema_name": schema_name})
        return SimpleNamespace(text='{"candidates": []}')


def test_without_a_key_quote_pick_gets_no_model(monkeypatch):
    monkeypatch.delenv("INFOMANIAK_API_KEY", raising=False)
    assert default_llm_for("quote-pick") is None


def test_with_a_key_quote_pick_gets_its_own_reply_shape(monkeypatch):
    monkeypatch.setenv("INFOMANIAK_API_KEY", "test-key")
    llm = default_llm_for("quote-pick")
    assert (llm._schema, llm._schema_name) == (REPLY_SCHEMA, "quote_pick")


def test_the_model_comes_from_the_deployment_variable(monkeypatch):
    monkeypatch.setenv("INFOMANIAK_API_KEY", "test-key")
    monkeypatch.setenv("COTHINKER_QUOTE_PICK_MODEL", "example/model-1")
    assert default_llm_for("quote-pick")._model == "example/model-1"


def test_without_the_variable_the_default_model_is_used(monkeypatch):
    monkeypatch.setenv("INFOMANIAK_API_KEY", "test-key")
    monkeypatch.delenv("COTHINKER_QUOTE_PICK_MODEL", raising=False)
    assert default_llm_for("quote-pick")._model == CONDENSE_MODEL


def test_the_schema_name_reaches_the_client():
    client = FakeClient()
    InfomaniakLlm(client, schema=REPLY_SCHEMA, schema_name="quote_pick").complete("s", "u")
    assert client.calls[0]["schema_name"] == "quote_pick"


def test_condense_keeps_its_schema_name():
    client = FakeClient()
    InfomaniakLlm(client).complete("s", "u")
    assert client.calls[0]["schema_name"] == "condense"
