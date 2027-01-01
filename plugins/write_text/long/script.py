# CoThinker — plugins/write_text/long/script.py: the stage script, scene by scene
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The long format's stage script: one scene after the other is written from its confirmed
card, in the format of the card's kind (description, spoken text, instructions, moment).

Ported from the previous long-format application's stage-script module. What lives here:

* `ScriptBook`: the block's own record per scene (card, text and versions per language, the
  final flag per language, notes, held agent proposals), persisted in the block's state.
* the user prompt (`build_user_text`) and its fixed section headers (`TEXTS`, German as recorded
  and English), the deterministic clean-up of the model's output (`final_text`,
  `split_languages`, `verbatim_instead_of_model`), note classification and the chat helpers
  (`chat_version`, `diff_message`).
* `write_script`: the one model call that writes (or rewrites) a scene's script.

Not ported: the chat transport and its Yes/No buttons, the background card and bench follow-up,
the background mirror pass for the second language (the translation block's `translate_scene`
does that), the phase-6 refinement lines and the background block of the previous prompt
(`hintergrund`): they depend on parts of the previous application that are not in this block.
"""
from __future__ import annotations

import difflib
import json
import re
from typing import Mapping, Optional, Sequence

from shared.modules import StateStore

BOOK_FILE = "write-text-long.json"
SOURCE = "write-text"

# --- texts -----------------------------------------------------------------------------------
# Section headers of the user prompt and the chat lines. German is the recorded wording; English
# is the previous application's English profile. Language codes other than "de" read English.

TEXTS: dict[str, dict] = {
    "de": {
        "head": "Kopf des Skripts (steht schon fest):",
        "others": "Die anderen Szenen (nur zur Orientierung):",
        "written": "Die bisher geschriebenen Szenen im vollen Wortlaut (stehen schon -- an die vorige "
                   "anschliessen, nichts davon wiederholen, Figuren/Motive/Ton konsistent halten):",
        "card": "Die abgenommene Karte DIESER Szene -- sie ist bindend:",
        "format": "So sieht das Skript dieser Szene aus:",
        "previous": "Bisheriges Skript dieser Szene, es soll ueberarbeitet werden:",
        "note": "Was die Gruppe geaendert haben will (gilt vor allem anderen):",
        "standing": "Staendige Wuensche der Gruppe zu dieser Szene (gelten immer, chronologisch; ein "
                    "spaeterer Wunsch, der einem frueheren widerspricht, gewinnt):",
        "ask_head": "Schreib zusaetzlich in \"kopf\" EINMAL den Kopf des ganzen Skripts: die "
                    "Versuchsanordnung (Ziel, Ort, Regeln, Abbruch) und je beteiligter Person ihre Rolle "
                    "-- was sie tut, was nie, wann sie eingreift. Rollen und Eigenschaften NUR aus "
                    "Uebersicht und Festlegungen der Gruppe; wo die Gruppe keine genannt hat, keine.",
        "no_quotes": "Diese Gruppe will keine Zitatkaesten im Skript: Interviewworte, die auf der "
                     "Buehne gesprochen werden, gehoeren als normaler Text in die Sprechzeilen -- "
                     "keine Zitatbloecke, keine Interview-Nummern.",
        "fix_names": "Die Notiz bittet um eine grammatische/sprachliche Korrektur: offensichtliche "
                     "Transkriptfehler bei Eigennamen (vom Spracherkenner falsch verstandene Namen) "
                     "duerft ihr dabei mitkorrigieren -- keine neuen Namen erfinden, nur erkennbare "
                     "Hoerfehler richtigstellen.",
        "task": "Schreib jetzt das Stage Script von Szene {number}.",
        "card_head": "Szenenkarte {number} — {title}",
        "line_points": "Was passiert:", "line_quotes": "Interviewstellen:", "line_questions": "Offene Fragen:",
        "kinds": {"description": "Beschreibung", "spoken": "Sprechtext",
                  "instructions": "Handlungsanweisungen", "moment": "Moment"},
        "formats": {
            "description": "Der Ablauf in 5 bis 8 kurzen Zeilen: Positionen, Musik/Klang, was gesagt oder "
                           "gezeigt wird, der Uebergang zur naechsten Szene. Kein Sprechtext ausser "
                           "hoechstens 2-3 Kernsaetzen.",
            "spoken": "Sprechtext in Abschnitten: je Abschnitt eine Ueberschrift (**...**), dann Zeilen "
                      "\"NAME: ...\". Interviewstellen woertlich im Original als eigene Zeile: > *Interview "
                      "quote (N):* \"...\". Kurze Bruecken der Performer zwischen den Stimmen, Musik-Cues in "
                      "[eckigen Klammern].",
            "instructions": "Fuer diesen Moment: **Thema** (mit Interview quote im Original), "
                            "**Handlungsanweisung** je Person (WER TUT WAS), **Einstiegssaetze** der "
                            "Eingeweihten (2-4, in der Sprache, in der gespielt wird), **KAMERA** "
                            "(Position/Einstellung), **ABBRUCH** (wann und wie).",
            "moment": "Fuer diesen Moment: **Ort / Modus** (Mikrofon, 1:1 geflüstert in Ich-Form, "
                      "Kollektiv), **Wer**, **Wand/Klang** in einer Zeile ([VIDEO: ...] als Platzhalter), "
                      "die Interview quotes im Original als > *Interview quote (N):* \"...\", "
                      "**Uebergang** (wohin wandert die Aufmerksamkeit).",
        },
        "ready": "Szene {number} von {total} ({title}) steht im Script-Tab. Lest sie dort -- passt sie so? "
                 "Sonst sagt mir, was anders sein soll.",
        "stand_done": "Ja, Szene {number} steht schon im Script-Tab.",
        "stand_open": "Noch nicht -- Szene {number} ist noch nicht geschrieben.",
        "what_change": "Was soll sich an Szene {number} aendern? Schreibt es in einer Nachricht.",
        "cancelled": "Ok, ich aendere Szene {number} nicht.",
        "diff_head": "Szene {number} von {total} -- Aenderung: {summary}",
        "diff_rest": "Der Rest der Szene bleibt gleich.",
        "diff_removed": "Entfernt: {excerpt}",
        "diff_rewritten": "Szene {number} fast komplett neu geschrieben -- lest sie im Script-Tab.",
        "diff_counts": "{changed} Absaetze geaendert, {new} neu, {removed} entfernt",
    },
    "en": {
        "head": "Head of the script (already set):",
        "others": "The other scenes (for orientation only):",
        "written": "The scenes written so far, in full (already written -- continue from the previous one, "
                   "repeat nothing, keep characters/motifs/tone consistent):",
        "card": "The saved card of THIS scene -- it is binding:",
        "format": "This is what the script of this scene looks like:",
        "previous": "Previous script of this scene, to be revised:",
        "note": "What the group wants changed (this comes before everything else):",
        "standing": "Standing wishes of the group for this scene (always apply, in order; a later wish that "
                    "contradicts an earlier one wins):",
        "ask_head": "Also write ONCE, in \"kopf\", the head of the whole script: the setup (goal, place, "
                    "rules, abort) and for every person involved their role -- what they do, what never, "
                    "when they step in. Take roles and traits ONLY from the group's overview and "
                    "agreements; where the group gave none, give none.",
        "no_quotes": "Interview words that are spoken on stage go into the spoken lines as plain text; no "
                     "quote blocks, no interview numbers.",
        "fix_names": "The note asks for a grammatical/language correction: you may also correct obvious "
                     "transcription errors in proper names (names the speech recognizer misheard) along the "
                     "way -- do not invent new names, only fix recognizable mishearings.",
        "task": "Now write the stage script of scene {number}.",
        "card_head": "Scene card {number} — {title}",
        "line_points": "What happens:", "line_quotes": "Interview quotes:", "line_questions": "Open questions:",
        "kinds": {"description": "description", "spoken": "spoken text", "instructions": "instructions",
                  "moment": "moment"},
        "formats": {
            "description": "The course of action in 5 to 8 numbered lines, ONE or two short sentences each: "
                           "who is where, music/sound, what is said or shown, the transition to the next "
                           "scene. No spoken text except at most 2-3 key sentences.",
            "spoken": "A text to speak and sing, not a description: sections with a heading (**...**), then "
                      "MOSTLY lines \"NAME: ...\" -- what the performer actually says, in the language of "
                      "the performance -- and the interview passages word for word in the original as their "
                      "own line: > *Interview quote (N):* \"...\". Short bridges by the performers between "
                      "the voices; music cues and actions only in [square brackets], one line each.",
            "instructions": "For this moment: **Theme** (with the card's interview quote in the original, if "
                            "it has one), **Instructions** per person (WHO DOES WHAT), **Opening lines** of "
                            "those in the know (2-4, in the language that is played), **CAMERA** "
                            "(position/shot -- only if the format is filmed), **ABORT** (when and how -- only "
                            "where real people are involved who do not know the game).",
            "moment": "For this moment: **Place / mode** (microphone, 1:1 whispered in first person, "
                      "collective), **Who**, **Wall/sound** in one line ([VIDEO: ...] as a placeholder), the "
                      "interview quotes in the original as > *Interview quote (N):* \"...\", **Transition** "
                      "(where the attention moves).",
        },
        "ready": "Scene {number} of {total} ({title}) is in the Script tab. Read it there -- does it fit? "
                 "Otherwise tell me what should change.",
        "stand_done": "Yes, scene {number} is already in the Script tab.",
        "stand_open": "Not yet -- scene {number} isn't written yet.",
        "what_change": "What should change in scene {number}? Write it in one message.",
        "cancelled": "Okay, I won't change scene {number}.",
        "diff_head": "Scene {number} of {total} -- change: {summary}",
        "diff_rest": "The rest of the scene stays the same.",
        "diff_removed": "Removed: {excerpt}",
        "diff_rewritten": "Scene {number} almost entirely rewritten -- read it in the Script tab.",
        "diff_counts": "{changed} paragraphs changed, {new} new, {removed} removed",
    },
}


def texts_for(language: str) -> dict:
    return TEXTS["de" if language == "de" else "en"]


# --- cards -----------------------------------------------------------------------------------

_CARD_ALIASES = {"kind": ("kind", "typ"), "about": ("about", "worum"), "place": ("place", "ort"),
                 "who": ("who", "wer"), "points": ("points", "punkte"), "quotes": ("quotes", "zitate"),
                 "questions": ("questions", "fragen")}


def normalise_card(card: Optional[Mapping]) -> dict:
    """The card under English keys. The previous application's keys (`typ`, `worum`, `ort`, `wer`,
    `punkte`, `zitate` with `zitat`/`interview`, `fragen`) are read as aliases."""
    card = card or {}
    out: dict = {}
    for key, names in _CARD_ALIASES.items():
        value = next((card[n] for n in names if n in card), None)
        out[key] = value if value is not None else ([] if key in ("points", "quotes", "questions") else "")
    out["quotes"] = [{"quote": q.get("quote", q.get("zitat", "")), "source": q.get("source", q.get("interview", ""))}
                     for q in out["quotes"] if isinstance(q, Mapping)]
    return out


def card_text(card: Mapping, number: int, title: str, language: str) -> str:
    t = texts_for(language)
    head = t["card_head"].format(number=number, title=(title or "").strip()).rstrip(" —")
    lines = [f"**{head}** · *{t['kinds'].get(card.get('kind'), card.get('kind') or '')}*"]
    if card.get("about"):
        lines.append(card["about"])
    if card.get("points"):
        lines.append(f"**{t['line_points']}**")
        lines += [f"- {p}" for p in card["points"]]
    if card.get("quotes"):
        lines.append(f"**{t['line_quotes']}**")
        for q in card["quotes"]:
            source = f" ({q['source']})" if q.get("source") else ""
            lines.append(f"- *“{q['quote']}”*{source}")
    if card.get("questions"):
        lines.append(f"**{t['line_questions']}**")
        lines += [f"- {q}" for q in card["questions"]]
    return "\n".join(lines)


def needs_head(scenes: Sequence[Mapping]) -> bool:
    """A head (setup and roles) belongs before a script that MOSTLY consists of instructions;
    a single instruction scene does not need one."""
    kinds = [normalise_card(s.get("card"))["kind"] for s in scenes]
    return bool(kinds) and sum(k == "instructions" for k in kinds) * 2 > len(kinds)


# --- the record ------------------------------------------------------------------------------

class ScriptBook:
    """Per scene number: title, card, `texts` and `versions` per language, `final` per language,
    `notes` (`pending`, `used`), `proposals` (agent suggestions held for the group), `chat_text`;
    plus the script head per language and the journal. Persisted whenever it changes."""

    def __init__(self, state: Optional[StateStore] = None) -> None:
        self._state = state
        self.scenes: dict[int, dict] = {}
        self.head: dict[str, str] = {}
        self.journal: list[str] = []
        data = state.read(BOOK_FILE) if state is not None else {}
        for row in data.get("scenes", []):
            self.scenes[row["number"]] = row
        self.head = data.get("head", {})
        self.journal = data.get("journal", [])

    def save(self) -> None:
        if self._state is not None:
            self._state.write(BOOK_FILE, {"scenes": [self.scenes[n] for n in sorted(self.scenes)],
                                          "head": self.head, "journal": self.journal})

    def load_cards(self, rows: Sequence[Mapping]) -> None:
        """Takes the scene rows as the piece holds them (`id`, `order`, `title`, `card_type`,
        `card_about`, `points`, `card_quotes`, `card_confirmed`, `text` per language, `final` per
        language, `text_versions`; a removed row is skipped). Rows in the block's own earlier shape
        (`number`, `card`, `texts`) are read as well."""
        for row in rows:
            number = row.get("id", row.get("number"))
            if not isinstance(number, int) or isinstance(number, bool) or row.get("removed"):
                continue
            rec = self.scenes.setdefault(number, {
                "number": number, "order": number, "title": "", "card": {}, "confirmed": None, "texts": {},
                "versions": {}, "final": {}, "notes": {"pending": [], "used": []}, "proposals": [],
                "chat_text": None})
            if isinstance(row.get("order"), int):
                rec["order"] = row["order"]
            rec["title"] = row.get("title", rec["title"]) or ""
            if "card" in row:
                rec["card"] = normalise_card(row["card"])
            elif any(k in row for k in ("card_type", "card_about", "points", "card_quotes")):
                rec["card"] = normalise_card({
                    "kind": row.get("card_type"), "about": row.get("card_about"), "points": row.get("points"),
                    "quotes": [q if isinstance(q, Mapping) else {"quote": q} for q in row.get("card_quotes") or []]})
            if "card_confirmed" in row:
                rec["confirmed"] = bool(row["card_confirmed"])
            piece_final = row.get("final") or {}
            for lang, text in (row.get("text", row.get("texts")) or {}).items():
                if isinstance(text, str) and text.strip() and rec["texts"].get(lang) != text:
                    kept = (row.get("text_versions") or {}).get(lang) or [{}]
                    rec["texts"][lang] = text
                    rec["versions"].setdefault(lang, []).append(
                        _version(rec, lang, text, str(kept[-1].get("source") or SOURCE)))
                    rec["final"][lang] = bool(piece_final.get(lang))     # a text from outside is re-judged
            for lang, flag in piece_final.items():
                rec["final"][lang] = bool(flag)
        self.save()

    def scene(self, number: int) -> Optional[dict]:
        return self.scenes.get(number)

    def ordered(self) -> list[dict]:
        """In the piece's order (`order`, then id)."""
        return sorted(self.scenes.values(), key=lambda r: (r.get("order", r["number"]), r["number"]))

    def first_open(self, language: str) -> Optional[int]:
        """The first scene whose text in `language` is not accepted."""
        return next((s["number"] for s in self.ordered() if not s["final"].get(language)), None)

    def reopen_others(self, rec: dict, written: Sequence[str]) -> list[str]:
        """Languages not written this time keep their text, but a final one is no longer final:
        it no longer matches the scene. Returns the warnings."""
        out = []
        for lang in rec["texts"]:
            if lang not in written and rec["final"].get(lang):
                rec["final"][lang] = False
                out.append(f"stale_translation: scene {rec['number']} ({lang}) no longer matches and is open again")
        return out

    def set_text(self, rec: dict, language: str, text: str, source: str, *, summary=None,
                 done_differently=None, model=None) -> dict:
        """A new version: the earlier ones stay, the new text opens the scene again."""
        version = _version(rec, language, text, source, summary, done_differently, model)
        rec["versions"].setdefault(language, []).append(version)
        rec["texts"][language] = text
        rec["final"][language] = False
        return version


