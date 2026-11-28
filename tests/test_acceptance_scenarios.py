import importlib.util
import json
import sys
from pathlib import Path

import pytest

ACC = Path(__file__).resolve().parent.parent / "demo" / "acceptance"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ACC / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture()
def sc():
    return _load("scenarios")


# --------------------------------------------------------------- count_calls

def test_count_calls_serial_mode(sc):
    log = (
        "[10:00:00] agent session: s1\n"
        "[10:00:01]   block #1 (pause, 40 chars)\n"
        "[10:00:05]   block #2 (wake, 80 chars) — ORDER\n"
    )
    assert sc.count_calls(log) == 1


def test_count_calls_lanes_mode(sc):
    log = (
        "[10:00:00] agent session: s1\n"
        "[10:00:01]   block (pause, 40 chars) — lane\n"
        "[10:00:05]   block (wake, 80 chars) — ORDER (lane)\n"
    )
    assert sc.count_calls(log) == 1


def test_count_calls_zero(sc):
    log = "[10:00:00] agent session: s1\n[10:00:01]   block #1 (pause, 40 chars)\n"
    assert sc.count_calls(log) == 0


def test_count_calls_multiple(sc):
    log = "a — ORDER\nb — ORDER (lane)\nc\n"
    assert sc.count_calls(log) == 2


# ------------------------------------------------------- transcript_contains_keywords

def test_transcript_contains_keywords_all_present(sc):
    transcript = (
        "- **10:00** *Alex:* Wir klaeren die Infrastruktur und den Server.\n"
        "- **10:01** *Alex:* Die Oberflaechen sind auch wichtig.\n"
    )
    missing = sc.transcript_contains_keywords(
        transcript, ["Infrastruktur", "Server", "Oberflaechen"])
    assert missing == []


def test_transcript_contains_keywords_reports_missing(sc):
    transcript = "- **10:00** *Alex:* Wir klaeren die Infrastruktur.\n"
    missing = sc.transcript_contains_keywords(
        transcript, ["Infrastruktur", "Server", "Oberflaechen"])
    assert set(missing) == {"Server", "Oberflaechen"}


def test_transcript_contains_keywords_case_insensitive(sc):
    transcript = "- **10:00** *Alex:* der SERVER laeuft.\n"
    missing = sc.transcript_contains_keywords(transcript, ["Server"])
    assert missing == []


# ------------------------------------------------------------------ evaluate_scenario_a

def test_evaluate_scenario_a_pass(sc):
    log = "[10:00:00] agent session: s1\n[10:00:05]   block (wake, 80 chars) — ORDER\n"
    transcript = "- **10:00** *Alex:* Infrastruktur Server Oberflaechen alles klar.\n"
    check = sc.evaluate_scenario_a(
        log_text=log, transcript_text=transcript,
        keywords=["Infrastruktur", "Server", "Oberflaechen"],
        snapshot_during=None, snapshot_after=None)
    assert check.status == "PASS"


def test_evaluate_scenario_a_fails_on_wrong_call_count(sc):
    log = ("[10:00:05]   block (wake, 80 chars) — ORDER\n"
           "[10:00:10]   block (wake, 80 chars) — ORDER\n")
    transcript = "- **10:00** *Alex:* Infrastruktur Server Oberflaechen.\n"
    check = sc.evaluate_scenario_a(
        log_text=log, transcript_text=transcript,
        keywords=["Infrastruktur", "Server", "Oberflaechen"],
        snapshot_during=None, snapshot_after=None)
    assert check.status == "FAIL"
    assert "calls=2" in check.evidence


def test_evaluate_scenario_a_fails_on_missing_keyword(sc):
    log = "[10:00:05]   block (wake, 80 chars) — ORDER\n"
    transcript = "- **10:00** *Alex:* nur Infrastruktur hier.\n"
    check = sc.evaluate_scenario_a(
        log_text=log, transcript_text=transcript,
        keywords=["Infrastruktur", "Server", "Oberflaechen"],
        snapshot_during=None, snapshot_after=None)
    assert check.status == "FAIL"
    assert "Server" in check.evidence


