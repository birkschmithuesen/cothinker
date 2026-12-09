# CoThinker — InScribe production surface: acceptance of issue #347
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Per phase, the monitor shows the act bar, the terms and the questions of
each group, and the interview phase offers the record button.

R1 one card per expected group, no extra card
R2 the card's act text is `Act n/7 · <name>` for that group's phase
R3 the bar has 7 segments: done for i<n, current for i=n, open for i>n
R4 the card's terms are exactly that group's terms
R5 the card's questions are exactly that group's questions, in order
R6 chat/state offers the record button in `interviews` and nowhere else,
   and the page carries #interview labelled "Start interview"
R7 the card's interview lines are exactly that group's interviews
   ("<name> <short> · <short>"), from the interviews phase on, none before

Each mutant breaks exactly one rule and must fire only that rule.

python3 -m pytest -q surfaces/inscribe_production/tests/test_monitor_acceptance.py
"""
from __future__ import annotations

import re
from html.parser import HTMLParser
from typing import Mapping, Sequence

import pytest
from fastapi.testclient import TestClient

from surfaces.inscribe_production import app as app_module
from surfaces.inscribe_production import dashboard, fixture
from surfaces.inscribe_production.listen_offer import ListenOffer, previous_application

PHASES = ["terms", "questions", "interviews", "frame", "selection", "cards", "script"]
NAMES = ["Terms", "Questions", "Interviews", "Frame", "Interview Selection", "Scene Cards", "Stage Script"]
TOTAL = 7
OPERATOR = "operator-token"


class _Monitor(HTMLParser):
    """Cards of the monitor: act text, bar classes, terms, questions."""

    def __init__(self):
        super().__init__()
        self.cards: dict[str, dict] = {}
        self.order: list[str] = []
        self._card = None
        self._field = None
        self._section = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        cls = a.get("class") or ""
        if tag == "li" and cls == "monitor-card":
            self._card = {"act": "", "bar": [], "terms": [], "questions": [], "interviews": []}
            self.cards[a["data-group"]] = self._card
            self.order.append(a["data-group"])
        elif self._card is None:
            return
        elif tag == "p" and cls == "monitor-act":
            self._field = "act"
        elif tag == "li" and cls in ("done", "current", "open"):
            self._card["bar"].append(cls)
        elif tag == "section":
            self._section = cls
        elif tag == "p" and self._section == "monitor-terms":
            self._field = "terms"
        elif tag == "li" and self._section == "monitor-questions":
            self._field = "question"
        elif tag == "li" and self._section == "monitor-interviews":
            self._card["interviews"].append("")
            self._field = "interview"

    def handle_endtag(self, tag):
        if tag in ("p", "li"):
            self._field = None
        if tag == "section":
            self._section = None

    def handle_data(self, data):
        if self._card is None or self._field is None:
            return
        if self._field == "act":
            self._card["act"] += data
        elif self._field == "terms":
            self._card["terms"] = [t for t in data.split(", ") if t]
        elif self._field == "question":
            self._card["questions"].append(data)
        elif self._field == "interview":
            self._card["interviews"][-1] += data


def check_monitor(html: str, expected: Mapping[str, Mapping]) -> list[str]:
    parser = _Monitor()
    parser.feed(html)
    out = []
    if sorted(parser.order) != sorted(expected) or len(parser.order) != len(set(parser.order)):
        out.append(f"R1 cards {parser.order} != groups {sorted(expected)}")
    for group_id, want in expected.items():
        card = parser.cards.get(group_id)
        if card is None:
            continue
        n = want["number"]
        if card["act"].strip() != f"Act {n}/{TOTAL} · {want['name']}":
            out.append(f"R2 {group_id}: act {card['act']!r}")
        bar = ["done" if i < n else "current" if i == n else "open" for i in range(1, TOTAL + 1)]
        if card["bar"] != bar:
            out.append(f"R3 {group_id}: bar {card['bar']}")
        if card["terms"] != list(want["terms"]):
            out.append(f"R4 {group_id}: terms {card['terms']}")
        if card["questions"] != list(want["questions"]):
            out.append(f"R5 {group_id}: questions {card['questions']}")
        lines = [" ".join(x.split()) for x in card["interviews"]]
        if lines != list(want["interviews"]):
            out.append(f"R7 {group_id}: interviews {lines}")
    return out


def check_record_offer(client, token: str, phase_id: str, phase_ids: Sequence[str]) -> list[str]:
    assert client.post(f"/g/{token}/chat/phase", json={"confirmed": True, "phase": phase_id}).status_code == 200
    out = []
    offered = client.get(f"/g/{token}/chat/state").json()["interview_knopf"]
    if offered is not (phase_id == "interviews"):
        out.append(f"R6 {phase_id}: interview_knopf {offered}")
    page = client.get(f"/g/{token}/").text
    if not re.search(r'<button type="button" id="interview"[^>]*>\s*Start interview</button>', page):
        out.append(f"R6 {phase_id}: no #interview labelled Start interview")
    return out


# -- fixtures -------------------------------------------------------------------

def _interview_line(iv):
    shorts = [f["short"] for f in iv["findings"] if f.get("short")]
    return " ".join(f"{iv['name']} {' · '.join(shorts)}".split())


def _expected(group_id, phase, data):
    upto = PHASES.index(phase)
    return {"number": upto + 1, "name": NAMES[upto],
            "terms": data["terms"],
            "questions": data["questions"] if upto >= PHASES.index("questions") else [],
            "interviews": ([_interview_line(iv) for iv in data["interviews"]]
                           if upto >= PHASES.index("interviews") else [])}


@pytest.fixture
def board(make_host):
    host = make_host()
    groups = {gid: host.start_group(gid, f"tok-{gid}", language="en") for gid in ("group-a", "group-b")}
    return host, groups, fixture.load()


def _monitor(host, board_groups, data, phase_a):
    phase_b = PHASES[(PHASES.index(phase_a) + 1) % len(PHASES)]
    expected = {}
    for gid, phase in (("group-a", phase_a), ("group-b", phase_b)):
        board_groups[gid].runtime.advance(phase, "test")
        fixture.seed(board_groups[gid], phase, data[gid])
        expected[gid] = _expected(gid, phase, data[gid])
    html = TestClient(dashboard.create_app(host)).get(f"/dashboard/{OPERATOR}").text
    return html, expected


def _rules(violations):
    return sorted({v.split()[0] for v in violations})


# -- the acceptance -----------------------------------------------------------------

@pytest.mark.parametrize("phase", PHASES)
def test_monitor_shows_each_group_per_phase(board, phase):
    host, groups, data = board
    html, expected = _monitor(host, groups, data, phase)
    assert check_monitor(html, expected) == []


@pytest.mark.parametrize("phase", PHASES)
def test_interview_phase_offers_the_record_button(make_host, phase):
    host = make_host()
    host.start_group("group-a", "tok-a", language="en")
    client = TestClient(app_module.create_app(host))
    assert check_record_offer(client, "tok-a", phase, PHASES) == []


# -- single-rule mutants --------------------------------------------------------------

def _first_and_second(pattern, html):
    found = re.findall(pattern, html, flags=re.S)
    assert len(found) >= 2
    return found[0], found[1]


def test_mutant_card_removed_fires_r1_only(board):
    host, groups, data = board
    html, expected = _monitor(host, groups, data, "interviews")
    cut = re.sub(r'<li class="monitor-card" data-group="group-b".*?</details></li>', "", html, flags=re.S)
    assert _rules(check_monitor(cut, expected)) == ["R1"]


def test_mutant_terms_swapped_fires_r4_only(board):
    host, groups, data = board
    html, expected = _monitor(host, groups, data, "interviews")
    a, b = _first_and_second(r'<section class="monitor-terms">.*?</section>', html)
    swapped = html.replace(a, "\0").replace(b, a).replace("\0", b)
    assert _rules(check_monitor(swapped, expected)) == ["R4"]


def test_mutant_questions_reordered_fires_r5_only(board):
    host, groups, data = board
    html, expected = _monitor(host, groups, data, "interviews")
    q = data["group-a"]["questions"]
    block = "".join(f'<li value="{n}">{x}</li>' for n, x in enumerate(q, 1))
    mutated = html.replace(block, "".join(f'<li value="{n}">{x}</li>' for n, x in enumerate(reversed(q), 1)), 1)
    assert mutated != html
    assert _rules(check_monitor(mutated, expected)) == ["R5"]


def test_mutant_bar_from_the_other_phase_fires_r3_only(board):
    host, groups, data = board
    html, expected = _monitor(host, groups, data, "interviews")
    a, b = _first_and_second(r'<ol class="monitor-bar".*?</ol>', html)
    assert _rules(check_monitor(html.replace(a, b, 1), expected)) == ["R3"]


def test_mutant_act_text_from_the_other_phase_fires_r2_only(board):
    host, groups, data = board
    html, expected = _monitor(host, groups, data, "interviews")
    a, b = _first_and_second(r'<p class="monitor-act">.*?</p>', html)
    assert _rules(check_monitor(html.replace(a, b, 1), expected)) == ["R2"]


def test_mutant_extra_current_segment_fires_r3_only(board):
    host, groups, data = board
    html, expected = _monitor(host, groups, data, "interviews")
    mutated = html.replace('<li class="open"></li>', '<li class="current"></li>', 1)
    assert _rules(check_monitor(mutated, expected)) == ["R3"]


def test_mutant_interviews_swapped_fires_r7_only(board):
    host, groups, data = board
    html, expected = _monitor(host, groups, data, "interviews")
    a, b = _first_and_second(r'<section class="monitor-interviews">.*?</section>', html)
    swapped = html.replace(a, "\0").replace(b, a).replace("\0", b)
    assert _rules(check_monitor(swapped, expected)) == ["R7"]


def test_mutant_interviews_dropped_fires_r7_only(board):
    host, groups, data = board
    html, expected = _monitor(host, groups, data, "frame")
    cut = re.sub(r'<section class="monitor-interviews">.*?</section>', "", html, count=1, flags=re.S)
    assert cut != html
    assert _rules(check_monitor(cut, expected)) == ["R7"]


def _offer_violations(make_host, offer):
    host = make_host()
    host.start_group("group-a", "tok-a", language="en")
    client = TestClient(app_module.create_app(host, listen_offer=offer))
    return {phase: _rules(check_record_offer(client, "tok-a", phase, PHASES)) for phase in PHASES}


def test_mutant_offer_in_phase_two_fires_r6_for_phase_two_only(make_host):
    offer = lambda n: ListenOffer(interview=True) if n == 2 else previous_application(n)  # noqa: E731
    got = _offer_violations(make_host, offer)
    assert {p: r for p, r in got.items() if r} == {"questions": ["R6"]}


def test_mutant_never_offered_fires_r6_for_phase_three_only(make_host):
    offer = lambda n: ListenOffer() if n == 3 else previous_application(n)  # noqa: E731
    got = _offer_violations(make_host, offer)
    assert {p: r for p, r in got.items() if r} == {"interviews": ["R6"]}
