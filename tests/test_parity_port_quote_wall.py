# tests/test_parity_port_quote_wall.py
"""ADR 0035 rule 4 for the quote wall: the generated scenarios, the target that runs them against
the real host with fakes only, and what the listed combinations record."""
import itertools
import json
import threading

import pytest

pytest.importorskip("allpairspy", reason="allpairspy (requirements-dev.txt) not installed")

from tools.parity import baseline, extract, generate, matrix, runner, scenario  # noqa: E402
from tools.parity.targets.port_quote_wall import PortQuoteWallTarget  # noqa: E402

DOC = matrix.load()
PROFILE = generate.load_profile("quote-wall", "example")
DECL = generate.declared(PROFILE)
LISTED = {e["name"] for e in PROFILE["listed"]}


def test_every_pair_of_free_variant_values_is_in_a_generated_scenario():
    free = {n: [v for v in s["values"] if v not in s.get("listed_only", [])] for n, s in DECL}
    free = {n: vs for n, vs in free.items() if len(vs) > 1}
    seen = {(a, x, b, y) for sc in generate.pairwise(DECL)
            for (a, b) in itertools.combinations(sorted(free), 2) for x, y in [(sc[a], sc[b])]}
    want = {(a, x, b, y) for a, b in itertools.combinations(sorted(free), 2) for x in free[a] for y in free[b]}
    assert want - seen == set()


def test_the_issue_combinations_are_listed():
    assert LISTED >= {"off-topic-talk-fallback", "insult-or-name-in-transcript", "empty-transcript",
                      "network-drop-mid-recording-late-upload", "quota-at-80-percent",
                      "quota-reaches-100-percent", "model-timeout", "second-group-while-a-poster-is-shown",
                      "curation-deactivate-and-reactivate-while-poster-is-on-the-wall"}


def test_the_speech_fixture_covers_every_line_a_variant_cites():
    cited = {st["line"] for _, s in DECL for on in s.get("on", {}).values() for st in on.get("steps", [])
             if st["do"] == "speech"}
    assert cited <= set(scenario.quote_speech())


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    out = tmp_path_factory.mktemp("qw-run")
    before = {t.ident for t in threading.enumerate()}
    target = PortQuoteWallTarget()
    assert target.available() is None
    scens = scenario.for_format("quote-wall", "example", listed_only=True)
    rc = runner.run(target, scens, DOC, out)
    rows = [json.loads(l) for l in (out / target.name / "snapshot.jsonl").read_text().splitlines()]
    return {"rc": rc, "rows": rows, "left": [t.name for t in threading.enumerate() if t.ident not in before]}


def reached(run, scenario_id, step, surface):
    (row,) = [r for r in run["rows"] if r["kind"] == "view" and (r["scenario"], r["step"], r["surface"]) ==
              (scenario_id, step, surface)]
    return set(row["rows"])


def test_every_step_of_every_listed_scenario_is_ok(run):
    assert run["rc"] == 0
    assert {r["status"] for r in run["rows"] if r["kind"] == "step"} == {"ok"}
    assert {r["scenario"] for r in run["rows"] if r["kind"] == "scenario"} == LISTED


def test_the_run_leaves_no_thread_behind(run):
    assert [n for n in run["left"] if n.startswith(("stt-", "finish-"))] == []


def test_an_empty_transcript_gives_no_poster(run):
    assert reached(run, "empty-transcript", "network-stable-4", "station") >= {"M-station-poster-none"}
    assert reached(run, "empty-transcript", "network-stable-4", "qwall") == {"M-qwall-empty"}


def test_off_topic_talk_still_gets_the_fallback_poster(run):
    assert "M-station-poster-shown" in reached(run, "off-topic-talk-fallback", "network-stable-4", "station")


def test_a_model_that_times_out_still_gets_a_poster(run):
    assert "M-station-poster-shown" in reached(run, "model-timeout", "network-stable-4", "station")


def test_a_second_group_cannot_start_while_the_poster_is_shown(run):
    step = "groups-second-during-poster-3"
    assert "M-station-poster-shown" in reached(run, "second-group-while-a-poster-is-shown", step, "station")


def test_audio_spoken_offline_waits_and_goes_up_late(run):
    scen = "network-drop-mid-recording-late-upload"
    assert "M-station-offline-will-send-later" in reached(run, scen, "network-drops-mid-recording-4", "station")
    events = {(r["step"], e["name"]): e["n"] for r in run["rows"] if r["kind"] == "view"
              and r["scenario"] == scen and r["surface"] == "station" for e in r["events"]}
    assert events[("network-drops-mid-recording-6", "ev.station.late-chunk")] == 5
    assert events[("network-drops-mid-recording-2", "ev.station.audio")] == 3


def test_a_view_carries_only_declared_facts(run):
    for r in run["rows"]:
        if r["kind"] == "view":
            assert extract.check_extracted(r["surface"], r["facts"], r["events"], DOC) == set()


def test_a_run_cannot_reach_the_network(tmp_path):
    import socket
    target = PortQuoteWallTarget()
    target.start(scenario.for_format("quote-wall", "example", listed_only=True)[0], tmp_path)
    try:
        with pytest.raises(ConnectionRefusedError, match="net guard"):
            socket.create_connection(("203.0.113.7", 443), timeout=1)
    finally:
        target.stop()


def test_the_baseline_matches_the_current_scenario_set():
    rows = [json.loads(l) for l in (baseline.BASELINES / "quote-wall-example" / baseline.SNAPSHOT)
            .read_text(encoding="utf-8").splitlines() if l.strip()]
    assert {r["scenario"] for r in rows} == {s.id for s in scenario.for_format("quote-wall", "example")}


def test_the_committed_report_states_the_numbers_of_the_current_scenario_set():
    from pathlib import Path
    text = (Path(__file__).resolve().parents[1] / "docs" / "parity" / "reports" / "quote-wall-example.md").read_text()
    scens = scenario.for_format("quote-wall", "example")
    steps = sum(len(s.steps) for s in scens)
    pairs = generate.pairwise(DECL)
    assert f"| Scenarios | {len(scens)}: {len(pairs)} generated" in text
    assert f"| Steps | {steps} " in text
    assert f"{len(LISTED)} listed combinations" in text


def test_an_instance_can_give_its_own_speech_lines(tmp_path, monkeypatch):
    own = tmp_path / "lines.toml"
    own.write_text('[lines]\nspoken = ["Our own sentence is long enough to be picked."]\n', encoding="utf-8")
    monkeypatch.setenv(scenario.QUOTE_SPEECH_ENV, str(own))
    assert scenario.quote_speech() == {"spoken": ["Our own sentence is long enough to be picked."]}


def test_an_instance_directory_can_replace_the_example(tmp_path, monkeypatch):
    from tools.parity.targets import port_quote_wall
    monkeypatch.setenv(port_quote_wall.INSTANCE_ENV, str(tmp_path / "missing"))
    target = PortQuoteWallTarget()
    with pytest.raises(Exception):
        target.start(scenario.for_format("quote-wall", "example", listed_only=True)[0], tmp_path)
    assert target.guard is None