def _version(rec: dict, language: str, text: str, source: str, summary=None, done_differently=None,
             model=None) -> dict:
    return {"number": len(rec["versions"].get(language, [])) + 1, "text": text, "source": source,
            "summary": summary, "done_differently": done_differently, "model": model}


# --- clean-up of the model's text ------------------------------------------------------------

_OPEN_LINE = re.compile(r"^\s*[\[(]\s*(?:OPEN|APERTO|OFFEN)\b[^\])]*[\])]\s*$", re.I)
_OPEN_INLINE = re.compile(r"\s*[\[(]\s*(?:OPEN|APERTO|OFFEN)\b[^\])]*[\])]", re.I)
_QUOTE_LABEL = re.compile(r"^\s*>\s*(?:\*?\s*(?:Interview quote|Citazione(?: dall'intervista)?|Interviewzitat)"
                          r"\s*\(?\s*\d*\s*\)?\s*:?\s*\*?\s*)?", re.I)
_INTERVIEW_NO = re.compile(r"\s*\((?:Interview|Intervista)\s*\d+\)", re.I)


def final_text(text: Optional[str]) -> Optional[str]:
    """The script is the final version for the performers: no [OPEN] questions, no quote boxes or
    interview numbers. Deterministic clean-up after the model."""
    if not text:
        return text
    lines = []
    for line in text.split("\n"):
        if _OPEN_LINE.match(line):
            continue
        line = _OPEN_INLINE.sub("", line)
        if line.lstrip().startswith(">"):
            line = _QUOTE_LABEL.sub("", line, count=1)
        lines.append(_INTERVIEW_NO.sub("", line))
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


