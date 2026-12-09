# CoThinker — gateway/quote_wall_config.py: the quote wall's instance keys (issue #380)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The single place that reads the quote wall's keys (design spec S§4.12):
`[quote_wall]` and `[secrets] curation_password` of `instance.toml`, plus the
checks of the instance's `[blocks.quote-station]` / `[blocks.quote-pick]`
overrides. Values are checked all at once, so `check` names every error."""
from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Mapping, Optional
from zoneinfo import ZoneInfo

from blocks.quote_station.flow import check_questions
from shared.instance import InstanceConfig, InstanceError, load

POSTERS_MAX = 50


class QuoteWallConfigError(Exception):
    pass


@dataclass(frozen=True)
class QuoteWallConfig:
    instance: InstanceConfig
    delete_after: date
    quota_hours: float
    feed_cors_origins: tuple[str, ...] = ()
    api_cors_origins: tuple[str, ...] = ()     # R2: pages served from another origin; empty = same-origin only
    late_pace: float = 1.0
    wall_posters_max: int = POSTERS_MAX
    curation_password_env: Optional[str] = None

    @property
    def language(self) -> str:
        return self.instance.languages[0]

    def today(self) -> date:
        """The instance-local date (`[instance] timezone`), for `delete_after`."""
        return datetime.now(ZoneInfo(self.instance.timezone)).date()


def _number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _origin(value: object) -> bool:
    return isinstance(value, str) and value.startswith(("https://", "http://")) and value.count("/") == 2

def _errors(qw: Mapping, secrets: Mapping, blocks: Mapping) -> list[str]:
    errs = []
    due = qw.get("delete_after")
    if not isinstance(due, date) or isinstance(due, datetime):
        errs.append("[quote_wall] delete_after must be a TOML date (YYYY-MM-DD)")
    if not _number(qw.get("quota_hours")) or qw["quota_hours"] <= 0:
        errs.append("[quote_wall] quota_hours must be a number > 0")
    for key in ("feed_cors_origins", "api_cors_origins"):
        origins = qw.get(key, [])
        if not isinstance(origins, list) or not all(_origin(o) for o in origins):
            errs.append(f'[quote_wall] {key} must be a list of origins like "https://www.example.org"')
    pace = qw.get("late_pace", 1.0)
    if not _number(pace) or pace < 0:
        errs.append("[quote_wall] late_pace must be a number >= 0")
    most = qw.get("wall_posters_max", POSTERS_MAX)
    if isinstance(most, bool) or not isinstance(most, int) or not 1 <= most <= POSTERS_MAX:
        errs.append(f"[quote_wall] wall_posters_max must be an integer 1..{POSTERS_MAX}")
    if "curation_password" not in secrets:
        errs.append("[secrets] curation_password must name the env variable holding the staff password")
    station = blocks.get("quote-station", {})
    if "questions" in station:
        try:
            check_questions(station["questions"])
        except ValueError as exc:
            errs.append(f"[blocks.quote-station] questions: {exc}")
    criteria = blocks.get("quote-pick", {}).get("criteria")
    if criteria is not None and (not isinstance(criteria, list) or not criteria
                                 or not all(isinstance(c, str) and c.strip() for c in criteria)):
        errs.append("[blocks.quote-pick] criteria must be a non-empty list of non-empty strings")
    return errs


def from_instance(instance: InstanceConfig) -> QuoteWallConfig:
    tables = instance.tables
    if "quote_wall" not in tables:
        raise QuoteWallConfigError("[quote_wall] section missing")
    qw = tables["quote_wall"]
    errs = _errors(qw, instance.secret_env, tables.get("blocks", {}))
    if errs:
        raise QuoteWallConfigError("; ".join(errs))
    return QuoteWallConfig(
        instance=instance, delete_after=qw["delete_after"], quota_hours=float(qw["quota_hours"]),
        feed_cors_origins=tuple(qw.get("feed_cors_origins", [])),
        api_cors_origins=tuple(qw.get("api_cors_origins", [])), late_pace=float(qw.get("late_pace", 1.0)),
        wall_posters_max=int(qw.get("wall_posters_max", POSTERS_MAX)),
        curation_password_env=instance.secret_env["curation_password"])


def check(path: Path) -> list[str]:
    """Every error of the instance at `path`, one line each; `[]` when valid."""
    try:
        instance = load(Path(path))
    except InstanceError as exc:
        return [str(exc)]
    if "quote_wall" not in instance.tables:
        return ["[quote_wall] section missing"]
    return _errors(instance.tables["quote_wall"], instance.secret_env, instance.tables.get("blocks", {}))


def curation_password(cfg: QuoteWallConfig, environ: Mapping[str, str] = os.environ) -> Optional[str]:
    """The staff password from the variable the instance names; None (curation
    answers 503, fail closed) when the variable is unset or empty."""
    if not cfg.curation_password_env:
        return None
    return environ.get(cfg.curation_password_env) or None
