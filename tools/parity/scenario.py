# tools/parity/scenario.py
"""Scenario files of the parity harness (design section 5): one script, both builds."""
from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from tools.parity.matrix import SURFACES

SCHEMA = "cothinker-parity-scenario/1"
HERE = Path(__file__).resolve().parent
SCENARIO_DIR = HERE / "scenarios"
SPEECH = HERE / "fixtures" / "speech.toml"
QUOTE_SPEECH = HERE / "fixtures" / "quote-wall.toml"
DOMAINS = ("workshop", "production", "quote-wall")
ACTIONS: dict[str, tuple[str, ...]] = {
    "cue": ("cue",), "join": ("table", "seat", "mic"), "leave": ("table", "seat"),
    "reconnect": ("table", "seat"), "mic": ("table", "seat", "state"),
    "say": ("table", "seat", "line"), "tap": ("table", "seat", "control"), "desk": ("action",),
    "stt": ("table", "event"), "wait": (), "checkpoint": (), "macro": ("name",),
    "phase": ("phase",), "chat": ("group", "line"),
}
# the quote wall's steps (surfaces/quote_wall/surface.toml, section "variants")
QUOTE_ACTIONS: dict[str, tuple[str, ...]] = {
    "quota": ("fraction", "margin_s"), "choose": ("option",), "crew": ("text",), "speech": ("line",),
    "model": ("mode",), "record": ("op",), "audio": ("seconds",), "net": ("op",), "complete": (),
    "seed": ("posters",), "curate": ("action",), "next": (), "tick": ("seconds",), "purge": (),
}
ACTIONS.update(QUOTE_ACTIONS)
DOMAIN_ACTIONS = {
    "workshop": frozenset(ACTIONS) - {"phase", "chat"} - frozenset(QUOTE_ACTIONS),
    "production": frozenset({"phase", "chat", "wait", "checkpoint", "macro"}),
    "quote-wall": frozenset({"phase"}) | frozenset(QUOTE_ACTIONS),
}
QUOTE_MODEL_MODES = ("ok", "unavailable", "no-verbatim", "no-candidates", "timeout")
QUOTE_CURATE = ("wrong-password", "open", "deactivate", "reactivate")
MIC_JOIN = ("allowed", "blocked", "busy", "hang")
MIC_STATES = MIC_JOIN + ("suspended", "resume")
WAITS = ("turn-timeout", "dead-seat-skip", "mic-amber", "settle")
STT_EVENTS = ("drop", "restore")
CONTROLS = ("pick", "speak", "done", "enroll", "start", "queue")
DESK_ACTIONS = ("skip_roles", "pass_turn", "next_step", "back", "room_transition", "force_start",
                "release_seat")
_NOT_ARGS = ("id", "do", "expect")


@dataclass(frozen=True)
class Step:
    id: str
    do: str
    args: Mapping
    expect: Mapping


@dataclass(frozen=True)
class Scenario:
    id: str
    title: str
    domain: str
    tables: tuple
    browser_seats: Mapping
    surfaces: tuple
    steps: tuple
    path: Path | None


def parse(doc: dict, path: Path | None = None) -> Scenario:
    steps = tuple(Step(id=s["id"], do=s["do"], args={k: v for k, v in s.items() if k not in _NOT_ARGS},
                       expect={k: tuple(v) for k, v in (s.get("expect") or {}).items()})
                  for s in doc.get("steps", []))
    return Scenario(id=doc["id"], title=doc.get("title", ""), domain=doc["domain"],
                    tables=tuple(str(t) for t in doc.get("tables", [])),
                    browser_seats={str(k): tuple(v) for k, v in (doc.get("browser_seats") or {}).items()},
                    surfaces=tuple(doc.get("surfaces", [])), steps=steps, path=path)


def load(path: Path) -> Scenario:
    path = Path(path)
    return parse(tomllib.loads(path.read_text(encoding="utf-8")), path)


# the template formats whose level-3 scenarios are generated (templates/<template>/level3.toml)
PROFILES = (("inscribe", "workshop"), ("inscribe", "production"), ("quote-wall", "example"))


def generated(template: str, fmt: str, *, listed_only: bool = False) -> list[Scenario]:
    """ADR 0035 rule 4: the scenarios generated from the declared variants of one format."""
    from tools.parity import generate
    profile = generate.load_profile(template, fmt)
    return [parse(d) for d in generate.generate(profile, generate.declared(profile), listed_only=listed_only)]