_HEAD_SECOND = re.compile(r"^[*_\s]*SCENA\s+\d+\b", re.I | re.M)
_HEAD_FIRST = re.compile(r"^[*_\s]*SCENE\s+\d+\b", re.I | re.M)


def split_languages(text: Optional[str]) -> tuple[Optional[str], Optional[str]]:
    """The model often writes both versions into one output (a "SCENA N" block and a "SCENE N"
    block). Split at the heads into (first language, second language); anything else, or a part
    shorter than 80 characters, comes back as (text, None)."""
    if not text:
        return text, None
    second, first = _HEAD_SECOND.search(text), _HEAD_FIRST.search(text)
    if not second or not first:
        return text, None
    if second.start() < first.start():
        part_second, part_first = text[:first.start()], text[first.start():]
    else:
        part_first, part_second = text[:second.start()], text[second.start():]
    part_first, part_second = part_first.strip(), part_second.strip()
    if len(part_first) < 80 or len(part_second) < 80:
        return text, None
    return part_first, part_second


VERBATIM_THRESHOLD = 0.95


def verbatim_instead_of_model(chat_text: Optional[str], model_text: str) -> Optional[str]:
    """`None` when the model's output stays; otherwise the group's confirmed chat version, which
    replaces a model output that differs from it only cosmetically."""
    candidate = (chat_text or "").strip()
    if not candidate:
        return None
    if difflib.SequenceMatcher(None, candidate, model_text, autojunk=False).ratio() >= VERBATIM_THRESHOLD:
        return candidate
    return None