def test_evaluate_scenario_a_listen_skipped_when_absent(sc):
    log = "[10:00:05]   block (wake, 80 chars) — ORDER\n"
    transcript = "- **10:00** *Alex:* Infrastruktur Server Oberflaechen.\n"
    check = sc.evaluate_scenario_a(
        log_text=log, transcript_text=transcript,
        keywords=["Infrastruktur", "Server", "Oberflaechen"],
        snapshot_during={}, snapshot_after={})
    assert check.status == "PASS"
    assert "feature not merged yet" in check.evidence


def test_evaluate_scenario_a_listen_checked_when_present_ok(sc):
    log = "[10:00:05]   block (wake, 80 chars) — ORDER\n"
    transcript = "- **10:00** *Alex:* Infrastruktur Server Oberflaechen.\n"
    check = sc.evaluate_scenario_a(
        log_text=log, transcript_text=transcript,
        keywords=["Infrastruktur", "Server", "Oberflaechen"],
        snapshot_during={"listen": {"state": "listening"}},
        snapshot_after={"listen": {"state": "idle"}})
    assert check.status == "PASS"
    assert "listen" in check.evidence


def test_evaluate_scenario_a_listen_checked_when_present_bad(sc):
    log = "[10:00:05]   block (wake, 80 chars) — ORDER\n"
    transcript = "- **10:00** *Alex:* Infrastruktur Server Oberflaechen.\n"
    check = sc.evaluate_scenario_a(
        log_text=log, transcript_text=transcript,
        keywords=["Infrastruktur", "Server", "Oberflaechen"],
        snapshot_during={"listen": {"state": "idle"}},
        snapshot_after={"listen": {"state": "idle"}})
    assert check.status == "FAIL"
    assert "listen" in check.evidence


# ------------------------------------------------------------------- agenda matching

def test_normalize_collapses_whitespace_and_case(sc):
    assert sc.normalize("  Hello   WORLD \n") == "hello world"


def test_agenda_lines_drops_empty(sc):
    assert sc.agenda_lines("one\n\n  two  \n") == ["one", "two"]


def test_matches_agenda_finds_long_line(sc):
    agenda = "Budget und Zeitplan besprechen\nkurz\n"
    answer = "Hier kommt die Antwort: budget und zeitplan besprechen, danke."
    matched = sc.matches_agenda(answer, agenda)
    assert matched == "budget und zeitplan besprechen"


def test_matches_agenda_ignores_short_lines(sc):
    agenda = "kurz\n"
    answer = "kurz ist alles was gesagt wurde"
    assert sc.matches_agenda(answer, agenda) is None


def test_matches_agenda_none_when_absent(sc):
    agenda = "Ein Punkt der nicht in der Antwort vorkommt.\n"
    answer = "Etwas ganz anderes."
    assert sc.matches_agenda(answer, agenda) is None


def test_evaluate_scenario_b_pass(sc):
    check = sc.evaluate_scenario_b(
        call_answer="Robo sagt: budget und zeitplan besprechen, wie gewuenscht.",
        agenda_text="Budget und Zeitplan besprechen\n")
    assert check.status == "PASS"


def test_evaluate_scenario_b_fails_without_agenda_line_in_answer(sc):
    check = sc.evaluate_scenario_b(
        call_answer="Robo sagt dazu leider gar nichts Passendes.",
        agenda_text="Budget und Zeitplan besprechen\n")
    assert check.status == "FAIL"
    assert "Robo sagt" in check.evidence


# ------------------------------------------------------------- mid-sentence share

def test_raw_transcript_texts_extracts_rohtranskript(sc):
    protocol = (
        "## Rohtranskript\n"
        "- **10:00** *Alex:* Ein Satz.\n"
        "- **10:01** *Sam:* Noch ein Satz ohne Ende\n"
        "## Verlauf\n"
        "- something else\n"
    )
    texts = sc.raw_transcript_texts(protocol)
    assert texts == ["Ein Satz.", "Noch ein Satz ohne Ende"]


def test_mid_sentence_share_counts_correctly(sc):
    texts = ["Ein Satz.", "Noch einer!", "Mitten im Satz", "Frage?", "ohne ende"]
    count, share = sc.mid_sentence_share(texts)
    assert count == 5
    assert share == pytest.approx(2 / 5)


