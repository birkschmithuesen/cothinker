# CoThinker — plugins/dramaturgy_checks/prologue.py: the one-day prologue
# check as a dramaturgy-checks check (issue #100)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Rule of two: the one-day format's own prologue check
(`blocks.write_text.prologue.prologue_check`) also runs here, wrapping its
`CheckResult.violations` into `Finding`s the same way `card_fidelity.py` and
`evidence.py` wrap their own deterministic checks. This module does not
re-implement `prologue_check`'s rules -- it only imports and runs them.
"""
from __future__ import annotations

from typing import Protocol

from plugins.write_text.prologue.prologue_check import check

from .mechanics import Finding

CHECK = "prologue_check"


class PrologueReader(Protocol):
    """The raw material one prologue check run needs: the scene text as
    written (unmasked), `prolog-eingabe.json`'s own dict, and the display
    names that must never appear in it -- plus the text's own version, for
    the caller's run-once-per-version tracking. Mirrors `PieceReader`'s
    shape: the host wires this in, this module never imports
    `blocks.write_text`'s table files."""

    def read(self) -> dict: ...


def prologue_findings(text: str, inp: dict, names: list) -> list[Finding]:
    """Every violation `prologue_check.check()` finds, as a `Finding`.
    `scene` stays `None` (the one-day format has no scene id); `severity`
    stays "hard" (the check draws no distinction of its own -- every
    violation already blocked the scene from going out clean)."""
    result = check(text, inp, names)
    return [
        Finding(CHECK, "hard", None, f'The prologue violates the "{violation}" rule.')
        for violation in result.violations
    ]