# --- notes -----------------------------------------------------------------------------------

_GRAMMAR = re.compile(
    r"\b(grammar|grammatical(?:ly)?|grammatica(?:le|lmente)?|correct(?:ion|ed)?|correggi|correzione|spelling|"
    r"ortografia|transcription error|errore di trascrizione|mishear(?:d)?|sentito male|capito male|"
    r"wrong name|nome sbagliato|nomi sbagliati)\b", re.I)
_QUESTION = re.compile(
    r"\?\s*$|^\s*(did|do|does|have|has|is|are|was|were|can|could|would|should|what|where|when|why|how)\b"
    r"|\b(hai\s+gi[aà]|[eè]\s+gi[aà]|gi[aà]\s+pronta|gi[aà]\s+pronto|dove|quando)\b", re.I)
_CANCEL = re.compile(r"^\s*(skip|cancel|annulla|niente)\s*[.!]?\s*$", re.I)


def is_grammar_request(note: Optional[str]) -> bool:
    return bool(_GRAMMAR.search(note or ""))


def is_question_or_unclear(note: Optional[str]) -> bool:
    text = (note or "").strip()
    return True if not text else bool(_QUESTION.search(text))


def is_cancel(note: Optional[str]) -> bool:
    return bool(_CANCEL.match((note or "").strip()))


