# CoThinker — surfaces/external_display: wall, floor and room projection
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_external_display.py

The golden files under tests/golden/external_display/ hold what the previous wall
implementation produced for the same invented inputs; the port must match them."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from shared.instance import load as load_instance
from shared.surface import ViewIntent
from surfaces.external_display import layout as layout_mod
from surfaces.external_display.layout import (FeedbackLayout, Layout, LayoutError,
                                              default_layout, load_layout)
from surfaces.external_display.render import (WallState, cue_state, floor_seats,
                                              mic_allowed_for_role, room_mode)

REPO = Path(__file__).resolve().parents[1]

GOLDEN = REPO / "tests" / "golden" / "external_display"


def _input(name: str) -> dict:
    case = json.loads((GOLDEN / f"{name}.input.json").read_text(encoding="utf-8"))
    if "layout_from" in case:
        case = {**_input(case["layout_from"]), **case}
    return case


def _expected(name: str):
    return json.loads((GOLDEN / f"{name}.expected.json").read_text(encoding="utf-8"))


def _wire(value):
    """What a JSON consumer sees: tuples become lists."""
    return json.loads(json.dumps(value))


def _intent(id: str, kind: str, payload) -> ViewIntent:
    return ViewIntent(id=id, block="x", kind=kind, audience="room", payload=payload)


def _bar(phases: list[str], current: str) -> ViewIntent:
    return _intent("phase:bar", "status",
                   {"current": current,
                    "phases": [{"id": p, "titles": {"en": p}} for p in phases]})


def _table_intents(tables: dict) -> list[ViewIntent]:
    """The three per-table intents the surface reads: seats, terms and table state."""
    out = []
    for nn, t in tables.items():
        if t["seats"]:
            out.append(_intent(f"seats:{nn}", "status", t["seats"]))
        if t["terms"]:
            out.append(_intent(f"terms:{nn}", "artefact", {"terms": t["terms"]}))
        out.append(_intent(f"table:{nn}", "status", {
            "roles": t["roles"], "login": t["login"], "speaking": t["speaking"],
            "sort": t["sort"], "prologue": t["prologue"], "released": t["released"],
            "role_finding": t["role_finding"], "logged_in": t["logged_in"]}))
    return out


def _wall_intents(case: dict, phases: list[str]) -> list[ViewIntent]:
    out = _table_intents(case["tables"])
    if case["cue_index"] is not None:
        out.append(_bar(phases, phases[case["cue_index"]]))
    if case["room_started_at"] is not None:
        out.append(_intent("room:start", "status", {"at": case["room_started_at"]}))
    out += [_intent(e["id"], e["kind"], e["payload"]) for e in case.get("extra_intents", [])]
    return out


def _wall(case: dict) -> WallState:
    return WallState(Layout.from_dict(case["layout"]), roles=case["roles"],
                     object_icons=case["object_icons"])


PHASES = _input("cue_and_room_mode")["phases"]


def test_wall_state_from_intents_matches_golden():
    for name in ("wall_state_start", "wall_state_interview", "wall_state_feedback",
                 "wall_state_goodbye"):
        case = _input(name)
        expected = _expected(name)
        wall = _wall(case)
        state = _wire(wall.update(_wall_intents(case, PHASES), now_ms=case["now_ms"]))
        for key, want in expected.items():
            assert state[key] == want, f"{name}: {key}"
        assert set(state) - set(expected) <= {"schema", "room_mode", "cue_milestones"}, name
    # the room keeps its one-way latches across updates
    case = _input("wall_state_interview")
    wall = _wall(case)
    wall.update(_wall_intents(case, PHASES), now_ms=case["now_ms"])
    back = dict(case, cue_index=2, now_ms=case["now_ms"] + 1000)
    state = _wire(wall.update(_wall_intents(back, PHASES), now_ms=back["now_ms"]))
    assert state["grid_hidden_for_time_travel"] is True         # back to cue 2, the grid stays gone
    assert state["room_state"] == "running"
    assert state["phase_started_at_ms"] == case["now_ms"]       # the phase key did not change
    feedback = dict(case, cue_index=10, now_ms=case["now_ms"] + 2000)
    state = _wire(wall.update(_wall_intents(feedback, PHASES), now_ms=feedback["now_ms"]))
    assert state["phase_key"] == "feedback"
    assert state["phase_started_at_ms"] == feedback["now_ms"]   # a new phase key, a new t0
    queue = _intent("queue:room", "queue", {
        "speaking": {"pid": "01:P1", "name": "Ada"},
        "waiting": [{"pid": "02:P2", "name": "P2"}]})
    state = _wire(wall.update(_wall_intents(feedback, PHASES) + [queue], now_ms=feedback["now_ms"]))
    assert state["speak_queue"] == {
        "speaking_from": {"name": "Ada", "role": None, "table": "01"},
        "queue_from": [{"name": None, "role": None, "table": "02"}]}
    # a term without an id is identified by its lowercased, trimmed words (the archive hashed
    # them instead), so the same words in another case or with padding stay one record
    fresh = WallState(default_layout())
    bare = lambda term: _intent("terms:01", "artefact", {"terms": [  # noqa: E731
        {"term": term, "persons": ["P1"], "mentions": 1}]})
    first = fresh.update([bare("  Ledger ")], now_ms=1)["terms"]
    again = fresh.update([bare("ledger")], now_ms=2)["terms"]
    assert [t["id"] for t in first] == [t["id"] for t in again] and len(again) == 1
    assert again[0]["hub_ids"] == {"01": "ledger"}