def test_mid_sentence_share_empty_is_zero(sc):
    count, share = sc.mid_sentence_share([])
    assert count == 0
    assert share == 0.0


def test_evaluate_scenario_c_pass_under_threshold(sc):
    protocol = (
        "## Rohtranskript\n"
        "- **10:00** *Alex:* Ein Satz.\n"
        "- **10:01** *Sam:* Noch einer!\n"
        "- **10:02** *Alex:* Und noch einer?\n"
        "- **10:03** *Sam:* mitten drin\n"
    )
    check = sc.evaluate_scenario_c(protocol_text=protocol, mid_sentence_max=0.5)
    assert check.status == "PASS"
    assert "count=4" in check.evidence


def test_evaluate_scenario_c_fails_over_threshold(sc):
    protocol = (
        "## Rohtranskript\n"
        "- **10:00** *Alex:* mitten drin eins\n"
        "- **10:01** *Sam:* mitten drin zwei\n"
        "- **10:02** *Alex:* Und das hier mit Ende.\n"
    )
    check = sc.evaluate_scenario_c(protocol_text=protocol, mid_sentence_max=0.2)
    assert check.status == "FAIL"
    assert "count=3" in check.evidence


def test_evaluate_scenario_c_fails_without_finals(sc):
    check = sc.evaluate_scenario_c(protocol_text="## Rohtranskript\n",
                                   mid_sentence_max=0.2)
    assert check.status == "FAIL"
    assert "no finals" in check.evidence


def test_evaluate_scenario_c_reports_segments_delta_as_info_only(sc):
    protocol = (
        "## Rohtranskript\n"
        "- **10:00** *Alex:* Ein Satz.\n"
        "- **10:01** *Sam:* Noch einer.\n"
    )
    check = sc.evaluate_scenario_c(protocol_text=protocol, mid_sentence_max=0.5,
                                   segments=5)
    assert check.status == "PASS"
    assert "|count-segments|=3" in check.evidence


# --------------------------------------------------------------- headline check

def test_strip_leading_punct(sc):
    assert sc.strip_leading_punct("„Hey Robo“, los.") == "Hey Robo“, los."


def test_starts_with_wake_phrase_true(sc):
    assert sc.starts_with_wake_phrase('"Hey Robo, fass das zusammen."', "Hey Robo")


def test_starts_with_wake_phrase_false(sc):
    assert not sc.starts_with_wake_phrase("Budgetplanung 2027", "Hey Robo")


def test_topic_titles_extracts_headings(sc):
    protocol = (
        "### 10:00 Beginn\n"
        "- **10:00** *Alex:* hallo\n"
        "### 10:05 Hey Robo, fass das zusammen.\n"
        "- **10:05** *Alex:* weiter\n"
    )
    titles = sc.topic_titles(protocol)
    assert titles == ["Beginn", "Hey Robo, fass das zusammen."]


def test_evaluate_scenario_d_pass(sc):
    check = sc.evaluate_scenario_d(
        headline="Quartalsplanung", titles=["Beginn", "Budget"],
        wake_phrase="Hey Robo")
    assert check.status == "PASS"


def test_evaluate_scenario_d_fails_on_headline(sc):
    check = sc.evaluate_scenario_d(
        headline="Hey Robo, fass das zusammen", titles=["Beginn"],
        wake_phrase="Hey Robo")
    assert check.status == "FAIL"


def test_evaluate_scenario_d_fails_on_topic_title(sc):
    check = sc.evaluate_scenario_d(
        headline="Budget", titles=["Beginn", "Hey Robo, fass das zusammen."],
        wake_phrase="Hey Robo")
    assert check.status == "FAIL"


# ------------------------------------------------------------------- CLI wiring

def test_requires_known_scenario_names(sc):
    with pytest.raises(SystemExit) as e:
        sc.parse_args(["--audio-dir", "x", "--url-file", "u", "--cdp-port", "1",
                       "--snapshot-url", "s", "--token-file", "t",
                       "--consumer-log", "c", "--session-dir", "d",
                       "--scenarios", "a,z"])
    assert e.value.code == 2


