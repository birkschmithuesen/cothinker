# CoThinker — end-to-end test for the Reflect template (issue #51)
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Replays one invented session through the session host (`gateway/consumer.py`,
via `consumer_harness.run_consumer`) and checks that each of Reflect's twelve
blocks (ADR 0010, `docs/architecture/target.md` §6) produced output.

LEAK GUARD: every fixture under `tests/fixtures/reflect/` is invented. The
transcript is an imaginary conversation about planning a community garden
workday; it names no real project, meeting or person of this repository.
"""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

import pytest

from consumer_harness import run_consumer

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "reflect"
SESSION_FIXTURE = FIXTURES / "synthetic-session.jsonl"
ACTIONS_FIXTURE = FIXTURES / "actions.jsonl"

PARTICIPANTS = ["Mara", "Jonah"]

# The one agenda item set for the timer block; the project folder has no
# `agenda.md` of its own, so this is written by the test itself (not a
# named fixture: it carries no speech, only two item labels and budgets).
AGENDA_MD = """Dauer: 30 min
- [ ] Begruessung (5 min)
- [ ] Beetplanung (10 min)
"""

# The fake worker's one canned reply (`FAKE_WORKER_REPLY`, JSON-reply mode):
# one item per minutes list, plus the three `buehne` actions that reach
# mirroring-coach (`mirror`), topics (`topic`) and knowledge-link (`links`).
VERLAUF_TEXT = "Die Gruppe sammelt Ideen zum Gemeinschaftsgarten."
AUFGABE_TEXT = "Mara bereitet die Beetplaene vor."
MIRROR_TEXT = "Robo verfolgt die Planung des Gartentags."
TOPIC_TITLE = "Beetplanung"
TOPIC_MARKDOWN = "Die Gruppe plant neue Hochbeete."
LINK_FILE = "garten-plan"
LINK_LABEL = "Plan"

FAKE_REPLY = "```json\n" + json.dumps({
    "verlauf": [VERLAUF_TEXT],
    "entscheidungen": [],
    "aufgaben": [AUFGABE_TEXT],
    "offene_fragen": [],
    "buehne": [
        {"action": "mirror", "text": MIRROR_TEXT},
        {"action": "topic", "title": TOPIC_TITLE, "markdown": TOPIC_MARKDOWN},
        {"action": "links", "items": [{"file": LINK_FILE, "label": LINK_LABEL}]},
    ],
}, ensure_ascii=False) + "\n```"


def _load_finals() -> list[str]:
    lines = SESSION_FIXTURE.read_text(encoding="utf-8").splitlines()
    return [json.loads(line)["text"] for line in lines if line.strip()]


@pytest.fixture(scope="module")
def session(tmp_path_factory):
    """Replays the fixture session once; every test reads the same run."""
    tmp_path = tmp_path_factory.mktemp("reflect-e2e")
    day = date.today().isoformat()
    session_name = f"{day}-smoke-test"      # consumer_harness hardcodes --title "Smoke Test"

    def seed(project: Path) -> None:
        session_dir = project / "sessions" / session_name
        session_dir.mkdir(parents=True)
        (session_dir / "agenda.md").write_text(AGENDA_MD, encoding="utf-8")

    # The stage's action spool (gateway/actions_reader.py): named after the
    # session folder, independent of the project/vault paths above.
    spool_dir = tmp_path / "spool"
    spool_session_dir = spool_dir / session_name
    spool_session_dir.mkdir(parents=True)
    (spool_session_dir / "actions.jsonl").write_text(
        ACTIONS_FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")

    run = run_consumer(
        tmp_path, finals=_load_finals(), seed=seed, wait_for_worker_turns=1,
        extra_args=["--participants", ",".join(PARTICIPANTS),
                   "--spool-dir", str(spool_dir)],
        env_extra={
            "FAKE_WORKER_REPLY": FAKE_REPLY,
            # The decider (decisions-tasks-questions block) runs with the
            # deterministic, network-free backend; condense is forced to
            # run with no LLM client (no Infomaniak key), whatever the
            # outer environment happens to carry.
            "COTHINKER_DECIDER": "fake",
            "INFOMANIAK_API_KEY": "",
        })
    assert run.returncode == 0 and not run.timed_out, run.log
    return run


def _events(run) -> list[dict]:
    path = run.session_dir / "stage-events.jsonl"
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()]


def _themen_section(text: str) -> str:
    start = text.index("## Themen")
    end = text.index("## Rohtranskript")
    return text[start:end]


def _block_state(run, block_id: str, name: str) -> dict:
    path = run.session_dir / ".blocks" / block_id / name
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def test_raw_transcript_identical_to_input(session):
    for text in _load_finals():
        assert text in session.protocol_text


def test_minutes_has_four_sections(session):
    text = session.protocol_text
    for heading in ("### Beschl\u00fcsse", "### Aufgaben", "### Offene Fragen",
                    "## Themen"):
        assert heading in text, text


# -------------------------------------------- one check per Reflect block
def _check_capture_bullets(session):
    # capture-bullets parses the reply into bullets; a filed `notiz` entry
    # is the one externally visible trace of a successful parse.
    assert f"[notiz] {VERLAUF_TEXT}" in session.protocol_text


def _check_topics(session):
    # topics (gateway/consumer.py logic, not a registered block) opens a
    # new topic block in the protocol the moment the agent proposes one.
    themen = _themen_section(session.protocol_text)
    assert re.search(r"### \d\d:\d\d.*" + re.escape(TOPIC_TITLE), themen)


def _check_decisions_tasks_questions(session, day):
    # the level-1 decider (COTHINKER_DECIDER=fake): one answer line per
    # finished block, written to decisions-<day>.jsonl in the session.
    path = session.session_dir / f"decisions-{day}.jsonl"
    assert path.is_file(), list(session.session_dir.iterdir())
    lines = [l for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert lines, "no decider answer was written"


def _check_condense(session):
    # The `condense` block starts with no LLM configured (no Infomaniak
    # key) and traces that fact immediately -- the one signal reachable
    # today; see the FRAGE in the task's closing report about the block's
    # topic-open trigger never actually firing in this wiring.
    names = {e.get("event") for e in _events(session)}
    assert "condense_no_llm" in names


def _check_minutes_document(session):
    # minutes-document renders the entries into the protocol file; a
    # second, differently-tagged entry lands correctly beside the first.
    assert f"[aufgabe] {AUFGABE_TEXT}" in session.protocol_text


def _check_mirroring_coach(session):
    assert (session.stage_json or {}).get("mirror") == MIRROR_TEXT


def _check_knowledge_link(session):
    links = (session.stage_json or {}).get("links") or []
    assert {"file": LINK_FILE, "label": LINK_LABEL} in links


def _check_timer(session):
    agenda = (session.stage_json or {}).get("agenda") or {}
    assert agenda.get("total") == 2
    assert agenda.get("current_text")


def _check_speaker_queue(session):
    # Two taps (tests/fixtures/reflect/actions.jsonl) move the round from
    # Mara to Jonah and wrap back to Mara.
    agenda = (session.stage_json or {}).get("agenda") or {}
    assert agenda.get("people") == PARTICIPANTS
    assert agenda.get("speaker") == PARTICIPANTS[0]


def _check_speaking_share(session):
    # speaking-share's `share:room` view intent is rendered by
    # gateway/stage_surface.py's `share` region straight into
    # buehne.json["share"] (the legacy sink this test once checked for a
    # "no handler" log line was deleted in be4109bb, ADR 0018).
    share = (session.stage_json or {}).get("share") or {}
    assert "shares" in share


def _check_status_line(session):
    status = (session.stage_json or {}).get("status") or {}
    assert status.get("text")


def _check_graph(session):
    # The block's own persisted history is one signal; the second is that
    # its `graph:session` view intent now reaches buehne.json["session_graph"]
    # via gateway/stage_surface.py's `graph` region (the legacy sink this
    # test once checked for a "no handler" log line was deleted in
    # be4109bb, ADR 0018).
    state = _block_state(session, "graph", "topics.json")
    history = state.get("history") or []
    assert any(TOPIC_TITLE in str(row.get("title", "")) for row in history)
    session_graph = (session.stage_json or {}).get("session_graph") or {}
    assert session_graph


_CHECKS = {
    "capture-bullets": lambda s, day: _check_capture_bullets(s),
    "topics": lambda s, day: _check_topics(s),
    "decisions-tasks-questions": lambda s, day: _check_decisions_tasks_questions(s, day),
    "condense": lambda s, day: _check_condense(s),
    "minutes-document": lambda s, day: _check_minutes_document(s),
    "mirroring-coach": lambda s, day: _check_mirroring_coach(s),
    "knowledge-link": lambda s, day: _check_knowledge_link(s),
    "timer": lambda s, day: _check_timer(s),
    "speaker-queue": lambda s, day: _check_speaker_queue(s),
    "speaking-share": lambda s, day: _check_speaking_share(s),
    "status-line": lambda s, day: _check_status_line(s),
    "graph": lambda s, day: _check_graph(s),
}


@pytest.mark.parametrize("block_id", list(_CHECKS))
def test_block_produced_output(session, block_id):
    _CHECKS[block_id](session, date.today().isoformat())