def test_mic_allowed_for_role_false_when_roles_outlast_mic():
    # one more role than mic entries: the role's seat index falls past the end of mic,
    # which must read as "not allowed", not raise IndexError
    login = {"roles": ["Keeper", "Technician"], "mic": ["allowed"]}
    assert mic_allowed_for_role(login, "Technician") is False


def test_floor_seats_from_intents_matches_golden():
    case = _input("floor_seats")
    intents = [_intent(f"seats:{nn}", "status", payload)
               for nn, payload in case["tables"].items()]
    assert _wire(floor_seats(intents)) == _expected("floor_seats")
    assert floor_seats([]) == {}
    other = _intent("timer:main", "timer", {"remaining_s": 5})
    assert floor_seats([other]) == {}


def test_cue_and_room_mode_from_phase_bar():
    case = _input("cue_and_room_mode")
    expected = _expected("cue_and_room_mode")
    layout = Layout.from_dict(case["layout"])
    for row in expected["per_cue"]:
        intents = [_bar(case["phases"], row["phase"])]
        intents += _table_intents({nn: {"seats": {}, "terms": [], "roles": {}, "login": {},
                                        "speaking": None, "sort": False, "prologue": False,
                                        "released": False, "role_finding": None,
                                        "logged_in": False}
                                   for nn in case["tables"]})
        cue = cue_state(intents, layout)
        assert cue["cue_index"] == row["cue_index"]
        assert cue["phase"] == row["phase"]
        assert cue["grid_hidden_for_time_travel"] is row["grid_hidden_for_time_travel"]
        assert cue["feedback"] is row["feedback_round"]
        assert cue["goodbye"] is row["goodbye"]
        assert cue["master_timer_phase_key"] == row["master_timer_phase_key"]
        assert room_mode(intents, layout)["label_key"] == row["room_mode_label"]
        assert room_mode(intents, layout).get("grid_fade", False) is row["grid_fade"]
        wall = WallState(layout, roles=case["roles"], object_icons=case["object_icons"])
        state = wall.update(intents, now_ms=1)
        assert state["wall_hint"] == row["wall_hint"]
        assert state["workshop_step"] == row["workshop_step"]
    # an explicit room-mode intent wins over the layout's cue table, and a malformed one
    # reads as no transition, as before
    for row in expected["explicit_room_modes"]:
        intents = [_bar(case["phases"], "2"), _intent("room:mode", "status", row["content"])]
        assert room_mode(intents, layout)["label_key"] == row["label"]
    assert room_mode([], layout) == {"mode": "work", "label_key": None, "colour": None}
    # a table in its introduction round: the English key, and the legacy one the goldens carry
    from surfaces.external_display.render import table_phase_key, table_wall_hint
    for key in ("introduce", "vorstellen"):
        rf = {"active": False, key: True}
        assert table_wall_hint(rf, False, False, False, True) == "introduce"
        assert table_phase_key(rf, False, False, False) == "introduce"
    # no phase bar: no cue, the pictures come from the tables alone
    assert cue_state([], layout)["cue_index"] is None


