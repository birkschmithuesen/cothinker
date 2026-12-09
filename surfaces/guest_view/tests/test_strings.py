"""Guest view wording: surface default, instance override per language (issue #381)."""
from __future__ import annotations

import json
import os

from surfaces.guest_view.strings import KEYS, Strings


def _instance(tmp_path, data):
    d = tmp_path / "content" / "guest-view"
    d.mkdir(parents=True)
    (d / "strings.json").write_text(json.dumps(data), encoding="utf-8")
    return tmp_path


def test_default_has_every_key_in_both_languages():
    s = Strings(None)
    for lang in ("en", "de"):
        assert set(s.for_language(lang)) == set(KEYS)


def test_instance_value_wins_for_its_language(tmp_path):
    s = Strings(_instance(tmp_path, {"en": {"results_kicker": "Example Fair · 1 March"}}))
    assert s.for_language("en")["results_kicker"] == "Example Fair · 1 March"
    assert s.for_language("de")["results_kicker"] == ""


def test_missing_language_key_falls_back_to_default_of_that_language(tmp_path):
    s = Strings(_instance(tmp_path, {"en": {"table": "Desk {nn}"}}))
    assert s.for_language("de")["table"] == "Tisch {nn}"


def test_unknown_language_falls_back_to_english():
    assert Strings(None).for_language("bg")["results_open"] == "Read the prologue"


def test_broken_instance_file_keeps_last_good(tmp_path):
    root = _instance(tmp_path, {"en": {"results_title": "One"}})
    s = Strings(root)
    assert s.for_language("en")["results_title"] == "One"
    f = root / "content" / "guest-view" / "strings.json"
    f.write_text("{broken", encoding="utf-8")
    os.utime(f, (1, 1))
    assert s.for_language("en")["results_title"] == "One"


def test_instance_edit_is_read_without_restart(tmp_path):
    root = _instance(tmp_path, {"en": {"results_title": "One"}})
    s = Strings(root)
    s.for_language("en")
    f = root / "content" / "guest-view" / "strings.json"
    f.write_text(json.dumps({"en": {"results_title": "Two"}}), encoding="utf-8")
    os.utime(f, (2, 2))
    assert s.for_language("en")["results_title"] == "Two"
