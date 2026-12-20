# CoThinker — InScribe production surface: the text tables are complete in English
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q surfaces/inscribe_production/tests/test_page_text.py"""
from __future__ import annotations

import re
import string
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
TEXT = tomllib.loads((REPO / "surfaces" / "inscribe_production" / "page-text.toml").read_text(encoding="utf-8"))
TEMPLATE = tomllib.loads((REPO / "templates" / "inscribe" / "template.toml").read_text(encoding="utf-8"))
PRODUCTION_PHASES = [p["id"] for p in TEMPLATE["phases"] if p["format"] == "production"]

# Values that are the same word in both languages.
SAME_IN_BOTH = {
    ("page", "tab_chat"), ("page", "tab_cothinker"),
    ("chat", "interview_pause"), ("js_chat", "interview_pause"),
    ("js_selection", "card_yes"), ("script", "downloads"),
    ("workbench", "interview_short"), ("monitor", "no_model"),
    ("js_chat", "sprache_text"), ("js_chat", "uhr"),
    ("js_effects", "naechste_phase"), ("workbench", "interview_fallback"),
    ("monitor", "ticker_link"),
    ("monitor", "no_time"), ("monitor", "title"), ("monitor", "ticker_title"),
    ("monitor", "log"), ("monitor", "setting"),
    ("phase_complete", "interviews"),
}
GERMAN = re.compile(r"Zuh(oe|ö)ren|H(oe|ö)rt|Beenden|aufnehmen|Handy|bitte|nicht|noch|Gruppe|Seite|Rueckgaengig|Abkürzung|Schließen")

NEW_KEYS = {
    "phase_intro": {"head", "needs", "offer"},
    "phase_needs": set(PRODUCTION_PHASES),
    "phase_suggestion": set(PRODUCTION_PHASES),
    "workbench": {"hint", "empty", "interview_short", "interview_fallback", "place", "time",
                  "cast", "scenes", "card", "guide_label", "guide_link"},
    "script": {"heading", "empty", "downloads", "scenes", "where_we_are", "print_hint",
               "edit_heading", "edit_hint", "edit_save", "edit_finalise", "edit_finalised", "edit_saved", "edit_error"},
    "guide": {"title", "chat_head", "opening", "questions", "closing", "empty", "back"},
    "monitor": {"heading", "as_of", "ticker_link", "act", "setting", "story", "core_theme", "main_conflict", "characters", "interviews", "terms", "questions", "sorting",
                "log", "recordings", "none", "status_done", "status_running", "summaries", "scenes",
                "last_activity", "call_columns", "no_calls", "bots", "bot_columns",
                "no_model", "nothing_yet", "no_groups", "ticker_heading", "ticker_empty", "interview_mode",
                "date_time", "last_update", "next_update", "stuck", "tech_ok", "tech_suspect", "just_now", "minutes_ago", "no_time",
                "title", "ticker_title", "attention", "failed_one", "failed_many"},
}


def _fields(value: str) -> set[str]:
    return {name for _, name, _, _ in string.Formatter().parse(value) if name}


def test_every_german_key_has_an_english_value():
    missing = [f"{sec}.{key}" for sec, vals in TEXT["de"].items() for key in vals
               if key not in TEXT.get("en", {}).get(sec, {})]
    assert missing == []


def test_english_and_german_tables_have_the_same_keys():
    de = {(s, k) for s, v in TEXT["de"].items() for k in v}
    en = {(s, k) for s, v in TEXT["en"].items() for k in v}
    assert de == en


def test_english_values_are_not_the_german_ones():
    same = [f"{sec}.{key}" for sec, vals in TEXT["de"].items() for key, value in vals.items()
            if (sec, key) not in SAME_IN_BOTH and TEXT["en"][sec][key] == value]
    assert same == []


def test_no_known_german_word_in_the_english_table():
    hits = [f"{sec}.{key}" for sec, vals in TEXT["en"].items() for key, value in vals.items()
            if GERMAN.search(value)]
    assert hits == []


def test_english_values_keep_the_format_fields_of_the_german_ones():
    differ = [f"{sec}.{key}" for sec, vals in TEXT["de"].items() for key, value in vals.items()
              if _fields(value) != _fields(TEXT["en"][sec][key])]
    assert differ == []


def test_new_sections_exist_in_both_languages_with_exactly_their_keys():
    for language in ("de", "en"):
        for section, keys in NEW_KEYS.items():
            assert set(TEXT[language][section]) == keys, (language, section)
        assert {"tab_workbench", "tab_script"} <= set(TEXT[language]["page"]), language


def test_interview_labels_follow_the_original_english_wording():
    en = TEXT["en"]
    assert en["chat"]["interview_on"] == "Start interview"
    assert en["js_chat"]["interview_an"] == "Start interview"
    assert en["js_chat"]["interview_weiter"] == "▶ Continue"
    assert en["js_chat"]["interview_fremd"] == "Interview open · this phone isn't recording"
    assert en["page"]["tab_workbench"] == "Workbench"
    assert en["page"]["tab_script"] == "Script"


# ae/oe/ue transcriptions the new German values must not use (real umlauts instead)
TRANSCRIBED = re.compile(r"\b(fuer|fuers|hoert|zurueck|Gross|woertlich|naechste|ueberarbeitet|fuehrt|schaerfen)\b")
NEW_GERMAN = [("phase_intro", "offer"), ("cothinker", "questions_heading"),
              ("cothinker", "questions_empty"), ("cothinker", "questions_open"),
              ("workbench", "guide_label"), ("workbench", "guide_link"),
              ("script", "where_we_are"), ("script", "print_hint")]


def test_cothinker_questions_overview_words_exist_in_both_languages():
    for language in ("de", "en"):
        assert {"questions_heading", "questions_empty", "questions_open"} <= set(TEXT[language]["cothinker"])


def test_new_german_values_use_real_umlauts():
    values = [TEXT["de"][s][k] for s, k in NEW_GERMAN]
    values += list(TEXT["de"]["phase_suggestion"].values()) + list(TEXT["de"]["guide"].values())
    assert [v for v in values if TRANSCRIBED.search(v)] == []


def test_room_check_countdown_follows_the_original_english_wording():
    assert TEXT["en"]["js_chat"]["kal_stille"] == "Stay quiet — {s} s left, measuring the room …"