def for_format(template: str, fmt: str, *, listed_only: bool = False) -> list[Scenario]:
    """Generated scenarios of one format plus the hand-written files of its domain."""
    from tools.parity import generate
    domain = generate.load_profile(template, fmt)["domain"]
    hand = [load(p) for p in sorted(SCENARIO_DIR.glob("*.toml"))]
    return generated(template, fmt, listed_only=listed_only) + [s for s in hand if s.domain == domain]


def load_all(directory: Path = SCENARIO_DIR) -> list[Scenario]:
    """Hand-written files; for the public directory also every generated scenario."""
    hand = [load(p) for p in sorted(Path(directory).glob("*.toml"))]
    if Path(directory) != SCENARIO_DIR:
        return hand
    return [s for t, f in PROFILES for s in generated(t, f)] + hand


def speech_lines(path: Path = SPEECH) -> dict[str, str]:
    return dict(tomllib.loads(Path(path).read_text(encoding="utf-8")).get("lines", {}))


QUOTE_SPEECH_ENV = "PARITY_QUOTE_WALL_SPEECH"   # an instance's own speech lines (same keys)


def quote_speech(path: Path | None = None) -> dict[str, list[str]]:
    """What the fake STT hears at the quote wall: key -> the sentences (none for silence)."""
    path = path or os.environ.get(QUOTE_SPEECH_ENV) or QUOTE_SPEECH
    return {k: list(v) for k, v in tomllib.loads(Path(path).read_text(encoding="utf-8")).get("lines", {}).items()}


def _seat_ok(st: dict) -> bool:
    return "seat" not in st or (isinstance(st["seat"], int) and 1 <= st["seat"] <= 5)


def _values_ok(do: str, st: dict) -> bool:
    if not _seat_ok(st):
        return False
    if do == "join":
        return st["mic"] in MIC_JOIN
    if do == "mic":
        return st["state"] in MIC_STATES
    if do == "tap":
        return st["control"] in CONTROLS
    if do == "desk":
        return st["action"] in DESK_ACTIONS
    if do == "stt":
        return st["event"] in STT_EVENTS
    if do == "say":
        return st.get("speaker", "known") in ("known", "unknown")
    if do == "quota":
        return all(isinstance(st[k], (int, float)) and st[k] >= 0 for k in ("fraction", "margin_s")) and st["fraction"] <= 1
    if do == "model":
        return st["mode"] in QUOTE_MODEL_MODES
    if do == "record":
        return st["op"] in ("start", "stop")
    if do == "net":
        return st["op"] in ("drop", "restore")
    if do == "curate":
        return st["action"] in QUOTE_CURATE
    if do == "speech":
        return st["line"] in quote_speech()
    if do in ("audio", "tick"):
        return isinstance(st["seconds"], (int, float)) and st["seconds"] > 0
    if do == "seed":
        return isinstance(st["posters"], int) and st["posters"] >= 1
    if do == "wait":
        sec = st.get("seconds")
        return (isinstance(sec, (int, float)) and sec > 0) or st.get("until") in WAITS
    return True


def validate(doc: dict, *, stem: str | None, rows: Mapping[str, str], lines: set[str]) -> set[str]:
    failed: set[str] = set()
    if doc.get("schema") != SCHEMA:
        failed.add("S-schema")
    if stem is not None and doc.get("id") != stem:
        failed.add("S-id-file")
    domain = doc.get("domain")
    if domain in DOMAINS:
        allowed = DOMAIN_ACTIONS[domain]
    else:
        failed.add("S-domain")
        allowed = frozenset(ACTIONS)
    surfaces = list(doc.get("surfaces", []))
    if not surfaces or any(s.split(":", 1)[0] not in SURFACES for s in surfaces):
        failed.add("S-surfaces")
    tables = [str(t) for t in doc.get("tables", [])]
    for nn, seats in (doc.get("browser_seats") or {}).items():
        if str(nn) not in tables or any(not isinstance(s, int) or not 1 <= s <= 5 for s in seats):
            failed.add("S-tables")
    seen: set[str] = set()
    for st in doc.get("steps", []):
        sid = st.get("id")
        if not sid or sid in seen:
            failed.add("S-step-id-unique")
        seen.add(sid)
        do = st.get("do")
        if do not in allowed:
            failed.add("S-action-known")
            continue
        if any(f not in st for f in ACTIONS[do]):
            failed.add("S-action-fields")
            continue
        if "table" in st and str(st["table"]) not in tables:
            failed.add("S-tables")
        if not _values_ok(do, st):
            failed.add("S-value")
        if do in ("say", "chat") and st.get("line") not in lines:
            failed.add("S-line-known")
        for surf, ids in (st.get("expect") or {}).items():
            if surf not in surfaces:
                failed.add("S-expect-surface")
            for rid in ids:
                if rows.get(rid) != surf:
                    failed.add("S-expect-row")
    return failed
