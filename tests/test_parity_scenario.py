# tests/test_parity_scenario.py
"""Scenario rules (design section 5): each rule fails alone."""
import copy

import pytest

from tools.parity import scenario

ROWS = {"M-odesk-mic-gate-dash": "odesk", "M-phone-login-mic-allowed": "phone", "M-wall-empty": "wall"}
LINES = {"intro-short-1"}


def minimal() -> dict:
    return {"schema": scenario.SCHEMA, "id": "demo", "title": "t", "domain": "workshop",
            "tables": ["01"], "browser_seats": {"01": [1]}, "surfaces": ["phone", "odesk"],
            "steps": [
                {"id": "open", "do": "cue", "cue": "0b", "expect": {"odesk": ["M-odesk-mic-gate-dash"]}},
                {"id": "p1", "do": "join", "table": "01", "seat": 1, "mic": "allowed",
                 "expect": {"phone": ["M-phone-login-mic-allowed"]}},
                {"id": "s1", "do": "say", "table": "01", "seat": 1, "line": "intro-short-1"},
                {"id": "w", "do": "wait", "until": "settle"}]}


def check(doc, stem="demo"):
    return scenario.validate(doc, stem=stem, rows=ROWS, lines=LINES)


def broken(fn):
    def make():
        doc = copy.deepcopy(minimal())
        fn(doc)
        return doc
    return make


CASES = [
    ("S-schema", broken(lambda d: d.update(schema="x/1"))),
    ("S-id-file", broken(lambda d: d.update(id="other"))),
    ("S-domain", broken(lambda d: d.update(domain="theatre"))),
    ("S-surfaces", broken(lambda d: d["surfaces"].append("kitchen"))),
    ("S-tables", broken(lambda d: d.update(browser_seats={"02": [1]}))),
    ("S-step-id-unique", broken(lambda d: d["steps"][1].update(id="open"))),
    ("S-action-known", broken(lambda d: d["steps"][3].update(do="phase"))),
    ("S-action-fields", broken(lambda d: d["steps"][1].pop("mic"))),
    ("S-value", broken(lambda d: d["steps"][1].update(mic="maybe"))),
    ("S-line-known", broken(lambda d: d["steps"][2].update(line="nope"))),
    ("S-expect-surface", broken(lambda d: d["steps"][0].update(expect={"wall": ["M-wall-empty"]}))),
    ("S-expect-row", broken(lambda d: d["steps"][0].update(expect={"odesk": ["M-nope"]}))),
]


def test_minimal_is_valid():
    assert check(minimal()) == set()


@pytest.mark.parametrize("rule, make", CASES, ids=[c[0] for c in CASES])
def test_each_rule_fails_alone(rule, make):
    assert check(make()) == {rule}


def test_parse_keeps_args_and_expect():
    s = scenario.parse(minimal())
    assert s.steps[1].do == "join" and s.steps[1].args == {"table": "01", "seat": 1, "mic": "allowed"}
    assert s.steps[0].expect == {"odesk": ("M-odesk-mic-gate-dash",)}
    assert s.browser_seats == {"01": (1,)}


def test_wait_needs_seconds_or_known_until():
    doc = minimal()
    doc["steps"][3] = {"id": "w", "do": "wait", "seconds": 2}
    assert check(doc) == set()
    doc["steps"][3] = {"id": "w", "do": "wait", "until": "forever"}
    assert check(doc) == {"S-value"}


def test_surface_variant_suffix_is_accepted():
    doc = minimal()
    doc["surfaces"].append("tdesk:views")
    assert check(doc) == set()
    doc["surfaces"].append("kitchen:views")
    assert check(doc) == {"S-surfaces"}


def test_speech_fixture_has_the_keys_scenarios_use():
    lines = scenario.speech_lines()
    assert {"intro-short-1", "answer-short-1", "unknown-voice-1"} <= set(lines)
    assert all(isinstance(v, str) and v for v in lines.values())
