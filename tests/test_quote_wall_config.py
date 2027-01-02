# CoThinker — tests for gateway/quote_wall_config.py (issue #380)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_quote_wall_config.py"""
from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from gateway.quote_wall_config import QuoteWallConfigError, check, curation_password, from_instance
from shared.instance import load

EXAMPLE = Path(__file__).resolve().parents[1] / "instances" / "example-quote-wall"
HEAD = """[instance]
name = "example-qw"
timezone = "UTC"
languages = ["en"]
app_format = "example-app/1"
poster_format = "example-poster/1"
"""
GOOD = """
[secrets]
curation_password = "EXAMPLE_CURATION_PASSWORD"  # pragma: allowlist secret

[quote_wall]
delete_after = 2030-06-30
quota_hours = 20.0
feed_cors_origins = ["https://www.example.org"]
"""


def write(tmp_path, body=GOOD):
    (tmp_path / "instance.toml").write_text(HEAD + body, encoding="utf-8")
    return tmp_path


def test_a_complete_section_parses(tmp_path):
    cfg = from_instance(load(write(tmp_path)))
    assert (cfg.delete_after, cfg.quota_hours, cfg.feed_cors_origins, cfg.late_pace, cfg.wall_posters_max) == (
        date(2030, 6, 30), 20.0, ("https://www.example.org",), 1.0, 50)


def test_a_missing_section_is_an_error(tmp_path):
    with pytest.raises(QuoteWallConfigError, match=r"\[quote_wall\] section missing"):
        from_instance(load(write(tmp_path, '\n[secrets]\ncuration_password = "EXAMPLE_PW"\n')))  # pragma: allowlist secret


def test_delete_after_must_be_a_date(tmp_path):
    assert check(write(tmp_path, GOOD.replace("2030-06-30", '"2030-06-30"'))) == [
        "[quote_wall] delete_after must be a TOML date (YYYY-MM-DD)"]


def test_quota_hours_must_be_positive(tmp_path):
    assert check(write(tmp_path, GOOD.replace("20.0", "0"))) == ["[quote_wall] quota_hours must be a number > 0"]


def test_an_origin_with_a_path_is_refused(tmp_path):
    errs = check(write(tmp_path, GOOD.replace('"https://www.example.org"', '"https://www.example.org/feed"')))
    assert len(errs) == 1 and errs[0].startswith("[quote_wall] feed_cors_origins")


def test_api_origins_default_to_none(tmp_path):
    assert from_instance(load(write(tmp_path))).api_cors_origins == ()


def test_api_origins_are_read(tmp_path):
    cfg = from_instance(load(write(tmp_path, GOOD + 'api_cors_origins = ["https://pages.example.net"]\n')))
    assert cfg.api_cors_origins == ("https://pages.example.net",)


def test_an_api_origin_with_a_path_is_refused(tmp_path):
    errs = check(write(tmp_path, GOOD + 'api_cors_origins = ["https://pages.example.net/x"]\n'))
    assert len(errs) == 1 and errs[0].startswith("[quote_wall] api_cors_origins")


def test_wall_posters_max_is_capped_at_fifty(tmp_path):
    errs = check(write(tmp_path, GOOD + "wall_posters_max = 51\n"))
    assert errs == ["[quote_wall] wall_posters_max must be an integer 1..50"]


def test_the_curation_password_must_be_named(tmp_path):
    errs = check(write(tmp_path, GOOD.replace('curation_password = "EXAMPLE_CURATION_PASSWORD"', "")))  # pragma: allowlist secret
    assert errs == ["[secrets] curation_password must name the env variable holding the staff password"]


def test_a_password_value_in_the_file_is_refused(tmp_path):
    errs = check(write(tmp_path, GOOD.replace('"EXAMPLE_CURATION_PASSWORD"', '"correct horse"')))  # pragma: allowlist secret
    assert len(errs) == 1 and "must name an env variable" in errs[0]


def test_the_password_is_read_from_the_named_variable(tmp_path):
    cfg = from_instance(load(write(tmp_path)))
    assert curation_password(cfg, {"EXAMPLE_CURATION_PASSWORD": "correct horse"}) == "correct horse"  # pragma: allowlist secret


def test_an_unset_password_variable_is_no_password(tmp_path):
    cfg = from_instance(load(write(tmp_path)))
    assert curation_password(cfg, {"EXAMPLE_CURATION_PASSWORD": ""}) is None  # pragma: allowlist secret


def test_instance_questions_are_checked(tmp_path):
    body = GOOD + '\n[plugins.quote-station]\nquestions = [{ id = "q1", text = "A?" }, { id = "q1", text = "B?" }]\n'
    errs = check(write(tmp_path, body))
    assert len(errs) == 1 and errs[0].startswith("[plugins.quote-station] questions")


def test_check_lists_every_error_at_once(tmp_path):
    assert len(check(write(tmp_path, GOOD.replace("20.0", "0").replace("2030-06-30", '"x"')))) == 2


def test_the_example_instance_is_valid():
    assert check(EXAMPLE) == []


def test_criteria_in_the_old_blocks_table_are_checked_and_warn(tmp_path):
    from shared.blocks import CoThinkerRenameWarning
    with pytest.warns(CoThinkerRenameWarning):
        errs = check(write(tmp_path, GOOD + "\n[blocks.quote-pick]\ncriteria = []\n"))
    assert errs == ["[plugins.quote-pick] criteria must be a non-empty list of non-empty strings"]