def merged_notes(rec: Mapping, passed: Optional[str]) -> Optional[str]:
    """The scene's pending notes before the note passed now (a duplicate is not listed twice)."""
    current = (passed or "").strip()
    pending = [n["text"] for n in rec["notes"]["pending"] if n["text"] != current]
    parts = pending + ([current] if current else [])
    return "\n".join(parts) if parts else None


_NUMBER = (re.compile(r"^\s*(?:szene\s*)?(\d+)\s*$", re.I), re.compile(r"^\s*(?:scene\s*)?(\d+)\s*$", re.I))


def scene_number_from_value(value: Optional[str]) -> Optional[int]:
    """Strict: a number, optionally led by "Scene"/"Szene". "Scene three" is no number."""
    for pattern in _NUMBER:
        hit = pattern.match(value or "")
        if hit:
            return int(hit.group(1))
    return None


# --- the prompt ------------------------------------------------------------------------------

def build_user_text(book: ScriptBook, rec: Mapping, language: str, prompt_language: str, *,
                    note: Optional[str] = None, with_head: bool = False, omit_quotes: bool = False) -> str:
    t = texts_for(prompt_language)
    scenes = book.ordered()
    parts: list[str] = []
    if book.head.get(language) and not with_head:
        parts.append(t["head"] + "\n" + book.head[language])
    others = [f"{s['number']}. {s['title'] or ''} -- {s['card'].get('about', '')}" for s in scenes
              if s["card"] and s["number"] != rec["number"]]
    if others:
        parts.append(t["others"] + "\n" + "\n".join(others))
    written = [f"### {s['number']}. {s['title'] or ''}\n{s['texts'][language].strip()}" for s in scenes
               if s["number"] != rec["number"] and (s["texts"].get(language) or "").strip()]
    if written:
        parts.append(t["written"] + "\n\n" + "\n\n".join(written))
    parts.append(t["card"] + "\n" + card_text(rec["card"], rec["number"], rec["title"], prompt_language))
    kind = rec["card"].get("kind") or "description"
    parts.append(t["format"] + "\n" + t["formats"].get(kind, t["formats"]["description"]))
    if omit_quotes:
        parts.append(t["no_quotes"])
    if with_head:
        parts.append(t["ask_head"])
    if rec["notes"]["used"]:
        parts.append(t["standing"] + "\n" + "\n".join(f"- {n}" for n in rec["notes"]["used"]))
    previous = (rec["texts"].get(language) or "").strip()
    if note and previous:
        parts.append(t["previous"] + "\n" + previous)
    if note:
        parts.append(t["note"] + "\n" + note.strip())
        if is_grammar_request(note):
            parts.append(t["fix_names"])
    parts.append(t["task"].format(number=rec["number"]))
    return "\n\n".join(parts)