def test_default_scenarios_are_all_four(sc):
    a = sc.parse_args(["--audio-dir", "x", "--url-file", "u", "--cdp-port", "1",
                       "--snapshot-url", "s", "--token-file", "t",
                       "--consumer-log", "c", "--session-dir", "d"])
    assert a.scenarios == ["a", "b", "c", "d"]


def test_run_scenario_a_skipped_without_wav(sc, tmp_path):
    a = sc.parse_args(["--audio-dir", str(tmp_path), "--url-file", "u",
                       "--cdp-port", "1", "--snapshot-url", "s",
                       "--token-file", "t", "--consumer-log", "c",
                       "--session-dir", "d", "--scenarios", "a"])
    check = sc.run_scenario("a", a)
    assert check.status == "SKIPPED"
    assert "a.wav" in check.evidence


def test_run_scenario_b_skipped_without_agenda_file(sc, tmp_path):
    (tmp_path / "b.wav").write_bytes(b"RIFF")
    a = sc.parse_args(["--audio-dir", str(tmp_path), "--url-file", "u",
                       "--cdp-port", "1", "--snapshot-url", "s",
                       "--token-file", "t", "--consumer-log", "c",
                       "--session-dir", "d", "--scenarios", "b"])
    check = sc.run_scenario("b", a)
    assert check.status == "SKIPPED"
    assert "agenda-file" in check.evidence


def test_main_binds_to_preflight_report(sc, tmp_path, monkeypatch, capsys):
    from demo.acceptance import report
    pre = report.Report("pre9", fingerprint={"digest": "abcdef0123456789", "parts": {}})
    pre.write(tmp_path / "pre")
    monkeypatch.setattr(sc, "run_scenario",
                        lambda name, args: report.Check(name, "PASS", "ok"))
    rc = sc.main(["--audio-dir", "x", "--url-file", "u", "--cdp-port", "1",
                  "--snapshot-url", "s", "--token-file", "t", "--consumer-log", "l",
                  "--session-dir", "d", "--scenarios", "a",
                  "--preflight-report", str(tmp_path / "pre" / "report.json"),
                  "--out", str(tmp_path / "run")])
    assert rc == 0
    assert "PASS fingerprint.bound:" in capsys.readouterr().out
    data = json.loads((tmp_path / "run" / "report.json").read_text())
    assert data["preflight_run_id"] == "pre9"
    assert data["tool"] == "scenarios"


# ------------------------------------------------------- catalogue runner (2.6)

CATALOGUE = ACC / "scenarios"


def _empty_baseline(tmp_path):
    path = tmp_path / "empty_baseline.yaml"
    path.write_text("thresholds: {}\nstt: {}\nmeasurements: []\ngap_profiles: {}\n",
                    encoding="utf-8")
    return str(path)


def test_catalogue_missing_threshold_exits_2_before_any_run(sc, tmp_path, capsys, monkeypatch):
    from demo.acceptance import replay
    monkeypatch.setattr(replay, "run", lambda *a, **k: pytest.fail("must not run"))
    rc = sc.main(["--catalogue", str(CATALOGUE), "--via", "transcript",
                  "--baseline", _empty_baseline(tmp_path),
                  "--only", "c", "--out", str(tmp_path / "run")])
    assert rc == 2
    err = capsys.readouterr().err
    assert "missing threshold(s)" in err
    assert "scenario.share_no_sentence_end" in err


def test_catalogue_transcript_threshold_override_skips_clip_scenario(sc, tmp_path, capsys):
    rc = sc.main(["--catalogue", str(CATALOGUE), "--via", "transcript", "--only", "c",
                  "--threshold", "scenario.share_no_sentence_end=0.5",
                  "--out", str(tmp_path / "run")])
    assert rc == 0
    out = capsys.readouterr().out
    assert "SKIPPED scenario.c.transcript: scenario uses an audio clip" in out