def test_layout_from_instance_content_with_generic_default(tmp_path):
    case = _input("layout_geometry")
    layout = Layout.from_dict(case["layout"])
    want = _expected("layout_geometry")
    tables, walls = case["tables"], case["walls"]
    got = {
        "usable_width_m": {w: layout.usable_wall_width_m(w) for w in walls},
        "exclusion_zones_m": {w: layout.exclusion_zones_m(w) for w in walls},
        "repel": [[w, s, layout.repel_out_of_zone(w, s)] for w, s in case["repel_probes"]],
        "group_anchor_m": {str(t): layout.group_wall_anchor_m(t) for t in tables},
        "group_anchor_deg": {str(t): layout.group_wall_anchor_deg(t) for t in tables},
        "fixed_min_gap_deg": {str(t): layout.fixed_wall_min_gap_deg(t) for t in tables},
        "home_angles": layout.home_angles_fixed_wall([f"{t:02d}" for t in tables]),
        "wall_anchor_from_u": {str(t): [layout.wall_anchor_from_u(t, u) for u in case["u_probes"]]
                               for t in tables},
        "timer_anchor_deg": {w: layout.master_timer_anchor_deg(w) for w in layout.timer_walls},
        "timer_pos": {w: layout.master_timer_pos(w) for w in layout.timer_walls},
        "hint_line_pos": {w: layout.hint_line_pos(w) for w in walls},
        "circle_seats": {str(a): layout.group_circle_seats(a) for a in case["angle_probes"]},
        "wall_t_to_v": [layout.wall_t_to_v(t) for t in (0.0, 0.6, 1.0, 2.2)],
        "slot_pos": [layout_mod.slot_pos(0.25, layout_mod.GROUP_V, i, min_gap_deg=m)
                     for i in (0, 1, 7, 15) for m in (25.0, 31.3)],
        "author_term_pos": [layout_mod.author_term_pos(0.25, layout_mod.GROUP_V, pi, 3, k,
                                                       person_r=3.2 * layout_mod.R0)
                            for pi in (0, 2) for k in (0, 1)],
        "ring_homes_even": layout_mod.home_angles(["01", "02", "03", "04"]),
        "shared_term_u": layout_mod.shared_term_u([10.0, 350.0], 10.0),
    }
    probes = []
    for field, value in case["room_look_probes"]:
        try:
            probes.append({"field": field, "ok": layout_mod.validate_room_look(field, value)})
        except ValueError as e:
            probes.append({"field": field, "error": str(e)})
    got["room_look_probes"] = probes
    got["room_look_default"] = layout_mod.default_room_look()
    got = _wire(got)
    for key, expected in want.items():
        assert got[key] == expected, key

    # the feedback term layout
    fb = _input("feedback_layout")
    fb_want = _expected("feedback_layout")
    fbl = FeedbackLayout(Layout.from_dict(fb["layout"]))
    result = fbl.layout(fb["terms"], fb["themes"], fb["group_us"])
    assert _wire(result) == fb_want["result"]
    assert fbl.overlaps(result, fb["terms"], fb["themes"], fb["group_us"]) == fb_want["overlaps"]
    assert [layout_mod.term_font_px(w) for w in (1, 2, 5, 40, None)] == fb_want["term_font_px"]
    assert [fbl.wall_of_x(x) for x in (10.0, 200.0, 1000.0, 2500.0, 3500.0, 4599.0)] \
        == fb_want["wall_of_x"]

    # instance content: external-display/layout.json is read; absent means the generic default
    root = tmp_path / "instance"
    (root / "content").mkdir(parents=True)
    (root / "instance.toml").write_text(
        '[instance]\nname = "example"\ntimezone = "UTC"\nlanguages = ["en"]\n'
        'app_format = "a/1"\nposter_format = "p/1"\n', encoding="utf-8")
    instance = load_instance(root)
    assert load_layout(instance) == default_layout()
    assert load_layout(None) == default_layout()
    (root / "content" / "external-display").mkdir()
    (root / "content" / "external-display" / "layout.json").write_text(
        json.dumps(case["layout"]), encoding="utf-8")
    from_content = load_layout(instance)
    assert from_content == layout
    assert from_content != default_layout()
    assert from_content.group_wall_anchor_m(4) == ("back", 6.0)

    # a layout that cannot be read is an error, never a silent default
    (root / "content" / "external-display" / "layout.json").write_text("{", encoding="utf-8")
    with pytest.raises(LayoutError):
        load_layout(instance)
    bad = dict(case["layout"], groups={"1": ["nowhere", 1.0]})
    with pytest.raises(LayoutError):
        Layout.from_dict(bad)

    # the generic default stands on its own: eight groups, every anchor outside a zone
    generic = default_layout()
    assert sorted(generic.group_tables) == list(range(1, 9))
    for table in generic.group_tables:
        wall, s = generic.group_wall_anchor_m(table)
        assert generic.repel_out_of_zone(wall, s) == s
    assert generic.home_angles_fixed_wall(["01", "08"]).keys() == {"01", "08"}
    assert generic.cue_for("anything") == {}
    assert generic.milestone("feedback") is None


# --- the surface: operator start, a meeting's projection, unrenderable kinds, static files ---

import hashlib  # noqa: E402
import re  # noqa: E402
import textwrap  # noqa: E402
import tomllib  # noqa: E402

from fastapi.testclient import TestClient  # noqa: E402

import tools.publish_check as publish_check  # noqa: E402
from shared.kernel import PluginError  # noqa: E402
from shared.session_runtime import RuntimeConfig, SessionRuntime  # noqa: E402
from shared.templates import load_template  # noqa: E402
from surfaces.external_display import display as display_mod  # noqa: E402
from surfaces.external_display.app import create_app  # noqa: E402
from surfaces.external_display.display import ExternalDisplay  # noqa: E402