OUTPUT_SCHEMA_LINE = ('Reply with one JSON object: {"text": "<the stage script of this one scene>", '
                      '"kopf": "<the script head when asked for, else an empty string>"}.')


def parse_model_reply(raw: str) -> tuple[str, str]:
    """(text, head). A JSON object with `text` and `kopf`; any other reply is the text itself."""
    s = (raw or "").strip()
    start, end = s.find("{"), s.rfind("}")
    if start >= 0 and end > start:
        try:
            data = json.loads(s[start:end + 1])
        except ValueError:
            data = None
        if isinstance(data, dict) and isinstance(data.get("text"), str):
            return data["text"].strip(), str(data.get("kopf") or "").strip()
    return s, ""


# --- chat ------------------------------------------------------------------------------------

_CHAT_HEAD = re.compile(r"^\W*(?:Scena|Scene|Szene)\s+(\d+)\b(?:\s+(?:di|of|von)\s+\d+\b)?", re.I)
_CHAT_STRUCTURE = re.compile(r"^\s*(?:\d+\.\s|[A-ZÀ-Ý][A-ZÀ-Ý0-9 ]{1,30}:\s)", re.M)


def chat_version(scenes: Sequence[Mapping], text: Optional[str], language: str) -> Optional[tuple[int, str]]:
    """Is `text` (a conversation reply) a complete version of a scene? -> (number, version).
    A head line "Scene N of M", then a body with at least two numbered points or speaker lines,
    at least half as long as the scene's current text. Short replies never count."""
    if not text:
        return None
    first, _, body = text.strip().partition("\n")
    hit = _CHAT_HEAD.match(first)
    if not hit:
        return None
    body = body.strip()
    if len(_CHAT_STRUCTURE.findall(body)) < 2:
        return None
    inner_head = _HEAD_FIRST.search(body) or _HEAD_SECOND.search(body)
    body = body[(inner_head.start() if inner_head else _CHAT_STRUCTURE.search(body).start()):].strip()
    paragraphs = body.split("\n\n")
    while len(paragraphs) > 1 and paragraphs[-1].strip().endswith("?") and not _CHAT_STRUCTURE.match(paragraphs[-1]):
        paragraphs.pop()               # a closing question to the group is not part of the scene
    body = "\n\n".join(paragraphs).strip()
    number = int(hit.group(1))
    row = next((s for s in scenes if s["number"] == number), None)
    if row is None:
        return None
    texts = row.get("texts") or {}
    current = (texts.get(language) or "").strip()
    if current and len(body) < 0.5 * len(current):
        return None
    version = final_text(body) or ""
    if not version or version in {(v or "").strip() for v in texts.values()}:
        return None
    return number, version