def test_catalogue_transcript_run_of_h_without_judge(sc, tmp_path, capsys):
    rc = sc.main(["--catalogue", str(CATALOGUE), "--via", "transcript", "--only", "h",
                  "--speed", "4.0", "--out", str(tmp_path / "run")])
    assert rc == 0
    data = json.loads((tmp_path / "run" / "report.json").read_text())
    by_id = {c["id"]: c for c in data["checks"]}
    assert by_id["scenario.h.lane_calls"]["status"] == "PASS"
    assert "scenario.h.regression" in by_id
    assert data["judge"] is None
    assert data["tool"] == "scenarios"
    assert "PASS scenario.h.lane_calls:" in capsys.readouterr().out


def test_catalogue_replay_exception_becomes_fail_row(sc, tmp_path, capsys, monkeypatch):
    from demo.acceptance import replay

    def boom(s, **kw):
        raise TimeoutError("too slow")
    monkeypatch.setattr(replay, "run", boom)
    rc = sc.main(["--catalogue", str(CATALOGUE), "--via", "transcript", "--only", "h",
                  "--out", str(tmp_path / "run")])
    assert rc == 1
    assert "FAIL scenario.h.regression: replay failed: TimeoutError" in capsys.readouterr().out


_CALL_BASE = ["--catalogue", str(CATALOGUE), "--via", "call", "--base-url", "http://x",
              "--token-file", "t", "--piper-voice-alex", "a", "--piper-voice-sam", "s"]


def test_call_mode_requires_consumer_log_for_lane_calls(sc, tmp_path, capsys):
    with pytest.raises(SystemExit) as e:
        sc.parse_args([*_CALL_BASE, "--only", "h", "--out", str(tmp_path)])
    assert e.value.code == 2
    assert "--consumer-log" in capsys.readouterr().err


def test_call_mode_requires_session_dir_for_transcript(sc, tmp_path, capsys):
    with pytest.raises(SystemExit) as e:
        sc.parse_args([*_CALL_BASE, "--only", "c", "--consumer-log", "l",
                       "--out", str(tmp_path)])
    assert e.value.code == 2
    assert "--session-dir" in capsys.readouterr().err


def test_call_mode_accepts_sources_when_given(sc, tmp_path):
    args = sc.parse_args([*_CALL_BASE, "--only", "c", "--consumer-log", "l",
                          "--session-dir", "d", "--audio-dir", "a", "--out", str(tmp_path)])
    assert args.via == "call"


def test_catalogue_judge_flags_are_all_or_none(sc, tmp_path, capsys):
    with pytest.raises(SystemExit) as e:
        sc.parse_args(["--catalogue", str(CATALOGUE), "--via", "transcript",
                       "--out", str(tmp_path), "--judge-model", "m"])
    assert e.value.code == 2
    err = capsys.readouterr().err
    assert "--judge-endpoint" in err and "--judge-max-tokens" in err


def test_catalogue_unknown_only_id_exits_2(sc, tmp_path, capsys):
    rc = sc.main(["--catalogue", str(CATALOGUE), "--via", "transcript",
                  "--only", "zz", "--out", str(tmp_path / "run")])
    assert rc == 2
    assert "zz" in capsys.readouterr().err


def test_legacy_flags_still_required_without_catalogue(sc):
    with pytest.raises(SystemExit) as e:
        sc.parse_args(["--scenarios", "a"])
    assert e.value.code == 2


def test_step_starts_places_steps_by_duration_and_overlap(sc):
    timeline = (
        {"speaker": "Alex", "say": "x"},
        {"pause": 2.0},
        {"speaker": "Sam", "say": "y", "overlap_prev_s": 0.5},
    )
    # durations are keyed by timeline index of each spoken step
    starts, total = sc.step_starts(timeline, {0: 3.0, 2: 1.0})
    assert starts == {0: 0.0, 2: 4.5}
    assert total == pytest.approx(5.5)


# ------------------------------------------------- call mode: scenario window

def test_fresh_answers_ignores_the_previous_scenarios_answer(sc):
    samples = ["old", "old", None, "new", "new", "newer"]
    assert sc.fresh_answers(samples, "old") == ["new", "newer"]


def test_fresh_answers_empty_when_nothing_new(sc):
    assert sc.fresh_answers(["old", ""], " old ") == []


def test_after_mark_keeps_only_new_entries(sc):
    assert sc.after_mark(["a", "b", "c"], 2) == ["c"]
    assert sc.after_mark(["a"], 5) == []


