# CoThinker — surfaces/external_display: intents to wall and floor view models
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""What the wall and the floor show, computed from the room runtime's view intents.

The previous wall process read a run directory of files; this module reads the intents
the runtime hands to a surface. Pure: no files, no sockets, no clock (the caller passes
`now_ms`). The intents it understands, all audience `room`:

- `phase:bar` (status): `{"current": id, "phases": [{"id": id, ...}]}`. The position of
  the current phase in `phases` is the cue; the layout's cue table says what that cue
  shows (hint line, step band, master timer) and which cues are milestones.
- `seats:<nn>` (status): one table's seat roster, `{"connected": [seat, ...],
  "icons": [...], "login_at": [...]}` (the floor's chair markers read it verbatim).
- `terms:<nn>` (artefact): `{"terms": [{"id", "term", "persons", "mentions", "rank", ...}]}`.
- `table:<nn>` (status): `{"roles": {"P1": short}, "login": {"roles", "mic"}, "speaking",
  "sort", "prologue", "released", "feedback", "logged_in", "role_finding"}`; every key
  optional.
- `room:start` (status): `{"at": ms}`, the operator's explicit start.
- `room:mode` (status): `{"mode": "transition", "label_key": ..., "colour": ...}`.
- `queue:room` (queue): the speaker queue, shown as the room's speak queue.
- `themes:<nn>` (graph): the wall-themes block's round result, `{"themes": [{"id", "name",
  "term_ids"}], "contrasts": [{"a", "b", ...}]}`; `term_ids` are the table's own term ids (the
  ids its `terms:<nn>` entries carry). Forwarded by `room_source.forward`.
- `poster:<nn>` (artefact): the poster block's offer, `{"artefact", "title", "w"?, "h"?,
  "version"?}`.
- `feedback:<nn>` (status): the feedback round's `{"active", "round", "seats", "keywords"}`.

Groups stand at their fixed wall positions from the layout (no ring drift); a term named
at several tables keeps its own copy at each table."""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping, Optional, Sequence

from shared.surface import ViewIntent
from surfaces.external_display import layout as lay
from surfaces.external_display import theme_layout
from surfaces.external_display.layout import Layout

SCHEMA = 1
PERSONS = tuple(f"P{i}" for i in range(1, lay.DEFAULT_SEATS + 1))
PLACEHOLDER_RE = re.compile(r"\bP\d+")   # no trailing \b: "P3s" (possessive) must match too
ROOM_STATE_START = "start"
ROOM_STATE_RUNNING = "running"
ROOM_MODE_WORK = {"mode": "work", "label_key": None, "colour": None}
INTERVIEWS_STEP = 0
PERSON_LOGOUT_GRACE_S = 15.0
# A person's node sits on a ring around the group's point, this many times the term
# cloud's innermost radius.
PERSON_ORBIT_FRACTION = 3.2

PHASE_BAR = "phase:bar"
ROOM_START = "room:start"
ROOM_MODE = "room:mode"
SPEAK_QUEUE = "queue:room"
THEMES_PREFIX = "themes:"
POSTER_PREFIX = "poster:"
# A seat placeholder (P1 … P5, also "P3s") never reaches the wall as text.
PLACEHOLDER_RE = re.compile(r"\bP\d+")
FEEDBACK_PREFIX = "feedback:"

# A poster without its own size: the page only uses the ratio (`posterFitSize`), so these
# stand for a 3:4 portrait, not for pixels.
POSTER_FALLBACK_W, POSTER_FALLBACK_H = 3, 4

# Same one-way ordering for the hint line and the master timer key.
WALL_HINT_RANK = {"": -1, "roleFinding": 0, "introduce": 1, "interview": 2, "sort": 3,
                  "prologue": 4, "feedback": 5}
PHASE_KEY_RANK = {"role_finding": 0, "introduce": 1, "interview": 2, "sort": 3, "prologue": 4,
                  "release": 5, "feedback": 6}


# --- intent access ------------------------------------------------------------------

def _by_prefix(intents: Iterable[ViewIntent], prefix: str) -> dict:
    """`<prefix><nn>` intents as {nn: payload}; a later intent of the same id wins."""
    out = {}
    for intent in intents:
        if intent.id.startswith(prefix) and len(intent.id) > len(prefix):
            out[intent.id[len(prefix):]] = intent.payload
    return out


def _intent(intents: Iterable[ViewIntent], intent_id: str) -> Optional[ViewIntent]:
    found = None
    for intent in intents:
        if intent.id == intent_id:
            found = intent
    return found


def _positive_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def poster_view(nn: str, payload) -> Optional[dict]:
    """The poster block's offer as the wall draws it, or None for no usable offer. `src` is
    the wall's own poster route; the page appends its token as `&t=`."""
    p = _dict(payload)
    if not isinstance(p.get("artefact"), str) or not p["artefact"]:
        return None
    version = p["version"] if _positive_int(p.get("version")) else 1
    w, h = p.get("w"), p.get("h")
    if not (_positive_int(w) and _positive_int(h)):
        w, h = POSTER_FALLBACK_W, POSTER_FALLBACK_H
    title = p.get("title") if isinstance(p.get("title"), str) else ""
    if PLACEHOLDER_RE.search(title):
        title = ""
    return {"src": f"/wall/poster/{nn}?v={version}", "w": w, "h": h, "version": version,
            "title": title}


def _dict(value) -> dict:
    return value if isinstance(value, dict) else {}


FEEDBACK_SLUG_RE = re.compile(r"[\W_]+")


def keyword_slug(word: str) -> str:
    """A feedback keyword's identity: lower-cased, every run of other characters one `-`."""
    return FEEDBACK_SLUG_RE.sub("-", word.strip().casefold()).strip("-") if isinstance(word, str) else ""


# --- floor ---------------------------------------------------------------------------

def floor_seats(intents: Iterable[ViewIntent]) -> dict:
    """The floor's chair-marker poll: {table: seats payload} from the `seats:<nn>` intents,
    nothing logged in (`{}`) for a table whose payload is not an object."""
    seats = _by_prefix(intents, "seats:")
    return {nn: _dict(seats[nn]) for nn in sorted(seats)}


def seat_login_persons(seats: dict) -> set:
    """The seats' own `connected` numbers as person placeholders ("P" + seat number)."""
    connected = seats.get("connected") if isinstance(seats, dict) else None
    if not isinstance(connected, list):
        return set()
    return {f"P{s}" for s in connected if isinstance(s, int) and not isinstance(s, bool)}


def seat_login_icons(seats: dict) -> dict:
    """`icons[i]` belongs to seat i + 1; a blank icon, a missing list or a seat outside it
    contributes nothing."""
    connected = seats.get("connected") if isinstance(seats, dict) else None
    icons = seats.get("icons") if isinstance(seats, dict) else None
    if not isinstance(connected, list) or not isinstance(icons, list):
        return {}
    out = {}
    for s in connected:
        if isinstance(s, int) and not isinstance(s, bool) and 1 <= s <= len(icons) and icons[s - 1]:
            out[f"P{s}"] = icons[s - 1]
    return out


def seat_login_at(seats: dict) -> dict:
    """`login_at[i]` belongs to seat i + 1: the server's login time of that seat."""
    connected = seats.get("connected") if isinstance(seats, dict) else None
    login_at = seats.get("login_at") if isinstance(seats, dict) else None
    if not isinstance(connected, list) or not isinstance(login_at, list):
        return {}
    out = {}
    for s in connected:
        if isinstance(s, int) and not isinstance(s, bool) and 1 <= s <= len(login_at):
            at = login_at[s - 1]
            if isinstance(at, (int, float)) and not isinstance(at, bool):
                out[f"P{s}"] = at
    return out


def mic_allowed_for_role(login: dict, role: str) -> bool:
    """Whether the seat holding `role` has its mic allowed: both lists are 1-based and in
    seat order; anything else (no roles, an unknown role, another state) is False."""
    roles = login.get("roles") if isinstance(login, dict) else None
    mic = login.get("mic") if isinstance(login, dict) else None
    if not isinstance(roles, list) or not isinstance(mic, list) or role not in roles:
        return False
    seat_index = roles.index(role)
    return seat_index < len(mic) and mic[seat_index] == "allowed"


# --- cue and room mode -----------------------------------------------------------------

def _phase_ids(bar: Optional[ViewIntent]) -> list[str]:
    phases = _dict(bar.payload).get("phases") if bar is not None else None
    return [p["id"] for p in phases if isinstance(p, dict) and isinstance(p.get("id"), str)] \
        if isinstance(phases, list) else []


def cue_state(intents: Sequence[ViewIntent], layout: Layout) -> dict:
    """The room's cue from the phase bar: its position in the bar, and what the layout's
    cue table makes of it. `hint`, `step` and `master_timer_phase_key` are None for a cue
    the table does not map (the tables' own state then decides)."""
    bar = _intent(intents, PHASE_BAR)
    ids = _phase_ids(bar)
    current = _dict(bar.payload).get("current") if bar is not None else None
    cue_index = ids.index(current) if current in ids else None
    state = {"cue_index": cue_index, "phase": current if cue_index is not None else None,
             "hint": None, "step": None, "master_timer_phase_key": None,
             "grid_hidden_for_time_travel": False, "feedback": False, "goodbye": False,
             "mapped": False, "milestones": {}}
    if cue_index is None:
        return state
    cue = layout.cue_for(current)
    state["hint"] = cue.get("hint")
    state["step"] = cue.get("step")
    state["master_timer_phase_key"] = cue.get("master_timer")

    def reached(milestone: str) -> bool:
        phase = layout.milestone(milestone)
        return phase in ids and cue_index >= ids.index(phase)

    state["grid_hidden_for_time_travel"] = reached("grid_hidden")
    state["feedback"] = reached("feedback")
    state["goodbye"] = reached("goodbye")
    state["mapped"] = current in layout.cues
    state["milestones"] = {name: ids.index(phase) for name, phase in layout.milestones.items()
                           if phase in ids}
    return state


def _transition(spec, colours: Optional[Mapping[str, str]]) -> Optional[dict]:
    """A cue table's `room_mode` entry as a transition, or None. `colour` (a literal) wins;
    else `colour_token` names a design token (ADR 0023) looked up in `colours`."""
    key = spec.get("label_key") if isinstance(spec, dict) else None
    if not (isinstance(key, str) and key):
        return None
    colour = spec.get("colour")
    if not isinstance(colour, str):
        token = spec.get("colour_token")
        colour = (colours or {}).get(token) if isinstance(token, str) else None
    return {"mode": "transition", "label_key": key,
            "colour": colour if isinstance(colour, str) else None}


def cue_transition(layout: Layout, phase: str,
                   colours: Optional[Mapping[str, str]] = None) -> Optional[dict]:
    """The layout cue table's transition for `phase`, or None (plain work)."""
    return _transition(layout.cue_for(phase).get("room_mode"), colours)


def room_mode(intents: Sequence[ViewIntent], layout: Layout,
              colours: Optional[Mapping[str, str]] = None) -> dict:
    """`{"mode", "label_key", "colour"}`: a transition announcement, or plain work. An
    explicit `room:mode` intent wins; without one the layout's cue table says whether the
    current phase is a transition, its colour a literal or a design token. A malformed
    intent reads as no transition. `grid_fade` is set at the cue that is the layout's
    `grid_hidden` milestone."""
    explicit = _intent(intents, ROOM_MODE)
    if explicit is not None:
        payload = explicit.payload
        key = payload.get("label_key") if isinstance(payload, dict) else None
        if isinstance(payload, dict) and payload.get("mode") == "transition" \
                and isinstance(key, str) and key:
            colour = payload.get("colour")
            return {"mode": "transition", "label_key": key,
                    "colour": colour if isinstance(colour, str) else None}
        return dict(ROOM_MODE_WORK)
    cue = cue_state(intents, layout)
    if cue["phase"] is not None:
        found = _transition(layout.cue_for(cue["phase"]).get("room_mode"), colours)
        if found is not None:
            if cue["phase"] == layout.milestone("grid_hidden"):
                found["grid_fade"] = True      # the pages fade the grid at this transition
            return found
    return dict(ROOM_MODE_WORK)


# --- terms and the steps band --------------------------------------------------------------

def _term_persons(terms_in_table) -> dict:
    """Every `term -> {persons}`, no placeholder filter."""
    entries = terms_in_table.get("terms") if isinstance(terms_in_table, dict) else None
    if not isinstance(entries, list):
        return {}
    persons: dict[str, set] = {}
    for e in entries:
        if not isinstance(e, dict):
            continue
        term, who = e.get("term"), e.get("persons")
        if not isinstance(term, str) or not term.strip() or not isinstance(who, list):
            continue
        persons.setdefault(term, set()).update(p for p in who if isinstance(p, str))
    return persons


def ranked_terms_with_counts(terms_in_table, probe_mode: bool = False) -> list[tuple[str, int, int]]:
    """Every non-placeholder term of one table, best first, with its distinct-person count
    (the wall term's weight) and its mention count. Uses the entries' own `rank` when all
    have one; else persons desc, mentions desc, first seen. Demo entries are dropped
    unless `probe_mode`."""
    entries = terms_in_table.get("terms") if isinstance(terms_in_table, dict) else None
    if not isinstance(entries, list):
        return []
    merged: dict[str, dict] = {}
    order: list[str] = []
    for e in entries:
        if not isinstance(e, dict):
            continue
        term, who = e.get("term"), e.get("persons")
        if not isinstance(term, str) or not term.strip() or not isinstance(who, list):
            continue
        if PLACEHOLDER_RE.search(term):
            continue
        if e.get("demo") and not probe_mode:
            continue
        if term not in merged:
            merged[term] = {"persons": set(), "mentions": 0, "rank": None}
            order.append(term)
        d = merged[term]
        d["persons"].update(p for p in who if isinstance(p, str))
        m = e.get("mentions")
        d["mentions"] += m if isinstance(m, int) else len(who)
        if d["rank"] is None and isinstance(e.get("rank"), int):
            d["rank"] = e["rank"]
    rows = [(t, len(merged[t]["persons"]), merged[t]["mentions"], merged[t]["rank"], i)
            for i, t in enumerate(order)]
    if rows and all(r[3] is not None for r in rows):
        rows.sort(key=lambda r: r[3])
    else:
        rows.sort(key=lambda r: (-r[1], -r[2], r[4]))
    return [(t, p, m) for t, p, m, _rank, _i in rows]


def _without_feedback_only(b):
    """Terms whose phases are exactly ["feedback"] belong to the feedback round alone."""
    entries = b.get("terms") if isinstance(b, dict) else None
    if not isinstance(entries, list):
        return b
    kept = [e for e in entries if not (isinstance(e, dict) and e.get("phases") == ["feedback"])]
    return b if len(kept) == len(entries) else {**b, "terms": kept}


def table_workshop_step(sort: bool, prologue: bool, released: bool) -> int:
    """A table's place in the four-step band: 0 interviews, 1 sort and setting, 2 prologue,
    3 release. Each step only ever grows."""
    if released:
        return 3
    if prologue:
        return 2
    if sort:
        return 1
    return 0


def _introducing(role_finding) -> bool:
    """Whether the table is in its introduction round. The key is `introduce`; the legacy
    key `vorstellen`, which the recorded golden inputs still carry, reads the same."""
    if not isinstance(role_finding, dict):
        return False
    return (role_finding.get("introduce") is True or role_finding.get("vorstellen") is True)


def table_wall_hint(role_finding, sort: bool, prologue: bool, released: bool,
                    room_started: bool) -> str:
    """Which hint line a table's own phase shows, "" for none. Role finding is the one
    transient signal (`{"active": bool, "introduce": bool}` or None); the rest only grow.
    With no role-finding record and the room not started yet there is nothing to say."""
    if released:
        return "feedback"
    if prologue:
        return "prologue"
    if sort:
        return "sort"
    if _introducing(role_finding):
        return "introduce"
    if isinstance(role_finding, dict) and role_finding.get("active") is True:
        return "roleFinding"
    if role_finding is None and not room_started:
        return ""
    return "interview"


def table_phase_key(role_finding, sort: bool, prologue: bool, released: bool) -> str:
    """The master timer's phase key: finer than the step band, which bundles role finding,
    introductions and interviews into step 0."""
    if released:
        return "release"
    if prologue:
        return "prologue"
    if sort:
        return "sort"
    if _introducing(role_finding):
        return "introduce"
    if isinstance(role_finding, dict) and role_finding.get("active") is True:
        return "role_finding"
    return "interview"


def table_login_line_visible(role_finding, grid_hidden_for_time_travel: bool = False) -> bool:
    """Whether a table's seat-to-wall login line is drawn: only while role finding runs (or
    has no record yet), and never once the room's grid has been hidden."""
    if grid_hidden_for_time_travel:
        return False
    if isinstance(role_finding, dict):
        return role_finding.get("active") is True
    return True


def room_wall_hint(hints) -> str:
    """The room-wide hint is the most advanced table's own."""
    return max(hints, key=lambda h: WALL_HINT_RANK.get(h, 0), default="")


def room_phase_key(keys) -> str:
    return max(keys, key=lambda k: PHASE_KEY_RANK.get(k, 0), default="interview")


def room_role_finding_started_at(role_finding: Mapping) -> Optional[float]:
    """The earliest `at` among tables whose role finding is active; None once none is."""
    ats = [v.get("at") for v in role_finding.values()
           if isinstance(v, dict) and v.get("active") is True
           and isinstance(v.get("at"), (int, float)) and not isinstance(v.get("at"), bool)]
    return min(ats) if ats else None


def read_roles(roles) -> dict:
    """placeholder -> role short name; only a placeholder key with a non-empty string
    value survives."""
    if not isinstance(roles, dict):
        return {}
    return {p: roles[p] for p in PERSONS if isinstance(roles.get(p), str) and roles[p].strip()}


def _drop_placeholder_name(identity):
    """A bare placeholder ("P3") is never shown as a name."""
    if isinstance(identity, dict) and isinstance(identity.get("name"), str) \
            and PLACEHOLDER_RE.search(identity["name"]):
        return {**identity, "name": None}
    return identity


def _identity(seat) -> Optional[dict]:
    if not isinstance(seat, dict):
        return None
    pid = seat.get("pid") if isinstance(seat.get("pid"), str) else ""
    table, sep, _ = pid.partition(":")
    name = seat.get("name") if isinstance(seat.get("name"), str) else None
    return _drop_placeholder_name({"name": name, "role": seat.get("role"),
                                   "table": table if sep else None})


def speak_queue_view(payload) -> Optional[dict]:
    """The speaker queue as the wall shows it: who speaks and who waits, by name and table."""
    if not isinstance(payload, dict):
        return None
    waiting = payload.get("waiting")
    return {"speaking_from": _identity(payload.get("speaking")),
            "queue_from": [i for i in (_identity(w) for w in (waiting if isinstance(waiting, list) else []))
                           if i is not None]}


def person_pos(group_u: float, i: int, n: int) -> tuple[float, float]:
    """A person's node on a ring around the group's point, evenly spaced among the `n`
    persons shown there; an anchor the page's own overlap pass refines."""
    if n <= 0:
        return group_u, lay.GROUP_V
    angle = 2.0 * math.pi * i / n
    r = PERSON_ORBIT_FRACTION * lay.R0
    du = r * math.cos(angle) * lay.cloud_half_u()
    dv = r * math.sin(angle) * lay.CLOUD_HALF_V
    return (group_u + du) % 1.0, lay.GROUP_V + dv


# --- the wall -------------------------------------------------------------------------------

@dataclass
class TermRecord:
    id: str
    label: str
    surfaces: list = field(default_factory=list)
    tables: dict = field(default_factory=dict)       # table -> person count
    authors: dict = field(default_factory=dict)      # table -> [placeholder, ...], first seen first
    added_at: int = 0
    shared_at: Optional[int] = None
    slot: Optional[dict] = None                      # {"table": nn, "i": i}
    lane: Optional[int] = None
    pos: dict = field(default_factory=lambda: {"u": 0.0, "v": 0.0})
    hub_ids: dict = field(default_factory=dict)      # table -> the table's own term id

    @property
    def weight(self) -> int:
        return sum(self.tables.values())


def _hub_id(entry: dict) -> Optional[str]:
    if isinstance(entry.get("id"), str) and entry["id"]:
        return entry["id"]
    members = entry.get("members")
    if isinstance(members, list) and members and isinstance(members[0], dict) \
            and isinstance(members[0].get("form"), str):
        return members[0]["form"].strip().lower()
    if isinstance(entry.get("term"), str):
        return entry["term"].strip().lower()
    return None


class WallState:
    """The wall's picture, kept across updates: term identity and slots, the persons'
    fade-out, and the room's one-way latches (start, grid hidden). `update` takes the
    current intents and returns the wall's JSON-able state."""

    def __init__(self, layout: Layout, *, roles: Iterable[Mapping] = (),
                 object_icons: Optional[Mapping] = None) -> None:
        self.layout = layout
        self._role_object: dict[str, str] = {}
        self._role_given: dict[str, str] = {}
        self._role_icon: dict[str, str] = {}
        icons = object_icons if isinstance(object_icons, Mapping) else {}
        for role in roles:
            short, obj, given = role.get("short"), role.get("object"), role.get("given")
            if isinstance(short, str) and isinstance(given, str) and given:
                self._role_given[short] = given
            if isinstance(short, str) and isinstance(obj, str) and obj:
                self._role_object[short] = obj
                icon = icons.get(obj)
                if icon:
                    self._role_icon[short] = icon
        self.reset()

    def reset(self) -> None:
        """Everything that accumulates over one run; the roles stay."""
        self.terms: dict[str, TermRecord] = {}
        self.next_id = 1
        self.room_state = ROOM_STATE_START
        self.grid_hidden_for_time_travel = False
        self._by_hub: dict[tuple, str] = {}
        self._table_terms: dict[str, list] = {}
        self._themes_sig: dict[str, tuple] = {}
        self._themes_version: dict[str, int] = {}
        self._group_themes_now: dict[str, list] = {}
        self._angles: dict = {}
        self._fb_sig: Optional[str] = None
        self._fb_result: dict = {"terms": {}, "themes": {}}
        self._fb_version = 0
        self._table_term_set: dict[str, set] = {}
        self._table_slots: dict[str, dict] = {}
        self._table_queue: dict[str, list] = {}
        self._table_rank: dict[str, dict] = {}
        self._person_state: dict[tuple, dict] = {}
        self._phase_started_key: Optional[str] = None
        self._phase_started_at_ms = 0

    # --- terms ------------------------------------------------------------------------
    def _identify(self, nn: str, entry: dict, now: int) -> Optional[str]:
        """A table's own term keeps one record for the run; the same words at another
        table are a separate record there, so no line ever joins two groups."""
        hid = _hub_id(entry)
        label = entry.get("term")
        if hid is None or not isinstance(label, str) or not label.strip():
            return None
        tid = self._by_hub.get((nn, hid))
        if tid is not None:
            rec = self.terms[tid]
            if next(iter(rec.hub_ids), nn) == nn:
                rec.label = label
            return tid
        tid = f"w{self.next_id:04d}"
        self.next_id += 1
        rec = TermRecord(id=tid, label=label, surfaces=[label], added_at=now)
        rec.hub_ids[nn] = hid
        self.terms[tid] = rec
        self._by_hub[(nn, hid)] = tid
        return tid

    def _free_slot_index(self, nn: str) -> Optional[int]:
        """The first free own-term slot, skipping those whose spot lies in the poster box
        (the poster takes that place once the table has one)."""
        slots = self._table_slots.setdefault(nn, {})
        for i in range(lay.GROUP_TERM_CAP):
            if i not in slots and not lay.in_poster_box(*lay.slot_offset(i)):
                return i
        return None

    def _assign_or_queue(self, nn: str, tid: str) -> None:
        """A free slot goes to `tid`; otherwise, if it ranks better than the weakest shown
        term, it replaces that one in place; else it waits in the queue."""
        i = self._free_slot_index(nn)
        if i is not None:
            self._table_slots[nn][i] = tid
            self.terms[tid].slot = {"table": nn, "i": i}
            return
        ranks = self._table_rank.get(nn, {})
        new_rank = ranks.get(tid, float("inf"))
        slots = self._table_slots.setdefault(nn, {})
        worst_i, worst_rank = None, None
        for i, occupant in slots.items():
            r = ranks.get(occupant, float("inf"))
            if worst_rank is None or r > worst_rank:
                worst_i, worst_rank = i, r
        if worst_i is not None and new_rank < worst_rank:
            evicted = slots.pop(worst_i)
            self.terms[evicted].slot = None
            self._table_queue.setdefault(nn, []).append(evicted)
            slots[worst_i] = tid
            self.terms[tid].slot = {"table": nn, "i": worst_i}
        else:
            self._table_queue.setdefault(nn, []).append(tid)

    def _known_persons(self, nn: str, present: dict, connected: Optional[set]) -> list[str]:
        """Every placeholder shown at table `nn`, in order: bound to a role, logged in, or
        still fading out."""
        known = {p for p in PERSONS if p in present or p in (connected or set())}
        known |= {p for (t, p) in self._person_state if t == nn}
        return [p for p in PERSONS if p in known]

    def _place_terms(self, tables: list[str], roles: dict, seats: dict, angles: dict) -> None:
        """Every term's position: a term with a known author grows outward on that person's
        ray; any other own term takes its slot on the golden-angle spiral."""
        author_term_k: dict[tuple, int] = {}
        for rec in self.terms.values():
            if rec.slot is not None:
                nn, i = rec.slot["table"], rec.slot["i"]
                gu = (angles.get(nn, 0.0) % 360.0) / 360.0
                min_gap_deg = self.layout.fixed_wall_min_gap_deg(int(nn))
                authors = rec.authors.get(nn)
                author = (authors[0] if authors else None) if isinstance(authors, list) else authors
                known = self._known_persons(nn, roles.get(nn) or {},
                                            seat_login_persons(seats.get(nn) or {})) if author else []
                if author and author in known:
                    person_i = known.index(author)
                    k = author_term_k.get((nn, author), 0)
                    author_term_k[(nn, author)] = k + 1
                    u, v = lay.author_term_pos(gu, lay.GROUP_V, person_i, len(known), k,
                                               person_r=PERSON_ORBIT_FRACTION * lay.R0,
                                               min_gap_deg=min_gap_deg)
                else:
                    u, v = lay.slot_pos(gu, lay.GROUP_V, i, min_gap_deg=min_gap_deg)
                rec.pos = {"u": round(u, 6), "v": round(v, 6)}
            elif rec.tables:
                nn = next(iter(rec.tables))
                gu = (angles.get(nn, 0.0) % 360.0) / 360.0
                rec.pos = {"u": round(gu, 6), "v": lay.GROUP_V}

    # --- persons, groups, links -----------------------------------------------------------
    def _build_persons(self, nn: str, group_u: float, present: dict, now: int,
                       login: dict, connected: set, seats: Optional[list],
                       connected_icons: dict, connected_login_at: dict) -> list[dict]:
        """Everyone logged in at table `nn`, plus anyone who dropped out within the logout
        grace (`fading`), in placeholder order. A person bound to a role shows its role,
        object and icon; one merely logged in shows the seat's own icon. Under fixed wall
        positions a person sits on the chair circle's slot for its seat number."""
        known = self._known_persons(nn, present, connected)
        rows: list[tuple] = []
        for p in PERSONS:
            if p not in known:
                continue
            if p in present:
                role = present[p]
                state = {"role": role, "object": self._role_object.get(role, ""),
                         "given": self._role_given.get(role, ""),
                         "icon": self._role_icon.get(role),
                         "mic_allowed": mic_allowed_for_role(login, role), "missing_since": None,
                         "login_at": connected_login_at.get(p)}
            elif p in connected:
                state = {"role": None, "object": "", "given": "", "icon": connected_icons.get(p),
                         "missing_since": None, "login_at": connected_login_at.get(p)}
            else:
                prev = self._person_state.get((nn, p))
                if prev is None:
                    continue
                missing_since = prev.get("missing_since")
                if missing_since is None:
                    missing_since = now
                if now - missing_since >= PERSON_LOGOUT_GRACE_S * 1000:
                    del self._person_state[(nn, p)]
                    continue
                state = {**prev, "missing_since": missing_since}
            self._person_state[(nn, p)] = state
            rows.append((p, state))
        out = []
        n = len(rows)
        table_no = int(nn)
        for i, (p, state) in enumerate(rows):
            seat_idx = int(p[1:]) - 1 if p[1:].isdigit() else -1
            if seats is not None and 0 <= seat_idx < len(seats):
                u, v = seats[seat_idx]["u"], seats[seat_idx]["v"]
            else:
                u, v = person_pos(group_u, i, n)
            row = {"person": p, "role": state["role"], "object": state["object"],
                   "given": state.get("given", ""),
                   "icon": state.get("icon"), "pos": {"u": round(u, 6), "v": round(v, 6)},
                   "mic_allowed": state.get("mic_allowed", False),
                   "fading": state["missing_since"] is not None,
                   "login_at": state.get("login_at")}
            if state["missing_since"] is not None:
                row["logged_out_at"] = state["missing_since"]
            wall_name, s_m = self.layout.wall_anchor_from_u(table_no, row["pos"]["u"])
            row["wall_anchor"] = {"wall": wall_name, "s_m": round(s_m, 6)}
            out.append(row)
        return out

    def _build_groups(self, tables: list[str], angles: dict, homes: dict, table_steps: dict,
                      roles: dict, now: int, prologue: dict, speaking: dict, logins: dict,
                      seats: dict, role_finding: dict, feedback_mode: bool,
                      themes_in: dict, posters_in: dict) -> list[dict]:
        groups = []
        for nn in tables:
            angle = angles.get(nn, 0.0) % 360.0
            angle_deg = round(angle, 6)
            ids = self._table_terms.get(nn, [])
            gu = round(angle / 360.0, 6)
            circle_seats = self.layout.group_circle_seats(angle_deg)
            group = {
                "table": nn,
                "terms": [self.terms[i].label for i in ids],
                "term_ids": list(ids),
                "home_deg": round(homes.get(nn, 0.0), 6),
                "angle_deg": round(angle, 6),
                "pos": {"u": gu, "v": lay.GROUP_V},
                "over_cap": len(self._table_queue.get(nn, [])),
                "quote": False,
                "login_line": table_login_line_visible(role_finding.get(nn),
                                                       self.grid_hidden_for_time_travel),
            }
            extra = self._group_themes(nn, themes_in[nn]) if nn in themes_in else None
            if extra is not None and not feedback_mode:
                group.update(extra)
            if not feedback_mode:
                # the feedback round's wall has no names and no speaker highlight;
                # its posters ride feedback_wall
                group["poster"] = poster_view(nn, posters_in[nn]) if nn in posters_in else None
                group["persons"] = self._build_persons(
                    nn, gu, roles.get(nn) or {}, now, logins.get(nn) or {},
                    connected=seat_login_persons(seats.get(nn) or {}), seats=circle_seats,
                    connected_icons=seat_login_icons(seats.get(nn) or {}),
                    connected_login_at=seat_login_at(seats.get(nn) or {}))
                group["speaking_person"] = speaking.get(nn)
            group["seats"] = circle_seats
            if prologue.get(nn):
                group["step"] = "prologue"
            groups.append(group)
        return groups

    def _build_links(self, tables: list[str], table_steps: dict) -> list[dict]:
        """A link joins two tables that share a term; none while either is still interviewing."""
        by_table_ids = {nn: self._table_terms.get(nn, []) for nn in tables}
        by_table_set = {nn: set(ids) for nn, ids in by_table_ids.items()}
        links = []
        for i, a in enumerate(tables):
            for b in tables[i + 1:]:
                if table_steps.get(a, 0) == INTERVIEWS_STEP or table_steps.get(b, 0) == INTERVIEWS_STEP:
                    continue
                shared_ids = [tid for tid in by_table_ids[a] if tid in by_table_set[b]]
                if shared_ids:
                    links.append({"a": a, "b": b, "shared": [self.terms[t].label for t in shared_ids],
                                  "shared_ids": shared_ids})
        links.sort(key=lambda link: (link["a"], link["b"]))
        return links

    def _wall_id(self, nn: str, hub) -> Optional[str]:
        """A table's own term id (or words) as its wall term id; None when not on the wall."""
        if not isinstance(hub, str) or not hub.strip():
            return None
        return self._by_hub.get((nn, hub)) or self._by_hub.get((nn, hub.strip().lower()))

    def _group_themes(self, nn: str, payload) -> dict:
        """`themes`, `theme_contrasts`, `themes_version` of group `nn` from its `themes:<nn>`
        payload. A theme keeps only member terms shown on the wall and is dropped without any;
        its anchor and its members are placed by the previous theme layout (theme_layout.py)."""
        p = _dict(payload)
        # shown = holding a slot; a queued (over-cap) term is not on the wall as a node
        shown = {t for t in self._table_terms.get(nn, []) if self.terms[t].slot is not None}
        themes: list[dict] = []
        orders: dict[str, list[str]] = {}
        for th in p.get("themes") if isinstance(p.get("themes"), list) else []:
            if not isinstance(th, dict) or not isinstance(th.get("id"), str) \
                    or not isinstance(th.get("name"), str) or not th["name"].strip():
                continue
            ids: list[str] = []
            for hub in th.get("term_ids") if isinstance(th.get("term_ids"), list) else []:
                tid = self._wall_id(nn, hub)
                if tid is not None and tid in shown and tid not in ids:
                    ids.append(tid)
            if not ids:
                continue
            order: list[str] = []
            for hub in th.get("term_ids") if isinstance(th.get("term_ids"), list) else []:
                tid = self._wall_id(nn, hub)
                if tid is not None and tid not in order:
                    order.append(tid)
            themes.append({"id": th["id"], "name": th["name"].strip(), "term_ids": ids})
            orders[th["id"]] = order
        contrasts: list[dict] = []
        for c in p.get("contrasts") if isinstance(p.get("contrasts"), list) else []:
            if not isinstance(c, dict):
                continue
            a, b = self._wall_id(nn, c.get("a")), self._wall_id(nn, c.get("b"))
            if a is not None and b is not None and a != b and a in shown and b in shown:
                contrasts.append({"a": a, "b": b})
        if themes:
            placed = theme_layout.layout_scope(
                themes, contrasts, orders, half_u=lay.cloud_half_u(), half_v=lay.CLOUD_HALF_V,
                ref_w=self.layout.reference_w_px, ref_h=self.layout.reference_h_px)
            gu = (self._angles.get(nn, 0.0) % 360.0) / 360.0
            for tid, (du, dv) in placed.terms.items():
                if tid in shown:
                    self.terms[tid].pos = {"u": round((gu + du) % 1.0, 6), "v": round(lay.GROUP_V + dv, 6)}
            for th in themes:
                du, dv = placed.anchors[th["id"]]
                th["pos"] = {"u": round((gu + du) % 1.0, 6), "v": round(lay.GROUP_V + dv, 6)}
        sig = tuple((th["id"], th["name"], tuple(th["term_ids"])) for th in themes)
        if sig != self._themes_sig.get(nn):
            self._themes_sig[nn] = sig
            if themes:
                self._themes_version[nn] = self._themes_version.get(nn, 0) + 1
        self._group_themes_now[nn] = themes
        return {"themes": themes, "theme_contrasts": contrasts,
                "themes_version": self._themes_version.get(nn, 0)}

    def _feedback_wall(self, tables: list[str], angles: dict, feedback_in: dict,
                       posters_in: dict) -> dict:
        """The closing feedback round's room-wide graph: each table's feedback keywords as
        terms, a link between the same keyword at two different tables (at most
        `SIM_EDGES_PER_TERM` per term), the groups' themes carried over by matching words,
        and every finished table's poster frozen in place. No group and no person node."""
        entries: list[tuple[str, str, str]] = []
        tables_of: dict[str, set] = {}
        for nn in tables:
            words = _dict(feedback_in.get(nn)).get("keywords")
            seen: set = set()
            for word in words if isinstance(words, list) else []:
                slug = keyword_slug(word)
                if not slug or slug in seen:
                    continue
                seen.add(slug)
                entries.append((nn, slug, word.strip()))
                tables_of.setdefault(slug, set()).add(nn)
        terms = [{"id": f"f{nn}_{slug}", "label": label, "weight": len(tables_of[slug]),
                  "table": nn} for nn, slug, label in entries]
        links: list[dict] = []
        degree: dict[str, int] = {}
        cap = lay.SIM_EDGES_PER_TERM
        for i, (a_nn, a_slug, _a) in enumerate(entries):
            for b_nn, b_slug, _b in entries[i + 1:]:
                a, b = f"f{a_nn}_{a_slug}", f"f{b_nn}_{b_slug}"
                # a_nn == b_nn is a guard: slugs are de-duplicated per table, so it never fires today
                if a_slug != b_slug or a_nn == b_nn:
                    continue
                if degree.get(a, 0) >= cap or degree.get(b, 0) >= cap:
                    continue
                links.append({"a": a, "b": b})
                degree[a], degree[b] = degree.get(a, 0) + 1, degree.get(b, 0) + 1
        links.sort(key=lambda ln: (ln["a"], ln["b"]))
        placed: set = set()
        themes: list[dict] = []
        for nn in tables:
            for th in self._group_themes_now.get(nn, []):
                slugs = {keyword_slug(self.terms[t].label) for t in th["term_ids"] if t in self.terms}
                ids = [t["id"] for t in terms
                       if keyword_slug(t["label"]) in slugs and t["id"] not in placed]
                if ids:
                    placed.update(ids)
                    themes.append({"id": f"fb-{th['id']}", "name": th["name"], "term_ids": ids})
        posters = [dict(view, table=nn) for nn in tables if nn in posters_in
                   for view in [poster_view(nn, posters_in[nn])] if view is not None]
        group_us = [(angles.get(p["table"], 0.0) % 360.0) / 360.0 for p in posters]
        sig = json.dumps([[(t["id"], t["label"], t["weight"]) for t in terms], themes, group_us],
                         sort_keys=True)
        if sig != self._fb_sig:
            prev = {k: (v["u"], v["v"]) for k, v in self._fb_result.get("terms", {}).items()}
            try:
                result = lay.FeedbackLayout(self.layout).layout(
                    [{"id": t["id"], "label": t["label"], "weight": t["weight"]} for t in terms],
                    themes, group_us, prev=prev)
            except Exception:  # noqa: BLE001 -- the wall keeps its last layout
                result = self._fb_result
            self._fb_sig, self._fb_result = sig, result
            self._fb_version += 1
        pos_t, pos_th = self._fb_result.get("terms", {}), self._fb_result.get("themes", {})

        def at(found) -> dict:
            if isinstance(found, dict):
                return {"u": round(float(found.get("u", 0.0)), 6),
                        "v": round(float(found.get("v", 0.0)), 6)}
            return {"u": 0.0, "v": lay.GROUP_V}

        for t in terms:
            t["pos"] = at(pos_t.get(t["id"]))
        for th in themes:
            th["pos"] = at(pos_th.get(th["id"]))
        return {"active": True, "version": self._fb_version, "terms": terms, "links": links,
                "themes": themes, "contrasts": [], "posters": posters}

    def _terms_output(self) -> list[dict]:
        out = []
        for tid in sorted(self.terms, key=lambda i: int(i[1:])):
            rec = self.terms[tid]
            persons = list(rec.authors.get(rec.slot["table"]) or []) if rec.slot is not None else []
            out.append({"id": rec.id, "label": rec.label, "surfaces": list(rec.surfaces),
                        "tables": dict(rec.tables), "weight": rec.weight,
                        "added_at": rec.added_at, "shared_at": rec.shared_at,
                        "slot": rec.slot, "lane": rec.lane, "pos": rec.pos,
                        "person": persons[0] if persons else None, "persons": persons,
                        "hub_ids": dict(rec.hub_ids)})
        return out

    # --- one update -----------------------------------------------------------------------
    def update(self, intents: Sequence[ViewIntent], *, now_ms: int) -> dict:
        intents = list(intents)
        layout = self.layout
        seats_in = _by_prefix(intents, "seats:")
        terms_in = _by_prefix(intents, "terms:")
        table_in = {nn: _dict(p) for nn, p in _by_prefix(intents, "table:").items()}
        themes_in = _by_prefix(intents, THEMES_PREFIX)
        posters_in = _by_prefix(intents, POSTER_PREFIX)
        feedback_in = _by_prefix(intents, FEEDBACK_PREFIX)
        all_tables = sorted(set(seats_in) | set(terms_in) | set(table_in))

        seats = {nn: _dict(seats_in.get(nn)) for nn in all_tables}
        terms_in_table = {nn: _dict(terms_in.get(nn)) for nn in all_tables}
        roles = {nn: read_roles(table_in.get(nn, {}).get("roles")) for nn in all_tables}
        logins = {nn: _dict(table_in.get(nn, {}).get("login")) for nn in all_tables}
        sort = {nn: bool(table_in.get(nn, {}).get("sort")) for nn in all_tables}
        prologue = {nn: bool(table_in.get(nn, {}).get("prologue")) for nn in all_tables}
        released = {nn: bool(table_in.get(nn, {}).get("released")) for nn in all_tables}
        role_finding = {nn: table_in.get(nn, {}).get("role_finding") for nn in all_tables}
        logged_in = {nn: bool(table_in.get(nn, {}).get("logged_in")) for nn in all_tables}
        speaking = {nn: (table_in.get(nn, {}).get("speaking")
                         if table_in.get(nn, {}).get("speaking") in PERSONS else None)
                    for nn in all_tables}

        cue = cue_state(intents, layout)
        cue_index = cue["cue_index"]
        if cue["grid_hidden_for_time_travel"]:
            self.grid_hidden_for_time_travel = True
        feedback_mode = any(bool(table_in.get(nn, {}).get("feedback")) for nn in all_tables) \
            or cue["feedback"]
        table_steps = {nn: table_workshop_step(sort[nn], prologue[nn], released[nn])
                       for nn in all_tables}
        workshop_step = max(table_steps.values(), default=0)
        if isinstance(cue["step"], int):
            workshop_step = cue["step"]

        start = _intent(intents, ROOM_START)
        room_started = start is not None
        started_at = _dict(start.payload).get("at") if start is not None else None
        if isinstance(started_at, bool) or not isinstance(started_at, (int, float)):
            started_at = None

        # tables the layout has no wall for are not shown (spare tables)
        tables = [nn for nn in all_tables if nn.isdigit() and int(nn) in layout.groups]
        homes = layout.home_angles_fixed_wall(tables)
        angles = dict(homes)

        for nn in tables:
            self._table_terms.setdefault(nn, [])
            self._table_term_set.setdefault(nn, set())
            self._table_slots.setdefault(nn, {})
            self._table_queue.setdefault(nn, [])

        new_assocs: list[tuple] = []
        for nn in tables:
            b = _without_feedback_only(terms_in_table[nn])
            table_rank: dict[str, int] = {}
            authors = _term_persons(b)
            entry_of: dict[str, dict] = {}
            for e in b.get("terms") or []:
                if isinstance(e, dict) and isinstance(e.get("term"), str) and not e.get("demo"):
                    entry_of.setdefault(e["term"], e)
            for pos, (raw_term, count, _mentions) in enumerate(ranked_terms_with_counts(b)):
                tid = self._identify(nn, entry_of[raw_term], now_ms)
                if tid is None:
                    continue
                table_rank[tid] = pos
                rec = self.terms[tid]
                rec.tables[nn] = count
                who = authors.get(raw_term) or ()
                known = rec.authors.setdefault(nn, [])
                for p in PERSONS:
                    if p in who and p not in known:
                        known.append(p)
                if not known:
                    del rec.authors[nn]
                if tid not in self._table_term_set[nn]:
                    self._table_term_set[nn].add(tid)
                    self._table_terms[nn].append(tid)
                    new_assocs.append((nn, tid))
            self._table_rank[nn] = table_rank
        for nn, tid in new_assocs:
            rec = self.terms[tid]
            if len(rec.tables) == 1 and rec.slot is None and rec.lane is None:
                self._assign_or_queue(nn, tid)

        links = self._build_links(tables, table_steps)
        self._angles = angles
        self._place_terms(tables, roles, seats, angles)
        groups = self._build_groups(tables, angles, homes, table_steps, roles, now_ms, prologue,
                                    speaking, logins, seats, role_finding, feedback_mode,
                                    themes_in, posters_in)

        if self.room_state == ROOM_STATE_START and (workshop_step > 0 or any(logged_in.values())
                                                      or room_started):
            self.room_state = ROOM_STATE_RUNNING
        wall_hint = room_wall_hint(
            table_wall_hint(role_finding[nn], sort[nn], prologue[nn], released[nn], room_started)
            for nn in tables)
        if isinstance(cue["hint"], str):
            wall_hint = cue["hint"]
        phase_key = room_phase_key(
            table_phase_key(role_finding[nn], sort[nn], prologue[nn], released[nn]) for nn in tables)
        cue_key = cue["master_timer_phase_key"]
        if isinstance(cue_key, str) and PHASE_KEY_RANK.get(cue_key, -1) > PHASE_KEY_RANK.get(phase_key, -1):
            phase_key = cue_key      # the cue table's timer key moves the timer on (one-way)
        if feedback_mode:
            phase_key = "feedback"
        if phase_key != self._phase_started_key:
            self._phase_started_key = phase_key
            self._phase_started_at_ms = now_ms

        out = {"schema": SCHEMA, "groups": groups, "links": links, "terms": self._terms_output(),
               "workshop_step": workshop_step, "wall_hint": wall_hint,
               "room_state": self.room_state, "phase_started_at_ms": self._phase_started_at_ms,
               "phase_key": phase_key}
        if cue_index is not None:
            out["room_cue_index"] = cue_index
            out["master_timer_phase_key"] = cue["master_timer_phase_key"]
            out["cue_milestones"] = cue["milestones"]
        if self.grid_hidden_for_time_travel:
            out["grid_hidden_for_time_travel"] = True
        if feedback_mode:
            out["feedback_round"] = True
            out["feedback_wall"] = self._feedback_wall(tables, angles, feedback_in, posters_in)
        if cue["goodbye"]:
            out["goodbye"] = True
        queue = _intent(intents, SPEAK_QUEUE)
        speak_queue = speak_queue_view(queue.payload) if queue is not None else None
        if speak_queue is not None:
            out["speak_queue"] = speak_queue
        if isinstance(started_at, (int, float)):
            out["room_started_at"] = started_at
        started = room_role_finding_started_at(role_finding)
        if started is not None:
            out["role_finding_started_at"] = started
        out["timer"] = [{"wall": w, "pos": layout.master_timer_pos(w)} for w in layout.timer_walls]
        out["room_mode"] = room_mode(intents, layout)
        return out