DIFF_REWRITE_THRESHOLD = 0.7
DIFF_MAX_CHARS = 1200
DIFF_MAX_SHARE = 0.4


def _short(text: str, length: int = 80) -> str:
    text = " ".join(text.split())
    return text if len(text) <= length else text[:length].rstrip() + "…"


def _note_short(note: Optional[str]) -> Optional[str]:
    text = (note or "").strip()
    return _short(re.split(r"(?<=[.!?])\s", text, maxsplit=1)[0].strip(), 140) if text else None


def _paragraphs(text: Optional[str]) -> list[str]:
    return [p.strip() for p in re.split(r"\n\s*\n", (text or "").strip()) if p.strip()]


def diff_message(number: int, total: int, old: Optional[str], new: Optional[str], note: Optional[str],
                 language: str) -> Optional[str]:
    """The one change message for a changed scene: only what changed, deterministic from the old
    and new text. `None` for a first version, an unchanged text, or when no usable diff exists;
    a near-complete rewrite becomes one short line."""
    t = texts_for(language)
    old, new = (old or "").strip(), (new or "").strip()
    if not old or old == new:
        return None
    if 1.0 - difflib.SequenceMatcher(None, old, new).ratio() >= DIFF_REWRITE_THRESHOLD:
        return t["diff_rewritten"].format(number=number)
    a, b = _paragraphs(old), _paragraphs(new)
    if a == b:
        return None
    lines: list[str] = []
    changed = added = removed = 0
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b).get_opcodes():
        if tag == "delete":
            lines += [t["diff_removed"].format(excerpt=_short(p)) for p in a[i1:i2]]
            removed += i2 - i1
        elif tag == "insert":
            lines += b[j1:j2]
            added += j2 - j1
        elif tag == "replace":
            lines += b[j1:j2]
            changed += j2 - j1
    if not lines:
        return None
    if sum(len(x) for x in lines) > max(DIFF_MAX_CHARS, DIFF_MAX_SHARE * len(new)):
        return t["diff_rewritten"].format(number=number)
    summary = _note_short(note) or t["diff_counts"].format(changed=changed, new=added, removed=removed)
    return "\n\n".join([t["diff_head"].format(number=number, total=total, summary=summary), *lines,
                        t["diff_rest"]])