TOKEN = "example-wall-token"
SURFACE = REPO / "surfaces" / "external_display"
STATIC = SURFACE / "static"


def test_start_posts_operator_action():
    shown = ExternalDisplay(None, default_layout(), clock=lambda: 100.0)
    client = TestClient(create_app(shown, token=TOKEN))
    assert client.post("/wall/start").status_code == 404                     # no token
    assert client.post("/wall/start?t=wrong").status_code == 404
    assert list(shown.actions()) == []
    assert client.get("/wall/state.json?t=" + TOKEN).json()["room_state"] == "start"
    reply = client.post("/wall/start?t=" + TOKEN)
    assert (reply.status_code, reply.text) == (200, "ok")
    (action,) = list(shown.actions())
    assert (action.intent_id, action.kind, action.person) == ("room:start", "tap", "operator")
    assert action.payload == {"at": 100000} and action.at == 100.0
    assert list(shown.actions()) == []                                       # taken once
    assert client.get("/wall/state.json?t=" + TOKEN).json()["room_state"] == "running"
    # with an `on_action` hook the runtime gets the action directly, nothing is queued
    got = []
    hooked = ExternalDisplay(None, default_layout(), on_action=got.append, clock=lambda: 7.0)
    TestClient(create_app(hooked, token=TOKEN)).post("/wall/start?t=" + TOKEN)
    assert [a.intent_id for a in got] == ["room:start"] and list(hooked.actions()) == []
    # pages and polls need the token, and the poll `seq` rises only when the picture changes
    for path in ("/wall", "/floor", "/room", "/wall/state.json", "/floor/seats.json",
                 "/wall/layout.json", "/wall/cue.json", "/wall/room_mode.json", "/wall/projection.json"):
        assert client.get(path).status_code == 404, path
        assert client.get(path + "?t=" + TOKEN).status_code == 200, path
    first = client.get("/wall/state.json?t=" + TOKEN).json()["seq"]
    assert client.get("/wall/state.json?t=" + TOKEN).json()["seq"] == first
    assert client.get("/wall/cue.json?t=" + TOKEN).json() == {}
    # the pages lay themselves out from the layout the display holds (here the generic room)
    geometry = client.get("/wall/layout.json?t=" + TOKEN).json()
    assert geometry == default_layout().page_geometry()
    assert [w["name"] for w in geometry["walls"]] == ["front", "right", "back", "left"]
    assert geometry["physical"]["front"]["shift_m"] == 0.0 and geometry["goodbye_items"] == []
    # the generic room's floor is 11 x 11 m with a fixed spot for each of the eight tables
    floor = geometry["floor"]
    assert (floor["width_m"], floor["depth_m"]) == (11.0, 11.0)
    assert floor["end_wall_width_m"] == 8.0 and floor["left_wall_width_m"] == 8.0
    assert [p["table"] for p in floor["table_positions_m"]] == [1, 2, 3, 4, 5, 6, 7, 8]


MEETING = textwrap.dedent("""
    [template]
    name = "meeting"
    api_version = 1
    surfaces = ["stage"]
    optional_surfaces = ["external-display"]
    rules = ["grounding", "add-dont-restructure"]
    [[plugins]]
    id = "agenda"
    [[phases]]
    id = "session"
    blocks = ["agenda"]
    """)
PLAIN = MEETING.replace('optional_surfaces = ["external-display"]', "optional_surfaces = []")


class _Agenda:
    """Emits what the timer block and a session graph emit (payload shapes of plugins/timer)."""
    api_version = 1
    id = "agenda"

    def start(self, ctx, config):
        self.ctx = ctx

    def on_event(self, ev):
        if ev.kind == "tick":
            self.ctx.emit(ViewIntent(
                id="agenda:current", block="agenda", kind="timer", audience="room",
                payload={"current": 1, "current_text": "Budget", "next": 2, "next_text": "Hiring",
                         "total": 2, "item_started_at": 90.0, "item_budget_s": 600.0,
                         "meeting_deadline": None, "anchor_at": 90.0}))
            self.ctx.emit(ViewIntent(
                id="graph:session", block="agenda", kind="graph", audience="room",
                payload={"nodes": [{"id": "n1", "label": "Budget"}, {"id": "n2", "label": "Hiring"}],
                         "edges": [{"from": "n1", "to": "n2"}]}))
        return ()

    def stop(self):
        pass

    def tools(self):
        return []


def _meeting(tmp_path, text=MEETING):
    path = tmp_path / "template.toml"
    path.write_text(text, encoding="utf-8")

    def load(block_id):
        if block_id != "agenda":
            raise PluginError(block_id)
        return _Agenda()

    runtime = SessionRuntime(RuntimeConfig(template=load_template(path),
                                           session_dir=tmp_path / "session", language="en",
                                           clock=lambda: 100.0, log=lambda line: None), load=load)
    runtime.start()
    return runtime


