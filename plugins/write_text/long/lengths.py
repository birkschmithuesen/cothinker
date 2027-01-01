# CoThinker — plugins/write_text/long/lengths.py: the length frame and the quarter-factor plan
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Per-scene word budgets (the "length frame") and the quarter-factor plan for a shorter piece.

Ported from the previous long-format application's length-frame and shortening modules: the
block (not the model) picks a word budget per scene from a short-long rhythm **pattern** (read
cyclically over scene numbers, so a later-inserted scene never shifts anyone else's budget) and a
per-form word range, and a group's "make the whole piece shorter" choice is a single factor that
scales every budget instead of cutting a finished text.

Config (`length_frame` in this block's own config, the way every other write-text setting lives
in `LongFormat.start` -- no profile file): `active` (default off), `min`/`max` (the default word
range, 200/450), `frames` (a form name -> `[min, max]` override), `patterns` (a list of rhythm
patterns, each a list of stage names from `STAGES`; the built-in default is used when none
validate), `short_factor` (the "make it shorter" plan factor, default a quarter: 0,25), `seed`
(picks the pattern for this piece; this block has no per-group chat id to seed on, so it is a
plain config number, default 0), `over_threshold` (how far over budget counts as too long before
`passes.run_post_pass` proposes a rewrite, default 1.3 = 130 %).

Not ported: reading budgets from a TOML profile file (this block takes them from its own config
instead) and the group's free-text "at most N words per scene" announcement cap
(`woerter_aus_festlegungen`/`budget_mit_ansage`) -- this block has no categorised-agreements model
to read such an announcement from.
"""
from __future__ import annotations

import re
from typing import Mapping, Optional, Sequence

_MARKDOWN = re.compile(r"[*_`#>\[\]]")
_WORD = re.compile(r"\w+(?:['’]\w+)?", re.UNICODE)

#: No budget goes under this many words -- a quarter of the smallest frame would otherwise be a
#: handful of words, not a scene.
MIN_WORDS = 20

#: Every budget is rounded to this many words: "247 words" claims a precision budgets do not have.
ROUNDING = 10

#: The rhythm stages and their weight within a form's frame: 0.0 is the minimum, 1.0 the maximum.
STAGES: dict[str, float] = {"beat": 0.0, "short": 0.2, "medium": 0.5, "long": 1.0}

#: Used when the config names no valid pattern: a piece without one should still get short and
#: long scenes, not all-medium ones.
FALLBACK_PATTERN: tuple[str, ...] = ("short", "long", "short")

DEFAULT_MIN = 200
DEFAULT_MAX = 450
DEFAULT_SHORT_FACTOR = 0.25
DEFAULT_OVER_THRESHOLD = 1.3


def count_words(text: Optional[str]) -> int:
    """Markdown characters stripped, then `\\w+('\\w+)?` tokens -- the one counting used for the
    budget, the overage check and the language pass, so all three agree on what a word is."""
    return len(_WORD.findall(_MARKDOWN.sub(" ", text or "")))


def _frame_config(config: Mapping) -> Mapping:
    value = (config or {}).get("length_frame")
    return value if isinstance(value, Mapping) else {}


def _number(cfg: Mapping, name: str, default: float) -> float:
    value = cfg.get(name, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return default
    return float(value)


def active(config: Mapping) -> bool:
    return bool(_frame_config(config).get("active", False))


def short_factor(config: Mapping) -> float:
    value = _number(_frame_config(config), "short_factor", DEFAULT_SHORT_FACTOR)
    return value if 0 < value <= 1 else DEFAULT_SHORT_FACTOR


def over_threshold(config: Mapping) -> float:
    value = _number(_frame_config(config), "over_threshold", DEFAULT_OVER_THRESHOLD)
    return value if value >= 1.0 else DEFAULT_OVER_THRESHOLD


def seed(config: Mapping) -> int:
    return int(_number(_frame_config(config), "seed", 0))


def frame_for(form: Optional[str], config: Mapping) -> tuple[int, int]:
    """The word range `(min, max)` of this form. An unrecognised or blank form (a free-text field
    elsewhere in the piece) falls back to the default range rather than failing."""
    cfg = _frame_config(config)
    lower, upper = int(_number(cfg, "min", DEFAULT_MIN)), int(_number(cfg, "max", DEFAULT_MAX))
    if not 0 < lower < upper:
        lower, upper = DEFAULT_MIN, DEFAULT_MAX
    frames = cfg.get("frames") or {}
    pair = frames.get((form or "").strip().lower()) if isinstance(frames, Mapping) else None
    if pair is None:
        return lower, upper
    try:
        a, b = int(pair[0]), int(pair[1])
    except (TypeError, ValueError, IndexError, KeyError):
        return lower, upper
    return (a, b) if 0 < a < b else (lower, upper)


def pattern_list(config: Mapping) -> tuple[tuple[str, ...], ...]:
    raw = _frame_config(config).get("patterns") or ()
    good: list[tuple[str, ...]] = []
    for entry in raw:
        try:
            stages = tuple(str(s).strip().lower() for s in entry)
        except TypeError:
            continue
        if len(stages) < 2 or any(s not in STAGES for s in stages) or len(set(stages)) < 2:
            continue
        good.append(stages)
    return tuple(good) or (FALLBACK_PATTERN,)


def pattern_for(the_seed: int, config: Mapping) -> tuple[str, ...]:
    """The rhythm pattern for this piece. No randomness: the same seed always gives the same
    pattern, so nothing needs to be stored to reproduce a budget later."""
    patterns = pattern_list(config)
    return patterns[abs(int(the_seed)) % len(patterns)]


def stage_for(number: Optional[int], pattern: Sequence[str]) -> str:
    """The stage of scene `number` in `pattern` -- cyclic, not spread over the whole sequence: a
    scene inserted later must not shift every later scene's budget."""
    pattern = pattern or FALLBACK_PATTERN
    n = int(number or 1)
    if n < 1:
        n = 1
    return pattern[(n - 1) % len(pattern)]


def _budget_from_stage(stage: str, lower: int, upper: int, factor: float) -> int:
    weight = STAGES.get(stage, STAGES["medium"])
    raw = (lower + weight * (upper - lower)) * float(factor)
    return max(int(round(raw / ROUNDING) * ROUNDING), MIN_WORDS)


def budget_for(number: Optional[int], form: Optional[str], the_seed: int, factor: float = 1.0,
               config: Mapping = None) -> int:
    """The word budget of one scene. `factor` is the plan override (1.0 = none; `short_factor`
    shrinks every budget to a quarter when the group wants the whole piece shorter)."""
    config = config or {}
    lower, upper = frame_for(form, config)
    return _budget_from_stage(stage_for(number, pattern_for(the_seed, config)), lower, upper, factor)


def budgets(forms: Sequence[Optional[str]], numbers: Sequence[Optional[int]], the_seed: int,
            factor: float = 1.0, config: Mapping = None) -> list[int]:
    """The budgets of a whole scene sequence, in the order of `forms`/`numbers`. The two lists
    belong together pairwise; a shorter `numbers` is counted up from there (a scene without a
    number is the next one)."""
    out: list[int] = []
    for i, form in enumerate(forms):
        number = numbers[i] if i < len(numbers) else i + 1
        out.append(budget_for(number, form, the_seed, factor, config))
    return out


def too_long(words: int, budget: int, config: Mapping) -> bool:
    """Is this text over the recount threshold? No budget (0 or negative) is never a complaint --
    where nothing was planned, nothing is exceeded."""
    if int(budget) <= 0:
        return False
    return int(words) >= int(budget) * over_threshold(config)


# --- the prompt block for the short-story draft -----------------------------------------------
# Text, not a model call: the same stand gives the same block. An empty block drops out of the
# assembled prompt entirely, the way every other data-driven prompt piece in this block does.

_BLOCK_HEAD = {"de": "Die Laenge der Abschnitte:", "en": "The length of the sections:"}
_SECTION_LINE = {"de": "- Abschnitt {number} ({form}): etwa {budget} Woerter",
                "en": "- Section {number} ({form}): about {budget} words"}
_TOTAL_LINE = {"de": "Insgesamt etwa {total} Woerter.", "en": "In total, about {total} words."}
_BINDING = {"de": "Genau {count} Abschnitte, in dieser Reihenfolge, mit diesen Laengen.",
           "en": "Exactly {count} sections, in this order, with these lengths."}
_RHYTHM = {"de": "Die Laengen sind absichtlich verschieden. Gleich lange Abschnitte nehmen dem "
                "Stueck den Rhythmus.",
          "en": "The lengths are different on purpose. Sections of equal length take the rhythm "
                "out of the piece."}
_PRECEDENCE = {"de": "Diese Laengen gelten. Andere Laengenangaben in den Regeln oben sind damit "
                    "ueberschrieben.",
              "en": "These lengths apply. Any other length given in the rules above is "
                    "overridden by them."}


def block_for_story(entries: Sequence[tuple[int, Optional[str], int]], language: str) -> str:
    """The length block for the short-story draft's prompt: one line per section plus the total,
    the binding section count, the rhythm note and the precedence sentence -- or "" without usable
    entries. `entries` are `(number, form, budget)` in the order of the sections."""
    lang = "de" if language == "de" else "en"
    usable = [(int(n), str(f or ""), int(b)) for n, f, b in entries if int(b) > 0]
    if not usable:
        return ""
    lines = [_BLOCK_HEAD[lang]]
    lines += [_SECTION_LINE[lang].format(number=n, form=f, budget=b) for n, f, b in usable]
    lines.append(_TOTAL_LINE[lang].format(total=sum(b for _n, _f, b in usable)))
    lines.append(_BINDING[lang].format(count=len(usable)))
    lines.append(_RHYTHM[lang])
    lines.append(_PRECEDENCE[lang])
    return "\n".join(lines)
