# CoThinker — tests for shared/reg.py: block discovery by package
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_reg.py"""
from __future__ import annotations

import sys
import types

import pytest

from shared import plugin_registry as reg
from shared.kernel import PluginError


def fake_package(monkeypatch, name, **attrs):
    mod = types.ModuleType(name)
    for k, v in attrs.items():
        setattr(mod, k, v)
    monkeypatch.setitem(sys.modules, name, mod)


class B:
    api_version = 1

    def __init__(self, id_):
        self.id = id_


def test_load_block_imports_blocks_package_by_id(monkeypatch):
    fake_package(monkeypatch, f"{reg.PACKAGE}.fake_one", make_plugin=lambda: B("fake-one"))
    assert reg.load_plugin("fake-one").id == "fake-one"


def test_missing_package_raises_block_error():
    with pytest.raises(PluginError, match="no block registered"):
        reg.load_plugin("does-not-exist-anywhere")


def test_package_without_make_block_raises(monkeypatch):
    fake_package(monkeypatch, f"{reg.PACKAGE}.fake_two")
    with pytest.raises(PluginError, match="has no make_plugin"):
        reg.load_plugin("fake-two")


def test_id_mismatch_raises(monkeypatch):
    fake_package(monkeypatch, f"{reg.PACKAGE}.fake_three", make_plugin=lambda: B("other"))
    with pytest.raises(PluginError, match="other"):
        reg.load_plugin("fake-three")


def test_every_reflect_block_package_has_make_block():
    """Every block the Reflect template names loads by id through its
    package's make_block() (issue #28). Strict: a package without
    make_block() must turn this red, not be skipped."""
    from pathlib import Path

    from shared.templates import load_template
    root = Path(__file__).resolve().parents[1]
    t = load_template(root / "templates" / "reflect" / "template.toml")
    ids = [ref.id for ref in t.blocks]
    assert ids
    for block_id in ids:
        assert reg.load_plugin(block_id).id == block_id
