"""ADR 0035 rule 7: every original test module is ported or not applicable, with a reason."""
import copy
from pathlib import Path

import pytest

from tools.parity import matrix, test_port

REPO = Path(__file__).resolve().parents[1]
MODULES = {"hub_pass_turn", "hub_config", "wall_hint_timer", "interview:web_ticker", "deferred_mod"}
SCEN = {"pass-turn", "production-interview"}
STATES = {"M-wall-hint-interview", "M-wall-hint-prologue"}
GOOD = {
    "hub_pass_turn": {"verdict": "ported", "to": ["scenario:pass-turn"]},
    "hub_config": {"verdict": "not-applicable", "reason": "module absent at the original commit"},
    "wall_hint_timer": {"verdict": "ported", "to": ["state:M-wall-hint-interview", "state:M-wall-hint-prologue"]},
    "interview:web_ticker": {"verdict": "ported", "to": ["tests/test_parity_test_port.py::test_good_list"]},
    "deferred_mod": {"verdict": "deferred", "issue": "#402", "reason": "port has no test for this yet"},
}


def check(entries):
    return test_port.check(entries, modules=MODULES, scenarios=SCEN, states=STATES, repo=REPO)


def test_good_list():
    assert check(GOOD) == set()


def broken(fn):
    def make():
        e = copy.deepcopy(GOOD)
        fn(e)
        return e
    return make


CASES = [
    ("T-complete", broken(lambda e: e.pop("hub_config"))),
    ("T-one-verdict", broken(lambda e: e["hub_pass_turn"].update(verdict="covered"))),
    ("T-target-exists", broken(lambda e: e["hub_pass_turn"].update(to=["scenario:nope"]))),
    ("T-reason", broken(lambda e: e["hub_config"].update(reason=" "))),
    ("T-deferred-issue", broken(lambda e: e["deferred_mod"].pop("issue"))),
]


def test_a_reason_outside_the_closed_list_is_reported():
    assert check(broken(lambda e: e["hub_config"].update(reason="not on the list"))()) == {"T-reason"}


def test_the_two_new_reasons_are_accepted():
    for reason in ("tests the original's own test tooling", "tests an internal mechanism with no visible state"):
        assert check(broken(lambda e: e["hub_config"].update(reason=reason))()) == set()


def test_a_malformed_deferred_issue_is_reported():
    assert check(broken(lambda e: e["deferred_mod"].update(issue="402"))()) == {"T-deferred-issue"}


def test_a_deferred_entry_needs_a_reason():
    assert check(broken(lambda e: e["deferred_mod"].update(reason=""))()) == {"T-reason"}


@pytest.mark.parametrize("rule, make", CASES, ids=[c[0] for c in CASES])
def test_each_rule_fails_alone(rule, make):
    assert check(make()) == {rule}


def test_unknown_module_is_not_complete():
    e = dict(GOOD, not_in_list={"verdict": "not-applicable", "reason": "tests original-only content"})
    assert check(e) == {"T-complete"}


def test_missing_node_id_is_reported():
    e = copy.deepcopy(GOOD)
    e["interview:web_ticker"]["to"] = ["tests/test_parity_test_port.py::no_such_test"]
    assert check(e) == {"T-target-exists"}


def test_a_block_test_target_that_exists_passes():
    e = copy.deepcopy(GOOD)
    e["interview:web_ticker"]["to"] = ["plugins/timer/tests/test_timer.py::test_cumulative"]
    assert check(e) == set()


def test_a_missing_block_test_target_is_reported():
    e = copy.deepcopy(GOOD)
    e["interview:web_ticker"]["to"] = ["plugins/timer/tests/test_timer.py::no_such_test"]
    assert check(e) == {"T-target-exists"}


def test_a_state_target_must_be_expected():
    e = copy.deepcopy(GOOD)
    e["wall_hint_timer"]["to"] = ["state:M-wall-nope"]
    assert check(e) == {"T-target-exists"}


def test_draft_ports_pinned_modules_to_their_states_and_leaves_the_rest_unclassified():
    doc = {"rows": [{"id": "M-wall-hint-interview", "pinned_by": ["wall_hint_timer"]}]}
    entries = test_port.parse(test_port.draft(doc, {"wall_hint_timer", "hub_config", "interview:web_ticker"}))
    assert entries["wall_hint_timer"] == {"verdict": "ported", "to": ["state:M-wall-hint-interview"]}
    assert entries["hub_config"]["verdict"] == "unclassified"
    assert entries["interview:web_ticker"]["verdict"] == "unclassified"


def test_the_committed_list_is_complete_and_valid():
    pytest.importorskip("allpairspy", reason="allpairspy (requirements-dev.txt) not installed")
    from tools.parity import scenario
    doc, scens = matrix.load(), scenario.load_all()
    got = test_port.check(test_port.load(), modules=matrix.read_modules(), scenarios={s.id for s in scens},
                          states=test_port.expected_states(doc, scens), repo=REPO)
    assert got == set()