def test_attached_to_a_meeting_renders_graph_and_timer(tmp_path):
    runtime = _meeting(tmp_path)
    shown = display_mod.attach(runtime, clock=lambda: 100.0)
    assert shown is not None and runtime.surfaces == [shown]
    assert shown.kinds == frozenset({"graph", "timer", "status", "artefact", "queue", "share",
                                     "prompt", "choice_list"})
    runtime.tick()
    assert shown.projection()["timer"] is None      # never reads the runtime's board by itself
    runtime.render()
    projection = shown.projection()
    assert projection["timer"]["current_text"] == "Budget"
    assert projection["timer"]["item_budget_s"] == 600.0
    assert projection["graph"]["nodes"] == [{"id": "n1", "label": "Budget"},
                                            {"id": "n2", "label": "Hiring"}]
    assert projection["graph"]["edges"] == [{"from": "n1", "to": "n2"}]
    assert projection["now_ms"] == 100000
    client = TestClient(create_app(shown, token=TOKEN))
    assert client.get("/wall/projection.json?t=" + TOKEN).json() == projection
    for view in ("graph", "timer"):
        page = client.get(f"/wall?view={view}&t={TOKEN}")
        assert page.content == (STATIC / "projection.html").read_bytes()
    assert client.get("/wall?t=" + TOKEN).content == (STATIC / "wall.html").read_bytes()
    # a one-phase meeting has no phase bar: no cue, and the wall state is still served
    assert client.get("/wall/cue.json?t=" + TOKEN).json() == {}
    assert client.get("/wall/state.json?t=" + TOKEN).json()["groups"] == []
    # the workshop room's tables reach the pages through room_source (stand-in room object)
    from types import SimpleNamespace as NS
    from surfaces.external_display.room_source import room_intents

    class _Seats:
        roles = {1: {"short": "Keeper"}, 2: {"short": "Technician"}}

        def seats_payload(self, **kw):
            assert kw["step"] == "sort" and kw["token"] == "tok-01"
            return {"connected": [1, 2], "icons": ["", ""], "login_at": [1000, 2000],
                    "names": ["Ada", "Ben"], "mic": ["allowed", "blocked"]}

    table = NS(wire=NS(step="sort", past_role_finding=True), seats=_Seats())
    room = NS(room_runtime=runtime, tables={"01": table, "02": NS()},
              token_for=lambda nn: f"tok-{nn}", short_token=lambda nn: None, base_url=None,
              small_tables=True)
    skipped = []
    from_room = room_intents(room, skipped.append)
    assert skipped == ["external display: table 02 skipped: AttributeError"]
    by_id = {i.id: i.payload for i in from_room}
    assert by_id["table:01"]["sort"] is True and by_id["table:01"]["logged_in"] is True
    assert by_id["table:01"]["role_finding"] == {"active": False, "introduce": False}
    assert by_id["table:01"]["roles"] == {"P1": "Keeper", "P2": "Technician"}
    assert by_id["table:01"]["login"] == {"roles": ["Keeper", "Technician"],
                                          "mic": ["allowed", "blocked"]}
    fed = ExternalDisplay(lambda: room_intents(room), default_layout(), clock=lambda: 100.0)
    assert fed.floor_seats()["01"]["connected"] == [1, 2]
    group = next(g for g in fed.wall_state()["groups"] if g["table"] == "01")
    assert group["persons"][0]["role"] == "Keeper" and group["persons"][0]["mic_allowed"] is True
    assert fed.wall_state()["workshop_step"] == 1
    # a template that does not list the surface gets none
    (tmp_path / "other").mkdir()
    other = _meeting(tmp_path / "other", PLAIN)
    assert display_mod.attach(other) is None and other.surfaces == []


def test_unrenderable_kind_logged_once():
    logged = []
    shown = ExternalDisplay(None, default_layout(), log=logged.append)
    prompt = lambda n: _intent(f"mirror:{n}", "prompt", {"text": "x"})  # noqa: E731
    choice = _intent("pick:1", "choice_list", {"options": ["a"]})
    shown.render([prompt(1), choice])
    shown.render([prompt(1), prompt(2), choice])
    shown.render([_intent("status:line", "status", {"state": "ok"})])
    assert len(logged) == 2
    assert "prompt" in logged[0] and "choice_list" in logged[1]
    assert shown.wall_state()["groups"] == []                    # skipped, nothing crashed
    # a board source is checked too, once per kind
    again = []
    sourced = ExternalDisplay(lambda: [prompt(3)], default_layout(), log=again.append)
    sourced.wall_state()
    sourced.wall_state()
    assert len(again) == 1
    # intents for another audience never reach the pages
    private = ViewIntent(id="seats:01", block="x", kind="status", audience="operator",
                         payload={"connected": [1]})
    shown.render([private])
    assert shown.floor_seats() == {}