def _fake_run_env(sc, monkeypatch, tmp_path, snaps, protocols, order_logs):
    """Drive run_call with a fake e2e: no deployment, no audio, no clock."""
    from demo.acceptance import e2e
    state = {"snap": iter(snaps), "last": snaps[-1], "t": 0.0}

    def fetch(base, token):
        try:
            state["last"] = next(state["snap"])
        except StopIteration:
            pass
        return state["last"]
    monkeypatch.setattr(e2e, "fetch_snapshot", fetch)
    monkeypatch.setattr(e2e, "start_participants", lambda *a, **k: "procs")
    monkeypatch.setattr(e2e, "collect_participants", lambda *a, **k: None)
    monkeypatch.setattr(sc, "_scenario_wavs", lambda s, a, w: ({"Alex": 1, "Sam": 2}, 4.0))
    monkeypatch.setattr(sc, "apply_gaps", lambda s, p, b: "gaps: profile=x seed=1 injected=2")

    class Clock:
        def sleep(self, n):
            state["t"] += n

        def time(self):
            return state["t"]
    monkeypatch.setattr(sc, "time", Clock())
    sess = tmp_path / "sess"
    sess.mkdir()
    proto = iter(protocols)
    cur = {"p": protocols[0]}
    real_read = sc._read_protocol

    def read_protocol(args):
        try:
            cur["p"] = next(proto)
        except StopIteration:
            pass
        (sess / "protokoll.md").write_text(cur["p"], encoding="utf-8")
        return real_read(args)
    monkeypatch.setattr(sc, "_read_protocol", read_protocol)
    log = tmp_path / "consumer.log"
    log.write_text(order_logs, encoding="utf-8")
    tok = tmp_path / "tok"
    tok.write_text("secret\n")
    import argparse
    return argparse.Namespace(
        token_file=str(tok), base_url="http://x", consumer_log=str(log),
        session_dir=str(sess), agenda_file=None, chrome="c")


def test_run_call_only_observes_the_scenarios_own_window(sc, tmp_path, monkeypatch):
    from demo.acceptance import catalogue
    s = catalogue.load_all(CATALOGUE)["g"]
    old_proto = ("### 10:00 Old topic\n\n**Rohtranskript**\n"
                 "- **10:00** *Alex:* Alte Zeile.\n")
    new_proto = old_proto + ("### 10:05 New topic\n\n"
                             "- **10:05** *Sam:* Neue Zeile.\n")
    snap_old = {"call_answer": "stale answer", "history": [{"title": "Old topic"}]}
    snap_new = {"call_answer": "fresh answer",
                "history": [{"title": "Old topic"}, {"title": "New topic"}]}
    args = _fake_run_env(sc, monkeypatch, tmp_path, [snap_old, snap_old, snap_new],
                         [old_proto, new_proto, new_proto],
                         "x — ORDER\n")
    obs = sc.run_call(s, args, tmp_path / "w")
    assert obs.answers == ["fresh answer"]
    assert obs.topics == ["New topic"]
    assert all("Alte" not in t for _, t in obs.transcript_lines)
    assert obs.lane_calls == []
    assert obs.mode == "call"
    assert obs.audio_evidence == "gaps: profile=x seed=1 injected=2"


def test_run_call_no_new_answer_when_the_old_one_stays(sc, tmp_path, monkeypatch):
    from demo.acceptance import catalogue
    s = catalogue.load_all(CATALOGUE)["g"]
    snap = {"call_answer": "stale answer", "history": []}
    args = _fake_run_env(sc, monkeypatch, tmp_path, [snap], [""], "")
    obs = sc.run_call(s, args, tmp_path / "w")
    assert obs.answers == []


def test_call_exception_becomes_fail_row_and_report_is_written(sc, tmp_path, capsys, monkeypatch):
    def boom(s, args, workdir, baseline=None):
        raise TypeError("expected str, not NoneType")
    monkeypatch.setattr(sc, "run_call", boom)
    args = sc.parse_args([*_CALL_BASE, "--only", "h", "--consumer-log", "l",
                          "--out", str(tmp_path / "run")])
    rc = sc.main_catalogue(args)
    assert rc == 1
    assert "FAIL scenario.h.regression: call run failed: TypeError" in capsys.readouterr().out
    assert (tmp_path / "run" / "report.json").is_file()


