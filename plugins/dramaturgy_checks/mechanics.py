# CoThinker — plugins/dramaturgy_checks/mechanics.py: mechanical dramaturgy
# checks (issue #74)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Deterministic checks over a piece's scenes, ported from the long format's
`dramaturgie/mechanik.py`: name stability, figures that speak without
existing in the cast (or never appear at all), planned cast vs who actually
speaks, a figure named before its first entrance, Chekhov candidates, form
distribution, speaking share, and focus on the main conflict. No model call,
no judgement beyond counting: a `Finding` carries no score, only what is
there, with a scene and a severity next to it.

**Speaker-line parsing is the one fragile step, so it stays defensive**: if
`speeches()` recognizes no speaker line in a scene (a song without speaker
markers, a prose draft, a chorus without a marker), every speaker-dependent
check for that scene produces no finding at all for it -- a missing finding
costs only an opportunity, a wrong one costs trust.

**Chekhov candidates and the focus check are German-only** (same limitation
as the archive): German capitalizes every noun, which is what the heuristic
leans on; the generated Chekhov finding text itself stays German on purpose
(issue #74), unlike every other finding text in this module.

**No production-phase gate on form distribution.** The archive gated this
check behind a workflow phase because a scene's form there was still a
proposal before that phase. In this piece model a scene's `form` is already
the group's committed choice the moment `revise_scene` writes it, so the
gate does not apply here -- a deliberate shape deviation from the source.
"""
from __future__ import annotations

import difflib
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field

SEVERITY_RANK = {"hard": 0, "suspicion": 1, "hint": 2}


@dataclass(frozen=True)
class Finding:
    check: str
    severity: str                      # "hard" | "suspicion" | "hint"
    scene: int | None
    text: str

    def as_dict(self) -> dict:
        return {"check": self.check, "severity": self.severity,
                "scene": self.scene, "text": self.text}


@dataclass(frozen=True)
class Speech:
    """One recognized speaker line: who, what, which line of the scene."""
    label: str
    text: str
    line: int


@dataclass(frozen=True)
class Candidate:
    """A Chekhov candidate: a word that occurs more than once in a scene and
    never again afterwards. `sentence` is where it stands -- context for a
    later judge-model call (out of scope here, issue #74's "Out")."""
    word: str
    scene: int
    count: int
    sentence: str = ""


@dataclass
class SceneView:
    """Everything the checks need, read from the piece once. `texts`,
    `forms`, `speeches` and `cast` are keyed by scene id; `scene_ids` is
    the dramaturgical (not insertion) order."""
    figures: list[str] = field(default_factory=list)
    scene_ids: list[int] = field(default_factory=list)
    texts: dict[int, str] = field(default_factory=dict)
    forms: dict[int, str] = field(default_factory=dict)
    speeches: dict[int, list[Speech]] = field(default_factory=dict)
    cast: dict[int, list[str]] = field(default_factory=dict)
    main_conflict: str = ""

    def scenes_with_speakers(self) -> list[int]:
        return [n for n in self.scene_ids if self.speeches.get(n)]

    def figure_for(self, label: str) -> str | None:
        key = _key(label)
        for name in self.figures:
            if _key(name) == key:
                return name
        return None


# ---------------------------------------------------------------------------
# Recognizing speaker lines
# ---------------------------------------------------------------------------

#: Labels that are not a figure but still open a speaker line; they never
#: count towards speaking share and are never reported as an unknown figure.
COLLECTIVE_LABELS = frozenset({
    "chor", "alle", "beide", "gruppe", "ensemble", "chorus",
    "all", "both", "choir", "group", "everyone",
})

#: Line starts that look like a speaker line (word + colon) but are
#: structure: a scene header, a model reply's own header fields, form
#: markers.
STRUCTURE_WORDS = frozenset({
    "szene", "titel", "kurz", "kurzbeschreibung", "zusammenfassung",
    "anders gemacht", "anders", "ort", "zeit", "anlass", "form", "figuren",
    "ton", "was passiert", "was anders", "kernsaetze", "kernsätze", "regie",
    "pause", "ende", "dauer", "personen", "besetzung", "akt", "bild",
    "prolog", "epilog", "vorspiel", "nachspiel", "musik", "licht", "video",
    "scene", "title", "short", "summary", "done differently", "place", "time",
    "occasion", "characters", "cast", "tone", "act", "prologue", "epilogue",
    "music", "light", "duration", "end",
})

#: Form markers (verse/chorus/...): not a speaker, unless a name follows in
#: parentheses (`VERSE (MIRA)`), which then IS the speaker of the block.
MARKER_WORDS = frozenset({
    "strophe", "refrain", "hook", "bridge", "intro", "outro", "vers",
    "part", "chorus", "pre-chorus", "prechorus", "coda", "zwischenspiel",
    "instrumental", "beat", "teil", "verse", "interlude",
})

#: `VERSE (MIRA)` / `HOOK (ALL)` -- a marker with a speaker.
MARKER_WITH_NAME = re.compile(r"^([^()\d]{1,20}?)\s*\(([^()]{1,40})\)\s*$")

#: Inline stage direction in a speech: `MIRA:(not looking up)line.`
INLINE_STAGE_DIRECTION = re.compile(r"\([^()]*\)")

MARKDOWN_CHARS = "*#`>_-— \t"


def _key(word: str) -> str:
    return unicodedata.normalize("NFC", (word or "")).strip().casefold()


def _strip_markdown(line: str) -> str:
    return line.strip().strip(MARKDOWN_CHARS).strip()


def _base_word(label: str) -> str:
    stripped = re.sub(r"[\d.,;!?/]+", " ", label)
    stripped = INLINE_STAGE_DIRECTION.sub(" ", stripped)
    return " ".join(stripped.split()).casefold()


def _is_uppercase(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    return bool(letters) and all(c.isupper() for c in letters)


def _label_looks_like_name(label: str) -> bool:
    without_direction = INLINE_STAGE_DIRECTION.sub(" ", label).strip()
    if not without_direction or len(without_direction) > 40:
        return False
    if len(without_direction.split()) > 4:
        return False
    if not any(c.isalpha() for c in without_direction):
        return False
    return all(c.isalpha() or c in " -.'’/&" for c in without_direction)


def _label_name(label: str) -> str:
    return " ".join(INLINE_STAGE_DIRECTION.sub(" ", label).replace(".", " ").split())


def _strip_stage_direction(text: str) -> str:
    return " ".join(INLINE_STAGE_DIRECTION.sub(" ", text or "").split())


def speeches(text: str, figures=()) -> list[Speech]:
    """All recognized speaker lines of a scene, in order.

    Two passes, and the second only runs if the first finds nothing: strict
    first -- only an all-caps label, the way every form template writes it.
    If that finds nothing, a second pass also accepts a lower-case `Name:`,
    but only for a name that is actually in `figures`, and only in the
    colon form."""
    found = _speeches_pass(text, allowed=None)
    if found:
        return found
    names = {_key(n) for n in figures if (n or "").strip()}
    names |= COLLECTIVE_LABELS
    if not names:
        return []
    return _speeches_pass(text, allowed=names)


def _speeches_pass(text: str, allowed) -> list[Speech]:
    result: list[Speech] = []
    block: str | None = None
    for number, raw in enumerate((text or "").splitlines(), start=1):
        line = _strip_markdown(raw)
        if not line:
            block = None
            continue
        if line.startswith("("):
            block = None
            continue

        head, sep, rest = line.partition(":")
        if sep and _label_looks_like_name(head):
            name = _label_name(head)
            if _base_word(head) not in STRUCTURE_WORDS and _allowed(name, allowed):
                result.append(Speech(name, _strip_stage_direction(rest), number))
                block = None
                continue

        if allowed is None:
            match = MARKER_WITH_NAME.match(line)
            if match and _base_word(match.group(1)) in MARKER_WORDS:
                name = _label_name(match.group(2))
                block = name if _allowed(name, allowed) else None
                continue

            if _base_word(line) in MARKER_WORDS:
                block = None
                continue

            if not sep and _label_looks_like_name(line) \
                    and _base_word(line) not in STRUCTURE_WORDS:
                name = _label_name(line)
                if _allowed(name, allowed):
                    block = name
                    continue

        if block is not None:
            content = _strip_stage_direction(line)
            if content:
                result.append(Speech(block, content, number))
    return result


def _allowed(name: str, allowed) -> bool:
    if allowed is None:
        return _is_uppercase(name)
    return _key(name) in allowed


# ---------------------------------------------------------------------------
# Building a SceneView from a piece
# ---------------------------------------------------------------------------

def _live_scenes(piece: dict) -> list[dict]:
    return [s for s in piece.get("scenes", []) if not s.get("removed", False)]


def from_piece(piece: dict, language: str = "de") -> SceneView:
    cast = piece.get("cast", [])
    by_id = {c["id"]: c for c in cast}
    figures = [c["name"] for c in cast if (c.get("name") or "").strip()]
    view = SceneView(figures=figures)
    for scene in sorted(_live_scenes(piece), key=lambda s: s.get("order", 0)):
        scene_id = scene["id"]
        text = (scene.get("text") or {}).get(language, "")
        view.scene_ids.append(scene_id)
        view.texts[scene_id] = text
        view.forms[scene_id] = (scene.get("form") or "").strip()
        view.speeches[scene_id] = speeches(text, figures)
        view.cast[scene_id] = [by_id[i]["name"] for i in scene.get("cast_ids", []) if i in by_id]
    view.main_conflict = (piece.get("frame") or {}).get("main_conflict", "") or ""
    return view


# ---------------------------------------------------------------------------
# The checks
# ---------------------------------------------------------------------------

#: From which similarity an unknown speaker label counts as a **variant** of
#: a known figure, not a ghost figure. `difflib`, not Levenshtein: stdlib,
#: no new dependency.
SIMILARITY_THRESHOLD = 0.8

#: Speaking share below which a figure is reported.
SPEAKING_SHARE_THRESHOLD = 0.03

#: How many Chekhov candidates are reported at most.
MAX_CANDIDATES = 8


def name_stability(view: SceneView) -> list[Finding]:
    """Speaker labels that **resemble** a figure without being it -- the
    same model writing "Leyla" in one scene and "Layla" in another."""
    if not view.figures:
        return []
    findings: list[Finding] = []
    seen: set[tuple[str, str]] = set()
    for scene_id in view.scenes_with_speakers():
        for speech in view.speeches[scene_id]:
            if _key(speech.label) in COLLECTIVE_LABELS:
                continue
            if view.figure_for(speech.label) is not None:
                continue
            close = difflib.get_close_matches(
                _key(speech.label), [_key(n) for n in view.figures],
                n=1, cutoff=SIMILARITY_THRESHOLD)
            if not close:
                continue
            figure = next(n for n in view.figures if _key(n) == close[0])
            if (speech.label, figure) in seen:
                continue
            seen.add((speech.label, figure))
            findings.append(Finding(
                "name_stability", "hard", scene_id,
                f'In scene {scene_id}, "{speech.label}" speaks -- the cast '
                f'list has "{figure}". One of the two names is misspelled.'))
    return findings


def ghost_figures(view: SceneView) -> list[Finding]:
    """Two directions: a speaker with no cast entry (hard), and a figure
    that speaks nowhere and is mentioned nowhere (hint)."""
    findings: list[Finding] = []
    known = {_key(n) for n in view.figures} | COLLECTIVE_LABELS
    similar = [_key(n) for n in view.figures]
    seen: set[str] = set()
    for scene_id in view.scenes_with_speakers():
        for speech in view.speeches[scene_id]:
            key = _key(speech.label)
            if key in known or key in seen:
                continue
            if difflib.get_close_matches(key, similar, n=1, cutoff=SIMILARITY_THRESHOLD):
                continue  # reported by name_stability, not this check
            seen.add(key)
            findings.append(Finding(
                "ghost_figures", "hard", scene_id,
                f'In scene {scene_id}, "{speech.label}" speaks -- this figure '
                f'is not in your cast list.'))

    if not view.texts:
        return findings
    for name in view.figures:
        speaks = any(
            _key(s.label) == _key(name)
            for scene_id in view.scenes_with_speakers() for s in view.speeches[scene_id])
        if speaks:
            continue
        mentioned = any(_mentioned(name, text) for text in view.texts.values())
        if mentioned:
            continue
        findings.append(Finding(
            "ghost_figures", "hint", None,
            f'"{name}" is in the cast list but speaks in no scene and is '
            f'mentioned in none.'))
    return findings


def _mentioned(name: str, text: str) -> bool:
    if not (name or "").strip():
        return False
    return re.search(rf"(?<!\w){re.escape(name.strip())}(?!\w)", text or "",
                      re.IGNORECASE) is not None


def cast_vs_speakers(view: SceneView) -> list[Finding]:
    """Planned cast against the text, in both directions. `suspicion`, not
    `hard`, either way: the planned cast is a planning field, the scene text
    is the result -- which one should follow the other is for the group."""
    findings: list[Finding] = []
    for scene_id in view.scenes_with_speakers():
        planned = view.cast.get(scene_id) or []
        if not planned:
            continue
        speaking = {
            _key(s.label) for s in view.speeches[scene_id]
            if _key(s.label) not in COLLECTIVE_LABELS}
        for name in planned:
            if _key(name) not in speaking:
                findings.append(Finding(
                    "cast_vs_speakers", "suspicion", scene_id,
                    f'{name} is in the planned cast of scene {scene_id} but '
                    f'speaks no line there.'))
        planned_keys = {_key(n) for n in planned}
        for label in dict.fromkeys(
                s.label for s in view.speeches[scene_id]
                if _key(s.label) not in COLLECTIVE_LABELS):
            if _key(label) in planned_keys:
                continue
            if view.figure_for(label) is None:
                continue  # reported by ghost_figures
            findings.append(Finding(
                "cast_vs_speakers", "suspicion", scene_id,
                f'{label} speaks in scene {scene_id} but is not in its '
                f'planned cast.'))
    return findings


def first_appearance(view: SceneView) -> list[Finding]:
    """Per figure, the scene of their first entrance -- and whether they
    were already named by name before that. Not a hard error: naming a
    figure before they enter is an old and legitimate device, but it's also
    the most common place a figure turns out to know something it couldn't
    -- hence a suspicion, not a hint."""
    findings: list[Finding] = []
    for name in view.figures:
        first = None
        for scene_id in view.scenes_with_speakers():
            if any(_key(s.label) == _key(name) for s in view.speeches[scene_id]):
                first = scene_id
                break
        if first is None:
            continue
        earlier = [
            n for n in view.scene_ids
            if n < first and _mentioned(name, view.texts.get(n, ""))]
        if not earlier:
            continue
        findings.append(Finding(
            "first_appearance", "suspicion", earlier[0],
            f'{name} is already named in scene {earlier[0]}, but only speaks '
            f'for the first time in scene {first} -- check whether it\'s '
            f'explained there how we already know them.'))
    return findings


#: Words that are capitalized but are never a "loaded object": sentence
#: starts, forms of address, verbs without object character. Deliberately
#: SHORT -- a long list would swallow exactly the objects this check is
#: after. German-only, like the heuristic itself.
CHEKHOV_STOPWORDS = frozenset({
    "aber", "also", "auch", "dann", "dass", "denn", "doch", "eine", "einen",
    "einer", "eines", "erst", "haben", "hatte", "heute", "hier", "immer",
    "jetzt", "kann", "komm", "kommt", "mehr", "musst", "nein", "nicht",
    "nichts", "noch", "nur", "oder", "schon", "sein", "sich", "sind", "sonst",
    "und", "vielleicht", "warum", "weil", "wenn", "wieder", "wirklich",
    "willst", "wollen", "dieses", "diese", "dieser", "jedes", "jede", "jeder",
    "alles", "etwas", "irgendwas", "okay", "danke", "bitte", "genau",
})

CAPITALIZED_WORD = re.compile(r"(?<!\w)([A-ZÄÖÜ][a-zäöüß]{3,})(?!\w)")

#: What may stand right before a word for its capitalization to mean nothing:
#: sentence start, line start, an opening bracket, a dash, a colon (a
#: speaker line!), a quotation mark.
SENTENCE_START = re.compile(r"(?:^|[.!?:;()\[\]\"„“»«…—–]|\.\.\.)\s*$")


def _mid_sentence(text: str, match: re.Match) -> bool:
    """Is the word in the middle of a sentence -- is its capitalization real?
    German capitalizes nouns, but every word is capitalized at a sentence's
    start too; a word that only ever shows up at a sentence start carries no
    information about whether it is an object."""
    before = text[max(0, match.start() - 40):match.start()]
    return not SENTENCE_START.search(before)


def chekhov_candidates(view: SceneView, language: str = "de") -> list[Candidate]:
    """Words that occur more than once in a scene and never again
    afterwards. A heuristic, and a noisy one -- without part-of-speech
    tagging it cannot tell an object from any other noun. German-only."""
    if language != "de":
        return []
    forbidden = {_key(n) for n in view.figures} | COLLECTIVE_LABELS | CHEKHOV_STOPWORDS
    last_seen: dict[str, int] = {}
    counts: dict[int, Counter] = {}
    for scene_id in view.scene_ids:
        found = Counter()
        text = view.texts.get(scene_id, "")
        for match in CAPITALIZED_WORD.finditer(text):
            word = match.group(1)
            if _key(word) in forbidden:
                continue
            last_seen[_key(word)] = scene_id
            if _mid_sentence(text, match):
                found[word] += 1
        counts[scene_id] = found

    if len(view.scene_ids) < 2:
        return []
    candidates: list[Candidate] = []
    for scene_id in view.scene_ids[:-1]:
        for word, count in counts[scene_id].items():
            if count < 2 or last_seen.get(_key(word)) != scene_id:
                continue
            candidates.append(Candidate(
                word, scene_id, count, _sentence_with(view.texts.get(scene_id, ""), word)))
    candidates.sort(key=lambda c: (-c.count, c.scene, c.word))
    return candidates[:MAX_CANDIDATES]


def _sentence_with(text: str, word: str) -> str:
    for piece in re.split(r"(?<=[.!?])\s+|\n+", text or ""):
        tight = " ".join(piece.split())
        if tight and re.search(rf"(?<!\w){re.escape(word)}(?!\w)", tight):
            return tight[:200]
    return ""


def chekhov_findings(view: SceneView, language: str = "de") -> list[Finding]:
    """The candidate list as findings -- `hint`, never more. The generated
    text stays German on purpose (issue #74): the Chekhov check is German
    only, and translating its own output would misrepresent what it found."""
    return [
        Finding(
            "chekhov", "hint", c.scene,
            f'„{c.word}“ kommt in Szene {c.scene} {c.count}-mal vor und '
            f'danach in keiner Szene mehr.')
        for c in chekhov_candidates(view, language)
    ]


#: Form classes that are not a dialog scene.
NON_DIALOG_FORMS = ("monologue", "choir", "song", "rap")

#: First-scene rule from the scene prompt: scene 1 is never a monologue or a
#: song.
FIRST_SCENE_FORBIDDEN_FORMS = ("monologue", "song")

#: Clumping: this many non-dialog scenes in a row is too many.
CLUMP_SIZE = 3


def _form_class(form: str) -> str:
    value = _key(form)
    for name in NON_DIALOG_FORMS:
        if name in value:
            return name
    return "dialog" if value else ""


def form_distribution(view: SceneView) -> list[Finding]:
    """How many scenes per form, where they clump, and the three rules from
    the scene prompt: dialog is the default, at most one non-dialog scene
    per three, scene 1 is never a monologue or a song.

    Only **confirmed** forms (`scene.form`), never a proposal -- there is no
    separate proposal field in this piece model, so this always applies
    (see the module docstring for the archive's production-phase gate,
    which does not carry over)."""
    with_form = [n for n in view.scene_ids if _form_class(view.forms.get(n, ""))]
    if not with_form:
        return []
    findings: list[Finding] = []
    classes = {n: _form_class(view.forms[n]) for n in with_form}

    first = min(view.scene_ids)
    if classes.get(first) in FIRST_SCENE_FORBIDDEN_FORMS:
        findings.append(Finding(
            "form_distribution", "hard", first,
            f'Scene {first} is a {view.forms[first]}. The first scene should '
            f'never be a monologue or a song -- it has to show who\'s there '
            f'and what it\'s about.'))

    non_dialog = [n for n in with_form if classes[n] != "dialog"]
    allowed = max(1, len(with_form) // 3)
    if len(non_dialog) > allowed:
        names = ", ".join(f"scene {n}" for n in non_dialog)
        findings.append(Finding(
            "form_distribution", "hint", None,
            f'Of {len(with_form)} scenes with a chosen form, {len(non_dialog)} '
            f'are not dialog scenes ({names}). The rule is at most one '
            f'non-dialog scene per three.'))

    run: list[int] = []
    for n in with_form:
        if classes[n] != "dialog":
            run.append(n)
            continue
        if len(run) >= CLUMP_SIZE:
            findings.append(_clump(run))
        run = []
    if len(run) >= CLUMP_SIZE:
        findings.append(_clump(run))
    return findings


def _clump(run: list[int]) -> Finding:
    names = ", ".join(f"scene {n}" for n in run)
    return Finding(
        "form_distribution", "hint", run[0],
        f'{names} are consecutive non-dialog scenes. Three non-dialog '
        f'scenes in a row stall the plot.')


def speaking_share(view: SceneView) -> list[Finding]:
    """Each figure's word share over the whole piece. The practically most
    important finding for a lay group: a player with four lines is a
    problem nobody sees in the chat and everyone sees at rehearsal. The
    text states the **count**, not the share -- "34 of 5,800 words" is
    checkable, "0.6%" is a grade."""
    scenes = view.scenes_with_speakers()
    if not scenes or not view.figures:
        return []
    words: Counter = Counter()
    for scene_id in scenes:
        for speech in view.speeches[scene_id]:
            if _key(speech.label) in COLLECTIVE_LABELS:
                continue
            name = view.figure_for(speech.label)
            if name is None:
                continue
            words[name] += len(speech.text.split())
    total = sum(words.values())
    if total < 1:
        return []
    findings = []
    for name in view.figures:
        count = words.get(name, 0)
        if count / total >= SPEAKING_SHARE_THRESHOLD:
            continue
        findings.append(Finding(
            "speaking_share", "hard", None,
            f'{name} speaks {count} of {total} words in the whole piece. '
            f'That\'s too little for a role someone is meant to play.'))
    return findings


#: Share of text without the conflict's carriers above which a focus
#: finding exists. Deliberately above a third: a piece needs its
#: surroundings, and a scene where the carriers are present half the time
#: still carries.
FOCUS_THRESHOLD = 0.45

#: How many characters the longest side paragraph must have at least to be
#: named in the finding text. Shorter ones are transitions, not settings.
FOCUS_PARAGRAPH_MIN = 300

#: Up to which paragraph of a scene a first appearance still counts as an
#: introduction.
FOCUS_INTRO_UP_TO = 4

#: How long a word must be at minimum for its reappearance in a later scene
#: to count as a picked-up side thread. Short words reappear in every text
#: and would turn every paragraph into a side thread.
FOCUS_THREAD_CHARS = 7

#: How many such words must come back. One is coincidence.
FOCUS_THREAD_WORDS = 2

#: What is capitalized but still not a motif: sentence starts and
#: everyday things. Same need as the Chekhov heuristic -- German
#: capitalizes every noun, so capitalization alone carries no information.
FOCUS_MOTIF_STOPWORDS = frozenset({
    "Danach", "Dazwischen", "Trotzdem", "Nachmittag", "Abend", "Morgen",
    "Leute", "Meter", "Minuten", "Sekunden", "Stunde", "Stunden", "Richtung",
    "Haufen", "Seite", "Stelle", "Sache", "Sachen", "Dinge", "Wörter",
})


def _first_appearances(view: SceneView) -> dict[str, tuple[int, int]]:
    """Where each figure first occurs: (scene, paragraph). Paragraph-exact,
    not just scene-exact -- otherwise every later paragraph with the same
    figure would still count as an introduction."""
    first: dict[str, tuple[int, int]] = {}
    for scene_id in view.scene_ids:
        paragraphs = [p.strip() for p in view.texts.get(scene_id, "").split("\n\n") if p.strip()]
        for position, paragraph in enumerate(paragraphs, 1):
            for name in view.figures:
                if name in first or not name:
                    continue
                if re.search(rf"\b{re.escape(name)}\b", paragraph, re.IGNORECASE):
                    first[name] = (scene_id, position)
    return first


def _motifs(paragraph: str, figures) -> set[str]:
    """German-only, like the Chekhov heuristic: capitalization is not a
    noun marker in English, and `view.texts` is always the German text by
    this module's `from_piece` default."""
    raw = set(re.findall(r"\b[A-ZÄÖÜ][a-zäöüß]{%d,}\b" % (FOCUS_THREAD_CHARS - 1), paragraph))
    return {w for w in raw if w not in FOCUS_MOTIF_STOPWORDS and w not in set(figures)}


def _classify_paragraph(paragraph: str, position: int, scene: int | None,
                         later_text: str, view: SceneView,
                         first: dict[str, tuple[int, int]]) -> str:
    """What is this paragraph without the conflict's carriers? Not
    automatically irrelevant: a piece must introduce its figures, may open
    side threads it picks up later, and may describe a place. Returns one of
    `introduction`, `side_thread`, `setting`, `side_plot` -- only the last
    counts as a distraction."""
    names = {n for n in view.figures
             if n and re.search(rf"\b{re.escape(n)}\b", paragraph, re.IGNORECASE)}

    if not names:
        return "setting"

    if (position <= FOCUS_INTRO_UP_TO
            and any(first.get(n) == (scene, position) for n in names)):
        return "introduction"

    if later_text:
        motifs = _motifs(paragraph, view.figures)
        carried = [w for w in motifs if re.search(rf"\b{re.escape(w)}\b", later_text)]
        if len(carried) >= FOCUS_THREAD_WORDS:
            return "side_thread"

    return "side_plot"


def _conflict_figures(main_conflict: str, figures) -> list[str]:
    text = (main_conflict or "").strip()
    if not text:
        return []
    return [n for n in figures if n and re.search(rf"\b{re.escape(n)}\b", text, re.IGNORECASE)]


def _focus_split(text: str, carriers, scene=None, later_text="",
                  view=None, first=None) -> tuple[int, int, str]:
    """Characters with the conflict, characters of real side plot, the
    longest of those. Paragraph by paragraph: the smallest unit that could
    actually be cut."""
    with_conflict = without = 0
    longest = ""
    paragraphs = [p.strip() for p in (text or "").split("\n\n") if p.strip()]
    for position, paragraph in enumerate(paragraphs, 1):
        if any(re.search(rf"\b{re.escape(n)}\b", paragraph, re.IGNORECASE) for n in carriers):
            with_conflict += len(paragraph)
            continue
        if view is not None and first is not None:
            label = _classify_paragraph(paragraph, position, scene, later_text, view, first)
            if label != "side_plot":
                continue
        without += len(paragraph)
        if len(paragraph) > len(longest):
            longest = paragraph
    return with_conflict, without, longest


def focus(view: SceneView, main_conflict: str | None = None) -> list[Finding]:
    """How much of a scene's text is real side plot -- counts, as every
    check in this module does, rather than judging whether a side plot is
    good. Introductions, side threads picked up later and setting
    descriptions are not counted (`_classify_paragraph`)."""
    conflict_text = view.main_conflict if main_conflict is None else main_conflict
    carriers = _conflict_figures(conflict_text, view.figures)
    if len(carriers) < 2:
        return []  # a conflict needs two sides
    first = _first_appearances(view)
    findings: list[Finding] = []
    for scene_id in view.scene_ids:
        later = " ".join(view.texts.get(n, "") for n in view.scene_ids if n > scene_id)
        with_conflict, without, longest = _focus_split(
            view.texts.get(scene_id, ""), carriers,
            scene=scene_id, later_text=later, view=view, first=first)
        total = with_conflict + without
        if total < 400:
            continue
        share = without / total
        if share < FOCUS_THRESHOLD:
            continue
        text = (f'Scene {scene_id}: {without} of {total} characters are a '
                f'side plot -- neither part of {" and ".join(carriers)}\'s '
                f'conflict, nor an introduction, a thread picked up later, '
                f'or a setting description.')
        if len(longest) >= FOCUS_PARAGRAPH_MIN:
            start = " ".join(longest.split())[:70]
            text += f' The longest one begins with "{start}...".'
        findings.append(Finding("focus", "hint", scene_id, text))
    return findings


#: The checks that need only a `SceneView`, in fixed order. `focus` is not
#: here: it needs the main conflict, which already lives on `view` but is
#: kept as a separate parameter for callers that want to override it.
CHECKS = (
    name_stability, ghost_figures, cast_vs_speakers, first_appearance,
    chekhov_findings, speaking_share,
)


def all_findings(view: SceneView) -> list[Finding]:
    """Every mechanical check, sorted by severity then scene. A single check
    that fails on unexpected data must not take the others down -- the
    value of this layer is that it always runs."""
    findings: list[Finding] = []
    for check in CHECKS:
        try:
            findings.extend(check(view))
        except Exception:  # noqa: BLE001 -- one check failing must not stop the rest
            continue
    try:
        findings.extend(focus(view))
    except Exception:  # noqa: BLE001
        pass
    try:
        findings.extend(form_distribution(view))
    except Exception:  # noqa: BLE001
        pass
    findings.sort(key=lambda f: (
        SEVERITY_RANK.get(f.severity, 9),
        f.scene if f.scene is not None else 10_000,
        f.check))
    return findings
