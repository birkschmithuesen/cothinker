# CoThinker — tests for plugins/quote_pick/pick.py (issue #380)
"""python3 -m pytest -q plugins/quote_pick/tests/test_quote_pick.py

One rule per test. The verbatim test is the mutation-killing test the issue
asks for: a paraphrase must be dropped, and dropped *as* not verbatim."""
from __future__ import annotations

from plugins.quote_pick.pick import Unit, fallback, rank, sentence_spans, units, verify

LAKE = "We met here every summer as children. The lake should stay open for everyone."


def words(n: int) -> str:
    """A sentence of exactly n words."""
    return " ".join(["word"] * (n - 1) + ["end."])


def test_sentences_are_split_after_end_punctuation():
    assert [LAKE[a:b] for a, b in sentence_spans(LAKE)] == [
        "We met here every summer as children.", "The lake should stay open for everyone."]


def test_paraphrase_is_dropped_as_not_verbatim():
    assert verify("The lake must stay open to everybody.", LAKE) == "not_verbatim"


def test_verbatim_fragment_is_dropped_as_not_whole_sentence():
    assert verify("should stay open for everyone.", LAKE) == "not_whole_sentence"


def test_whole_sentence_is_accepted_with_its_exact_span():
    unit = verify("The lake should stay open for everyone.", LAKE)
    assert (unit.start, unit.end, unit.first, unit.last) == (38, 77, 1, 1)


def test_two_adjacent_sentences_form_one_unit():
    unit = verify(LAKE, LAKE)
    assert (unit.first, unit.last) == (0, 1)


def test_three_sentences_are_not_one_unit():
    text = "One two three four five. Six seven eight nine ten. Eleven twelve thirteen fourteen fifteen."
    assert verify(text, text) == "not_whole_sentence"


def test_verification_ignores_typographic_quotes_and_case():
    assert isinstance(verify("“the LAKE should stay open for everyone.”", LAKE), Unit)


def test_four_words_are_too_short():
    text = f"{words(4)} {words(9)}"
    assert verify(words(4), text) == "too_short"


def test_five_words_are_enough():
    text = f"{words(5)} {words(30)}"
    assert isinstance(verify(words(5), text), Unit)


def test_twenty_five_words_are_allowed():
    text = f"{words(25)} {words(30)}"
    assert isinstance(verify(words(25), text), Unit)


def test_twenty_six_words_are_too_long():
    text = f"{words(26)} {words(30)}"
    assert verify(words(26), text) == "too_long"


def test_units_keep_only_units_within_bounds():
    text = f"{words(4)} {words(26)}"
    assert units(text) == []


def test_fallback_picks_the_longest_unit_within_bounds():
    a, b, c = words(22), words(8), words(12)
    unit = fallback(f"{a} {b} {c}")
    assert unit.text == a


def test_fallback_breaks_a_length_tie_by_the_earlier_unit():
    a, b = words(9), words(9)
    text = f"{a} {words(30)} {b}"
    assert fallback(text).start == 0


def test_fallback_keeps_a_five_word_unit():
    assert fallback(words(5)).text == words(5)


def test_fallback_keeps_a_twenty_five_word_unit():
    assert fallback(words(25)).text == words(25)


def test_fallback_without_any_unit_in_bounds_is_none():
    assert fallback(words(3)) is None


def test_rank_prefers_higher_relevance_over_length():
    short, long_ = Unit(0, 10, 0, 0, words(6)), Unit(11, 40, 1, 1, words(20))
    assert rank([(long_, 3), (short, 5)]) is short


def test_rank_breaks_a_relevance_tie_by_length():
    short, long_ = Unit(0, 10, 0, 0, words(6)), Unit(11, 40, 1, 1, words(20))
    assert rank([(short, 4), (long_, 4)]) is long_


def test_rank_of_nothing_is_none():
    assert rank([]) is None


import json

import pytest

from plugins.quote_pick.reply import REPLY_SCHEMA, parse_reply, system_prompt, user_prompt


def test_reply_is_parsed_into_text_and_relevance():
    raw = json.dumps({"candidates": [{"text": "A b c d e.", "relevance": 4}]})
    assert parse_reply(raw) == [("A b c d e.", 4)]


def test_reply_relevance_is_clamped_to_one_to_five():
    raw = json.dumps({"candidates": [{"text": "x", "relevance": 9}, {"text": "y", "relevance": 0}]})
    assert [r for _, r in parse_reply(raw)] == [5, 1]


def test_reply_without_a_candidates_list_is_an_error():
    with pytest.raises(ValueError):
        parse_reply(json.dumps({"quote": "x"}))


def test_every_configured_criterion_reaches_the_prompt():
    prompt = system_prompt("en", ["Speaks about the future", "Names a place"], min_words=5, max_words=25)
    assert "- Speaks about the future" in prompt and "- Names a place" in prompt


def test_prompt_states_the_configured_word_bounds():
    prompt = system_prompt("en", ["c"], min_words=6, max_words=20)
    assert "between 6 and 20 words" in prompt


def test_unknown_language_falls_back_to_the_english_prompt():
    assert system_prompt("fr", ["c"], min_words=5, max_words=25) == system_prompt("en", ["c"], min_words=5, max_words=25)


def test_user_prompt_carries_question_and_transcript():
    assert json.loads(user_prompt("Q?", "T.")) == {"question": "Q?", "transcript": "T."}


def test_reply_schema_requires_text_and_relevance():
    item = REPLY_SCHEMA["properties"]["candidates"]["items"]
    assert item["required"] == ["text", "relevance"]