def test_call_mode_committed_clip_needs_no_audio_dir(sc, tmp_path):
    args = sc.parse_args([*_CALL_BASE, "--only", "c", "--consumer-log", "l",
                          "--session-dir", "d", "--out", str(tmp_path)])
    assert args.audio_dir is None


def test_call_mode_requires_audio_dir_for_private_clip_scenarios(sc, tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(sc, "committed_clip", lambda clip_id: None)
    with pytest.raises(SystemExit) as e:
        sc.parse_args([*_CALL_BASE, "--only", "c", "--consumer-log", "l",
                       "--session-dir", "d", "--out", str(tmp_path)])
    assert e.value.code == 2
    assert "--audio-dir" in capsys.readouterr().err


def test_call_mode_accepts_audio_dir_for_clip_scenarios(sc, tmp_path):
    args = sc.parse_args([*_CALL_BASE, "--only", "c", "--consumer-log", "l",
                          "--session-dir", "d", "--audio-dir", "a", "--out", str(tmp_path)])
    assert args.audio_dir == "a"


def test_broken_catalogue_exits_2_with_message(sc, tmp_path, capsys):
    cat = tmp_path / "cat"
    cat.mkdir()
    (cat / "x.yaml").write_text("id: x\n", encoding="utf-8")
    rc = sc.main(["--catalogue", str(cat), "--via", "transcript",
                  "--out", str(tmp_path / "run")])
    assert rc == 2
    assert "catalogue error" in capsys.readouterr().err


def test_judge_is_not_called_after_a_mechanical_fail(sc, tmp_path, monkeypatch):
    from demo.acceptance import catalogue, oracle, replay
    from demo.acceptance.report import Check
    s = catalogue.load_all(CATALOGUE)["a"]
    monkeypatch.setattr(replay, "run", lambda *a, **k: oracle.Observation(mode="transcript"))

    class J:
        cfg = object()

        def grade(self, *a):
            pytest.fail("judge must not run")
    args = sc.parse_args(["--catalogue", str(CATALOGUE), "--via", "transcript",
                          "--out", str(tmp_path)])
    rows = sc.grade_scenario(s, args, {}, {}, J(), tmp_path)
    assert any(r.status == "FAIL" for r in rows)


# ------------------------------------------- segmentation rows (issue #190)

_SEG_REF = "Wir starten im Januar.\nDas Lager zieht im März um."
_FAKE_SEG = {"segmentation.wer": 0.2, "segmentation.boundary_error": 0.3,
             "segmentation.share_short": 0.1}


def _seg_scenario(tmp_path, monkeypatch, sc):
    """Scenario c with a fake clip dir holding an invented reference text."""
    from demo.acceptance import catalogue
    clips = tmp_path / "clips"
    clips.mkdir()
    (clips / "de-parl-01.ref.txt").write_text(_SEG_REF, encoding="utf-8")
    monkeypatch.setattr(sc, "CLIPS_DIR", clips)
    return catalogue.load_all(CATALOGUE)["c"]


def test_segmentation_rows_for_scenario_c_against_baseline(sc, tmp_path, monkeypatch):
    from demo.acceptance import oracle
    s = _seg_scenario(tmp_path, monkeypatch, sc)
    obs = oracle.Observation(transcript_lines=[("Alex", "Wir starten im Januar."),
                                               ("Alex", "Das Lager zieht im März um.")])
    baseline = {"thresholds": {k: {"value": v, "measured_by": "fake"} for k, v in _FAKE_SEG.items()}}
    rows = sc.segmentation_rows(s, obs, baseline, {})
    assert [r.id for r in rows] == ["segmentation.c.wer", "segmentation.c.boundary_error",
                                    "segmentation.c.share_short"]
    assert all(r.status == "PASS" for r in rows)
    assert "bound 0.2" in rows[0].evidence


def test_segmentation_row_fails_above_bound(sc, tmp_path, monkeypatch):
    from demo.acceptance import oracle
    s = _seg_scenario(tmp_path, monkeypatch, sc)
    obs = oracle.Observation(transcript_lines=[("Alex", "Wir starten"), ("Alex", "im Januar"),
                                               ("Alex", "Das Lager"), ("Alex", "zieht im März um")])
    rows = sc.segmentation_rows(s, obs, {}, {k: 0.01 for k in _FAKE_SEG})
    by = {r.id: r for r in rows}
    assert by["segmentation.c.share_short"].status == "FAIL"


def test_segmentation_rows_ignore_scenarios_without_clip(sc):
    from demo.acceptance import catalogue, oracle
    s = catalogue.load_all(CATALOGUE)["h"]
    assert sc.segmentation_rows(s, oracle.Observation(), {}, {}) == []


def test_segmentation_rows_use_threshold_override_as_bound(sc, tmp_path, monkeypatch):
    from demo.acceptance import oracle
    s = _seg_scenario(tmp_path, monkeypatch, sc)
    obs = oracle.Observation(transcript_lines=[("Alex", "Wir starten im Januar."),
                                               ("Alex", "Das Lager zieht im März um.")])
    rows = sc.segmentation_rows(s, obs, {}, {k: 0.77 for k in _FAKE_SEG})
    assert all("bound 0.77" in r.evidence for r in rows)


def test_missing_reference_gives_skipped_rows_never_pass(sc, tmp_path, monkeypatch):
    from demo.acceptance import catalogue, oracle
    empty = tmp_path / "clips"
    empty.mkdir()
    monkeypatch.setattr(sc, "CLIPS_DIR", empty)
    s = catalogue.load_all(CATALOGUE)["c"]
    rows = sc.segmentation_rows(s, oracle.Observation(transcript_lines=[("Alex", "x")]), {}, {})
    assert [r.id for r in rows] == ["segmentation.c.wer", "segmentation.c.boundary_error",
                                    "segmentation.c.share_short"]
    assert all(r.status == "SKIPPED" and "de-parl-01.ref.txt" in r.evidence for r in rows)


def test_missing_segmentation_threshold_exits_2_in_call_mode(sc, tmp_path, capsys, monkeypatch):
    s_args = sc.parse_args([*_CALL_BASE, "--only", "c", "--consumer-log", "l",
                            "--session-dir", "d", "--threshold", "scenario.share_no_sentence_end=0.5",
                            "--baseline", _empty_baseline(tmp_path),
                            "--out", str(tmp_path / "run")])
    monkeypatch.setattr(sc, "run_call", lambda *a, **k: pytest.fail("must not run"))
    assert sc.main_catalogue(s_args) == 2
    err = capsys.readouterr().err
    assert "segmentation.wer" in err and "segmentation.boundary_error" in err
    assert "segmentation.share_short" in err


def test_segmentation_thresholds_not_required_in_transcript_mode(sc, tmp_path, capsys):
    rc = sc.main(["--catalogue", str(CATALOGUE), "--via", "transcript", "--only", "c",
                  "--threshold", "scenario.share_no_sentence_end=0.5",
                  "--out", str(tmp_path / "run")])
    assert rc == 0


def test_grade_scenario_adds_segmentation_rows_in_call_mode(sc, tmp_path, monkeypatch):
    from demo.acceptance import oracle
    s = _seg_scenario(tmp_path, monkeypatch, sc)
    obs = oracle.Observation(transcript_lines=[("Alex", "Wir starten im Januar."),
                                               ("Alex", "Das Lager zieht im März um.")])
    monkeypatch.setattr(sc, "run_call", lambda *a, **k: obs)

    class J:
        cfg = None
    args = sc.parse_args([*_CALL_BASE, "--only", "c", "--consumer-log", "l",
                          "--session-dir", "d", "--audio-dir", "a", "--out", str(tmp_path)])
    baseline = {"thresholds": {"scenario.share_no_sentence_end": 0.5,
                               **{k: 0.5 for k in _FAKE_SEG}}}
    rows = sc.grade_scenario(s, args, baseline, {}, J(), tmp_path)
    ids = [r.id for r in rows]
    assert "segmentation.c.wer" in ids and "scenario.c" in ids
