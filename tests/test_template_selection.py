# CoThinker — selecting the session host's template (#376)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""One setting picks the template: `--template NAME`, default from the
`COTHINKER_TEMPLATE` environment variable, default Reflect.

    python3 -m pytest -q tests/test_template_selection.py
"""
from __future__ import annotations

import pytest

from gateway import block_host_wiring as bhw


def test_no_setting_means_reflect():
    assert bhw.template_path_for("") == bhw.REFLECT_TEMPLATE
    assert bhw.template_path_for(None) == bhw.REFLECT_TEMPLATE


def test_a_name_picks_the_template_of_that_name():
    path = bhw.template_path_for("meet-dev")
    assert path == bhw.REFLECT_TEMPLATE.parent.parent / "meet-dev" / "template.toml"
    assert path.is_file()


def test_reflect_by_name_is_the_default_template():
    assert bhw.template_path_for("reflect") == bhw.REFLECT_TEMPLATE


@pytest.mark.parametrize("bad", ["nope", "../reflect", "meet-dev/../reflect", "a b"])
def test_an_unknown_or_path_like_name_is_refused(bad):
    with pytest.raises(ValueError):
        bhw.template_path_for(bad)


def test_the_env_variable_is_the_default_of_the_flag(monkeypatch):
    monkeypatch.delenv(bhw.TEMPLATE_ENV, raising=False)
    assert bhw.template_name_from_env() == ""
    monkeypatch.setenv(bhw.TEMPLATE_ENV, " meet-dev ")
    assert bhw.template_name_from_env() == "meet-dev"
    assert bhw.TEMPLATE_ENV == "COTHINKER_TEMPLATE"


def test_the_session_host_has_the_template_flag():
    import re
    from pathlib import Path
    src = (Path(__file__).resolve().parent.parent / "gateway" / "consumer.py").read_text(encoding="utf-8")
    assert re.search(r'add_argument\(\s*"--template"', src)
    assert "template_path_for(" in src