def test_every_provenance_row_matches_its_file():
    provenance = tomllib.loads((SURFACE / "PROVENANCE.toml").read_text(encoding="utf-8"))
    for row in provenance["file"]:
        path = REPO / row["path"]
        # mutant killed: a ported file changed without its provenance row
        assert path.is_file(), row["path"]
        assert row["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest(), row["path"]
        assert row["reviewed"] is True and row["note"].strip(), row["path"]


def test_static_files_listed_and_clean(tmp_path):
    provenance = tomllib.loads((SURFACE / "PROVENANCE.toml").read_text(encoding="utf-8"))
    rows = {row["path"]: row for row in provenance["file"]
            if row["path"].startswith("surfaces/external_display/static/")}
    on_disk = {p.name for p in STATIC.iterdir() if p.is_file()}
    assert not [p for p in STATIC.iterdir() if p.is_dir()]
    reference = re.compile(
        r"""(?:from\s+|import\(\s*|import\s+)["']\./([A-Za-z0-9_.\-]+)["']"""
        r"""|(?:src|href)=["']/(?:wall|floor|room)/static/([A-Za-z0-9_.\-]+)["']""")
    served_elsewhere = {"strings.js", "cytoscape.min.js"}   # built from content / vendored
    reached, todo = set(), ["wall.html", "floor.html", "room.html", "projection.html"]
    while todo:
        name = todo.pop()
        if name in reached or name in served_elsewhere or name.endswith(".woff2"):
            continue
        reached.add(name)
        if name.endswith((".js", ".html")):
            for a, b in reference.findall((STATIC / name).read_text(encoding="utf-8")):
                todo.append(a or b)
    assert on_disk == reached                                  # no unused, no missing file
    assert set(rows) == {f"surfaces/external_display/static/{n}" for n in on_disk}
    denylist = publish_check.load_list(publish_check.PUBLIC_DENYLIST, "public")
    internal = re.compile(r"\bfb ?\d{2,3}\b|\bt_[0-9a-f]{8}\b")
    for rel, row in rows.items():
        path = REPO / rel
        assert row["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest(), rel
        assert row["reviewed"] is True, rel
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            assert not denylist.hit(line), f"{rel}:{number}"
            assert not internal.search(line), f"{rel}:{number}"
    # every served name resolves: pages, assets, strings, and an unknown name is a 404
    shown = ExternalDisplay(None, default_layout())
    client = TestClient(create_app(shown, token=TOKEN))
    for name in sorted(on_disk):
        assert client.get(f"/wall/static/{name}").content == (STATIC / name).read_bytes(), name
    assert client.get("/floor/static/floor.js").status_code == 200
    assert client.get("/room/static/room.js").status_code == 200
    assert client.get("/wall/static/nothing.js").status_code == 404
    assert client.get("/wall/static/..%2Fapp.py").status_code == 404
    strings = client.get("/wall/static/strings.js")
    assert strings.text.startswith("export const STRINGS = ")
    assert client.get("/wall/static/cytoscape.min.js").status_code == 200
    # an example instance's own words override the defaults, section by section
    from surfaces.external_display.strings import merged_strings
    example = load_instance(REPO / "instances" / "example-workshop")
    words = merged_strings(example)
    assert words["room"]["crossing"] == "Crossing"
    assert words["wallHint"]["login"] == merged_strings(None)["wallHint"]["login"]
    assert load_layout(example).cue_for("1")["hint"] == "roleFinding"
    # the example room, as the pages receive it: the strip and front are one wall; its
    # metres span the front segment (wall-metres.js)
    geometry = load_layout(example).page_geometry()
    assert [w["name"] for w in geometry["walls"]][:2] == ["strip", "front"]
    assert geometry["physical"]["front"] == {"segment": "front", "first_segment": "strip",
                                             "width_m": 8.0, "height_m": 4.0, "shift_m": 1.12}
    assert geometry["physical"]["back"]["door"] == {"s0": 3.2, "s1": 4.4}
    assert len(geometry["floor"]["table_positions_m"]) == 6 and geometry["floor"]["depth_m"] == 8.0
    assert [i["key"] for i in geometry["goodbye_items"]] == ["newsletter", "results"]
    # the launcher can set up every state the design gate lists, and builds one that serves
    from surfaces.external_display import __main__ as launcher
    listed = tomllib.loads((SURFACE / "states.toml").read_text(encoding="utf-8"))
    assert set(listed["states"]) == set(listed["setup"]) == launcher.servable_states()
    runtime, built = launcher.build("wall-3", example, tmp_path / "launcher-session")
    assert built.cue() == {"index": 5, "hint": "interview"}
    assert len(built.wall_state()["groups"]) == 3 and built.floor_seats()["01"]["names"][0] == "Ada"
    runtime.stop()
    # a cue poll carries the layout's hint for the cue and, in the wall state, where the
    # layout's milestones sit in the phase bar; a cue the layout does not know has no hint
    phases = ["0", "0b", "1", "unmapped"]
    room_example = ExternalDisplay(lambda: [_bar(phases, "0b")], load_layout(example))
    assert room_example.cue() == {"index": 1, "hint": "login"}
    assert room_example.wall_state()["cue_milestones"] == {"login": 1, "qr_strict": 2}
    assert ExternalDisplay(lambda: [_bar(phases, "0")], load_layout(example)).cue() \
        == {"index": 0, "hint": ""}
    assert ExternalDisplay(lambda: [_bar(phases, "unmapped")], load_layout(example)).cue() \
        == {"index": 3}


def test_no_demo_scripts_left():
    for name in ("build-wall-demo.py", "render-floor-spot-png.py"):
        assert not (REPO / "scripts" / name).exists()


def test_seat_qr_gate_opens_with_the_room_start():
    shown = ExternalDisplay(None, default_layout())
    client = TestClient(create_app(shown, token=TOKEN))
    # mutant killed: the gate served as {} (the floor then never shows a seat QR at cue 0b)
    assert client.get(f"/wall/seat_qr_gate.json?t={TOKEN}").json() == {"schema": 1, "state": "closed"}
    shown.start()
    assert client.get(f"/wall/seat_qr_gate.json?t={TOKEN}").json() == {"schema": 1, "state": "open"}
    assert client.get(f"/wall/control.json?t={TOKEN}").json() == {}
    assert client.get(f"/wall/room-look.json?t={TOKEN}").json() == {}


def test_router_takes_desk_polls_from_a_display_that_has_them():
    class _Desk(ExternalDisplay):
        def control(self):
            return {"blackout": {"floor": True}}

        def room_look(self):
            return {"floor": {"grid": 1}}
    client = TestClient(create_app(_Desk(None, default_layout()), token=TOKEN))
    # mutant killed: the router hard-codes `dict` for the desk-driven polls
    assert client.get(f"/wall/control.json?t={TOKEN}").json() == {"blackout": {"floor": True}}
    assert client.get(f"/wall/room-look.json?t={TOKEN}").json() == {"floor": {"grid": 1}}


def test_a_segment_may_state_its_own_pixel_height():
    data = json.loads(json.dumps(layout_mod._DEFAULT))
    data["px_per_m"] = 233.3
    data["walls_m"]["front"]["height"] = 4.29
    data["walls_px"][0] = ["front", 800, 1000]
    walls = Layout.from_dict(data).page_geometry()["walls"]
    # mutant killed: the stated height ignored (1000.857 px from 4.29 m x 233.3)
    assert walls[0]["height"] == 1000
    assert walls[1]["height"] == round(4.0 * 233.3, 6)      # no stated height: from the metres
    data["walls_px"][0] = ["front", 800, "tall"]
    with pytest.raises(LayoutError):
        Layout.from_dict(data)


def test_the_grid_milestone_transition_carries_the_grid_fade():
    example = load_layout(load_instance(REPO / "instances" / "example-workshop"))
    phases = list(example.cues)
    at = lambda p: room_mode([_bar(phases, p)], example)  # noqa: E731
    # mutant killed: no flag, so the pages fall back to a label literal the example never uses
    assert at("2")["grid_fade"] is True and at("2")["label_key"] == "room.crossing"
    assert "grid_fade" not in at("4") and "grid_fade" not in at("7")
    explicit = [_bar(phases, "2"), _intent("room:mode", "status",
                                           {"mode": "transition", "label_key": "room.other"})]
    assert "grid_fade" not in room_mode(explicit, example)    # a desk mode is not the cue's


def test_cue_json_says_goodbye_from_the_goodbye_milestone():
    from surfaces.external_display.display import cue_payload
    example = load_layout(load_instance(REPO / "instances" / "example-workshop"))
    phases = list(example.cues)
    # mutant killed: the cue's own hint ("feedback") wins at cue 9 (reference render: "Goodbye")
    assert cue_payload([_bar(phases, "9")], example) == {"index": phases.index("9"), "hint": "goodbye"}
    assert cue_payload([_bar(phases, "8")], example)["hint"] == "feedback"
    assert cue_payload([], example) == {}
    shown = ExternalDisplay(lambda: [_bar(phases, "9")], example)
    assert shown.cue()["hint"] == "goodbye"


def test_slots_in_the_poster_box_stay_free():
    from surfaces.external_display import layout as lay
    skipped = [i for i in range(lay.GROUP_TERM_CAP) if lay.in_poster_box(*lay.slot_offset(i))]
    assert skipped == [2, 7, 15]
    wall = WallState(default_layout())
    terms = [{"term": f"word{k}", "persons": [], "mentions": 1} for k in range(14)]
    state = wall.update([_intent("terms:01", "artefact", {"terms": terms})], now_ms=1)
    slots = sorted(t["slot"]["i"] for t in state["terms"] if t["slot"])
    # mutant killed: the first free slot taken (a term drawn on top of the poster)
    assert not set(slots) & {2, 7, 15}
    assert slots == [i for i in range(lay.GROUP_TERM_CAP) if i not in (2, 7, 15)][:13]
    assert sum(1 for t in state["terms"] if t["slot"] is None) == 1    # 13 slots, 14 terms


def test_a_poster_title_with_a_person_placeholder_is_dropped():
    from surfaces.external_display.render import poster_view
    offer = {"artefact": "a.png", "version": 2, "w": 3, "h": 4}
    # mutant killed: the title shown as given (a seat placeholder on the wall)
    assert poster_view("01", {**offer, "title": "P3s workshop"})["title"] == ""
    assert poster_view("01", {**offer, "title": "With P2 at the river"})["title"] == ""
    assert poster_view("01", {**offer, "title": "Pier 4"})["title"] == "Pier 4"
    assert poster_view("01", {**offer, "title": "MP3 player"})["title"] == "MP3 player"


def test_the_1b_timer_starts_at_the_go_into_1b():
    case = _input("wall_state_interview")
    layout = Layout.from_dict(json.loads(
        (REPO / "instances/example-workshop/content/external-display/layout.json").read_text("utf-8")))
    phases = list(layout.cues)
    tables = {nn: dict(t, role_finding={"active": True, "introduce": False}, sort=False,
                       prologue=False, released=False) for nn, t in case["tables"].items()}
    wall = WallState(layout)
    one = dict(case, tables=tables, cue_index=phases.index("1"))
    wall.update(_wall_intents(one, phases), now_ms=1000)
    oneb = dict(one, cue_index=phases.index("1b"))
    state = wall.update(_wall_intents(oneb, phases), now_ms=181000)
    # mutant killed: t0 kept at cue 1 (the 6 min count about 3 min low)
    assert state["phase_key"] == "introduce"
    assert state["phase_started_at_ms"] == 181000
    three = dict(one, cue_index=phases.index("3"))
    later = wall.update(_wall_intents(three, phases), now_ms=500000)
    assert (later["phase_key"], later["phase_started_at_ms"]) == ("interview", 500000)


def test_feedback_wall_folds_keywords_across_tables():
    layout = default_layout()
    wall = WallState(layout)
    long_word = "x" * 90
    intents = [_bar(PHASES, "8"),
               _intent("table:01", "status", {"feedback": True}),
               _intent("table:02", "status", {"feedback": True}),
               _intent("feedback:01", "status", {"keywords": ["Trust", "time", "P2 said", long_word]}),
               _intent("feedback:02", "status", {"keywords": ["trust", "space"]}),
               _intent("poster:01", "artefact", {"artefact": "a.png", "w": 3, "h": 4})]
    fw = wall.update(intents, now_ms=1)["feedback_wall"]
    labels = sorted(t["label"] for t in fw["terms"])
    # mutants killed: one node per table and keyword; placeholder kept; label not cut
    assert labels == sorted(["Trust", "time", "space", "x" * 80])
    trust = next(t for t in fw["terms"] if t["label"] == "Trust")
    assert trust["weight"] == 2
    assert fw["links"] == []


def test_feedback_themes_need_three_terms_and_every_group_leaves_a_gap(monkeypatch):
    from surfaces.external_display import layout as lay
    seen = {}

    class _Spy(lay.FeedbackLayout):
        def layout(self, terms, themes, group_us, prev=None):
            seen["themes"], seen["group_us"] = themes, group_us
            return {"terms": {}, "themes": {}}
    monkeypatch.setattr(lay, "FeedbackLayout", _Spy)
    wall = WallState(default_layout())
    words = [{"term": w, "persons": [], "mentions": 1} for w in ("alder", "birch")]
    before = [_intent("terms:01", "artefact", {"terms": words}),
              _intent("table:02", "status", {}),
              _intent("themes:01", "graph", {"themes": [
                  {"id": "t1", "name": "Trees", "term_ids": ["alder", "birch"]}]})]
    wall.update(before, now_ms=1)                     # the table's theme round: two terms
    feedback = [_intent("terms:01", "artefact", {"terms": words}),
                _intent("table:01", "status", {"feedback": True}),
                _intent("table:02", "status", {"feedback": True}),
                _intent("feedback:01", "status", {"keywords": ["alder", "birch"]})]
    wall.update(feedback, now_ms=2)
    # mutant killed: gaps only for groups with a poster (none here)
    assert len(seen["group_us"]) == 2
    # mutant killed: a heading over two terms (the previous wall needed three)
    assert seen["themes"] == []
