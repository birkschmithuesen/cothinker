# tests/test_parity_extract.py
import copy

import pytest

from tools.parity import extract
from tools.parity.vocab import UNEXPRESSIBLE

DOC = {"facts": {"phone.panel": {"surface": "phone", "type": "enum", "values": ["board", "now"]},
                 "phone.goodbye": {"surface": "phone", "type": "bool"},
                 "phone.rings": {"surface": "phone", "type": "count"}},
       "events": {"ev.seat.refused": {"surface": "phone", "dir": "s2c", "facts": ["reason"],
                                      "reason": ["busy", "reclaimed"]},
                  "ev.desk.control": {"surface": "odesk", "dir": "c2s", "facts": ["action"]}}}
FACTS = {"phone.panel": "board", "phone.goodbye": False, "phone.rings": 2}
EVENTS = [{"name": "ev.seat.refused", "dir": "s2c", "n": 1, "reason": "busy"},
          {"name": "ev.unmapped", "dir": "s2c", "n": 3, "raw_type": "seat_status"}]


def case(facts=None, events=None):
    return extract.check_extracted("phone", FACTS if facts is None else facts,
                                   EVENTS if events is None else events, DOC)


def test_good_extraction():
    assert case() == set()
    assert case(facts={**FACTS, "phone.rings": UNEXPRESSIBLE}) == set()


CASES = [
    ("E-declared", lambda: case(facts={**FACTS, "phone.extra": "x"})),
    ("E-complete", lambda: case(facts={k: v for k, v in FACTS.items() if k != "phone.goodbye"})),
    ("E-typed", lambda: case(facts={**FACTS, "phone.panel": "zzz"})),
    ("E-event-known", lambda: case(events=[{"name": "ev.nope", "dir": "s2c", "n": 1}])),
    ("E-no-text", lambda: case(events=[{"name": "ev.seat.refused", "dir": "s2c", "n": 1,
                                        "reason": "Somebody Else Has It"}])),
]


@pytest.mark.parametrize("rule, run", CASES, ids=[c[0] for c in CASES])
def test_each_rule_fails_alone(rule, run):
    assert run() == {rule}


def test_unmapped_needs_identifier_raw_type():
    assert case(events=[{"name": "ev.unmapped", "dir": "s2c", "n": 1, "raw_type": "Free Text"}]) == {"E-no-text"}


def test_blank_has_every_declared_fact():
    assert extract.blank(DOC, "phone") == {k: UNEXPRESSIBLE for k in FACTS}
