# CoThinker — the AsyncAPI copy used for the static page parses cleanly
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The committed `asyncapi.yaml` files carry OpenAPI-style `discriminator`
objects (pydantic's output), which the AsyncAPI parser behind the static
page rejects (it wants a string). `scripts/asyncapi_for_docs.py` writes a
copy for the page only; the committed files stay untouched.

python3 -m pytest -q tests/test_api_docs_render_copy.py
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
SPEC_PATH = REPO / "scripts" / "asyncapi_for_docs.py"


def load_module():
    spec = importlib.util.spec_from_file_location("asyncapi_for_docs", SPEC_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def has_object_discriminator(node) -> bool:
    if isinstance(node, dict):
        if isinstance(node.get("discriminator"), dict):
            return True
        return any(has_object_discriminator(v) for v in node.values())
    if isinstance(node, list):
        return any(has_object_discriminator(v) for v in node)
    return False


def test_object_discriminators_become_the_property_name():
    convert = load_module().for_docs
    doc = {"a": {"discriminator": {"propertyName": "kind", "mapping": {"x": "#/y"}}, "b": 1}}
    assert convert(doc) == {"a": {"discriminator": "kind", "b": 1}}


def test_discriminator_without_property_name_is_dropped():
    convert = load_module().for_docs
    assert convert({"discriminator": {"mapping": {}}, "k": 1}) == {"k": 1}


def test_committed_contract_spec_needs_the_conversion_and_gets_it():
    committed = yaml.safe_load((REPO / "surfaces/contract/asyncapi.yaml").read_text())
    assert has_object_discriminator(committed)
    assert not has_object_discriminator(load_module().for_docs(committed))