def ready_message(number: int, total: int, title: str, language: str) -> str:
    return texts_for(language)["ready"].format(number=number, total=total, title=(title or "").strip())


# --- the writing run -------------------------------------------------------------------------

def write_script(fmt, number: int, *, note: Optional[str] = None, language: Optional[str] = None) -> dict:
    """One model call writes (or, with a note, rewrites) the scene's stage script and stores it as
    a new version. `fmt` is the `LongFormat` carrying the book, the model and the config."""
    from . import scene as scene_module

    rec = fmt.book.scene(number)
    language = language or fmt.primary
    pending = merged_notes(rec, note)
    with_head = needs_head(fmt.book.ordered()) and not fmt.book.head.get(language)
    user = build_user_text(fmt.book, rec, language, fmt.prompt_language, note=pending, with_head=with_head,
                           omit_quotes=fmt.omit_quotes)
    try:
        raw = fmt.complete("stagescript", scene_module.system_prompt("script", fmt.prompt_language, fmt.frame),
                           user, 240.0)
    except Exception as e:  # noqa: BLE001 -- a model failure never half-writes a scene
        return fmt.fail("llm_failed", type(e).__name__)
    text, head = parse_model_reply(raw)
    text = final_text(text) or ""
    if not text:
        return fmt.fail("empty_script", "the model's reply held no script text")
    text = verbatim_instead_of_model(rec.get("chat_text"), text) or text
    if with_head and head:
        fmt.book.head[language] = head
    warnings: list[str] = fmt.writing_warnings(rec, language)
    written = {language: text}
    if fmt.second and language == fmt.primary:      # a text written in the second language is just that
        first, second = split_languages(text)
        if second:
            written = {fmt.primary: first, fmt.second: second}
        else:
            warnings.append(f"second_language_missing: no {fmt.second} text yet; translate_scene writes it")
    previous = rec["texts"].get(language)
    for lang, body in written.items():
        fmt.book.set_text(rec, lang, body, SOURCE, model=fmt.model_used)
        fmt.emit_text(number, lang, body, SOURCE)
    warnings += fmt.book.reopen_others(rec, list(written))
    fmt.consume_notes(rec)
    fmt.book.save()
    return fmt.written(rec, language, previous, warnings)