def test_the_seven_absent_modules_are_not_applicable():
    e = test_port.load()
    absent = {"hub_config", "hub_feedback_keywords_reset", "wall_q8_cross_table_merge", "wall_q8_open_page_sync",
              "wall_term_growth_367", "workshop_hub_echo_pairs", "workshop_login_line_gate_browser"}
    assert {n for n in absent if e[n] == {"verdict": "not-applicable",
                                          "reason": "module absent at the original commit"}} == absent


def test_markdown_shows_deferred_entries_with_their_issue():
    md = test_port.render_md({"m": {"verdict": "deferred", "issue": "#402", "reason": "later"}})
    assert "| `m` | deferred | #402: later |" in md


# Modules whose original test asserts something a participant or operator sees (wall content, phone
# panels, Wi-Fi QR, speaker glow, floor markers, shown strings). They were once filed as
# "tests an internal mechanism with no visible state"; that reason must not come back for them.
VISIBLE_MODULES = (
    "hub_mic_restart_graceful_shutdown hub_mic_restart_restore hub_prologue_seats_show_prologue hub_seats_file "
    "hub_setting_check_replay hub_short_link hub_start_seat_mic hub_talk_share_waits_voiceprint own_role_stays "
    "wall_themes_q8 wall_themes_step wall_wifi workshop_cue_back_interview workshop_hot_reload "
    "workshop_hub_speaking_person workshop_label_filter_hub workshop_language workshop_probe_demo "
    "workshop_strings_file workshop_wall workshop_wall_details workshop_wall_english_fixture "
    "workshop_wall_persons workshop_wall_wifi "
    # second re-read: what a seat's own phone is sent, what a phone shows before the desk's Go, who a
    # discussion row names, which roles are offered after a restart
    "hub_seat_role_binding_stable hub_seat_hello_start_lock_log hub_discussion_not_seat_turn "
    "hub_restart_bound_roles "
    # interview pages and Telegram texts: page text, sort lists, panels, button labels
    "interview:p2_livefix interview:schaerfung_cothinker interview:web interview:web_auswahl "
    "interview:web_koerper interview:web_vereint_nachladen interview:web_vereint_textbuch_nachladen "
    # the 403 body is the read-only notice a user sees
    "interview:werkbank_post "
    # the 500 and 404 pages, the status of each workbench row, what `/` shows with and without a token
    "interview:web_kopfzeilen interview:web_daten_werkbank interview:web_dashboard_token").split()


def test_modules_that_assert_something_visible_are_not_filed_as_internal():
    from tools.parity import test_port
    entries = test_port.load()
    for name in VISIBLE_MODULES:
        e = entries[name]
        assert e["verdict"] != "not-applicable" or e["reason"] != "tests an internal mechanism with no visible state", name
        assert e["verdict"] == "deferred" and e["issue"] == "#402", name


def test_a_retired_state_is_not_an_expected_state():
    from tools.parity import scenario, test_port
    doc = {"rows": [{"id": "M-a-live", "surface": "phone"}, {"id": "M-a-old", "surface": "phone", "retired": True}]}
    scen = scenario.parse({"schema": scenario.SCHEMA, "id": "s", "domain": "workshop", "tables": ["01"],
                           "surfaces": ["phone"], "steps": [
                               {"id": "a", "do": "checkpoint", "expect": {"phone": ["M-a-live", "M-a-old"]}}]})
    assert test_port.expected_states(doc, [scen]) == {"M-a-live"}


def _split_entries():
    return {
        "a": {"verdict": "ported", "to": ["state:S-1", "state:S-2"]},
        "b": {"verdict": "ported", "to": ["state:S-1", "state:S-3"]},
        "c": {"verdict": "ported", "to": ["scenario:x"]},
        "d": {"verdict": "ported", "to": ["state:S-1", "scenario:x"]},
        "e": {"verdict": "deferred", "reason": "r", "issue": "#1"},
    }


def test_a_ported_module_that_targets_only_unreached_states_is_counted_apart():
    counts = test_port.split_counts(_split_entries(), unreached={"S-1", "S-2"})
    assert counts == {"ported": 3, "ported (state unreached)": 1, "not-applicable": 0, "deferred": 1}


def test_the_check_summary_splits_ported_from_ported_state_unreached(capsys):
    from tools.parity.__main__ import _test_port_check
    rc = _test_port_check([])
    out = capsys.readouterr().out
    assert rc == 0, out
    import re
    from tools.parity import accept
    n = int(re.search(r"ported \(state unreached\) (\d+)", out).group(1))
    expected = len(test_port.state_unreached(test_port.load(),
                                             unreached={u["row"] for u in accept.load_unreached()}))
    assert n > 0
    assert n == expected


def test_one_reachable_state_or_any_other_target_keeps_a_module_ported():
    only = test_port.state_unreached(_split_entries(), unreached={"S-1", "S-2", "S-3"})
    assert only == {"a", "b"}
