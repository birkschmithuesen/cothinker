# CoThinker — InScribe production surface: the operator dashboard
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The operator's progress monitor across every group of a production
(issues #110, #347): one card per group with its act, a progress bar, what
the group has decided (interview write-ups, terms, questions) and a log,
plus a ticker of operator notes.

The monitor reads each group's `room` intents (read-only, through
`progress.py`) and its `operator` intents (the ticker): the operator sees
everything a group sees. The group page still never sees `operator`
(`page.for_group`). Nothing here calls `runtime.act()`; the monitor cannot
change a group's state.

`create_app(host)` builds its own small FastAPI app, separate from the
group page's (`app.py`): the two can be mounted together or served apart,
which stays an operator deployment decision rather than one this module
makes. One operator token (`SessionHost.verify_operator_token`) reaches
every group, unlike a group's own `link_token`; a wrong token and no
dashboard configured at all answer with the same 404, never a different
status that would tell the two apart.

Every word comes from `page-text.toml` (`[*.monitor]`); the look is the
generated `tokens.css` plus `monitor.css`, which reads `var(--ct-*)` only.
"""
from __future__ import annotations

import html
import logging
import math
import re
import threading
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping, Sequence

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, Response

from shared.plugin_registry import load_plugin
from shared.kernel import Plugin, PluginContext
from shared.llm import LlmPort
from shared.modules import StateStore
from shared.surface import ViewIntent

from . import page, progress
from .progress import GroupProgress
from .session_host import Group, SessionHost

PACKAGE = Path(__file__).resolve().parent
MONITOR_RELOAD_MS = 10_000
#: The ticker reloads the whole page, as the original build did.
TICKER_SCRIPT = "setInterval(function () { location.reload(); }, 60000);"
#: The original build's fixed ticker rhythm: the next update is expected this
#: many minutes after the newest entry, and the ticker counts as stuck beyond
#: `TICKER_STALE_MIN` minutes without one.
TICKER_INTERVAL_MIN = 10
TICKER_STALE_MIN = 15
#: How often the background writer of the operator-text cache looks for new texts.
FILL_INTERVAL_S = 20.0
#: The kind of an operator note (a facilitator remark), the ticker's content.
NOTE_KIND = "prompt"
#: The payload key of a note's time (epoch seconds), written by the note's writer.
NOTE_AT = "at"


def e(value: str, quote: bool = False) -> str:
    """Escape for element content; attributes pass `quote=True`."""
    return html.escape(value, quote=quote)


def for_operator(intent: ViewIntent) -> bool:
    """Whether the ticker may show an intent: the operator's only."""
    return intent.audience == "operator"


def _operator_intents(group: Group) -> list[ViewIntent]:
    return [i for i in group.runtime.intents.current() if for_operator(i)]


FONT_ASSET = re.compile(r"^[a-z0-9-]+\.woff2\Z")


def _font(name: str) -> Response:
    path = PACKAGE / "fonts" / name
    if FONT_ASSET.match(name) is None or not path.is_file():
        raise HTTPException(status_code=404, detail="not found")
    return Response(path.read_bytes(), media_type="font/woff2",
                    headers={"Cache-Control": "public, max-age=3600"})


def _clock_text(at: float | None) -> str:
    return time.strftime("%H:%M", time.localtime(at)) if at is not None else ""


def _date_time_text(at: float | None, fmt: str) -> str:
    """Date and time in the language's `[*.monitor] date_time` format; the
    original build's monitor showed both everywhere it showed a time."""
    if not isinstance(at, (int, float)) or isinstance(at, bool):
        return ""
    try:
        return time.strftime(fmt, time.localtime(at))
    except (ValueError, OverflowError, OSError):
        return ""


def _css() -> str:
    return ((PACKAGE / "tokens.css").read_text(encoding="utf-8") + "\n/* monitor.css */\n"
            + (PACKAGE / "monitor.css").read_text(encoding="utf-8"))


def _shell(title: str, heading_html: str, body: str, language: str, reload_ms: int | None = None) -> str:
    """The page frame. With `reload_ms` the monitor's soft-reload script runs
    (and the body carries the interval); without it, the ticker's full reload."""
    attr = f' data-reload-ms="{reload_ms}"' if reload_ms else ""
    script = ((PACKAGE / "monitor.js").read_text(encoding="utf-8") if reload_ms else TICKER_SCRIPT)
    viewport = (PACKAGE / "static" / "viewport-meta.html").read_text(encoding="utf-8").strip()
    return ("<!doctype html>\n"
            f'<html lang="{e(language, quote=True)}"><head><meta charset="utf-8">\n'
            f"{viewport}\n"
            f"<title>{e(title)}</title>\n<style>{_css()}</style></head>\n"
            f"<body{attr}>\n<h1>{heading_html}</h1>\n{body}\n"
            f"<script>{script}</script>\n"
            "</body></html>\n")


def _bar(p: GroupProgress) -> str:
    def state(i: int) -> str:
        return "done" if i < p.number else ("current" if i == p.number else "open")
    return ('<ol class="monitor-bar" aria-hidden="true">'
            + "".join(f'<li class="{state(i)}"></li>' for i in range(1, p.total + 1)) + "</ol>")


def _attention(p: GroupProgress, text: Mapping[str, str]) -> str:
    """The original's "needs attention" hint; of its triggers only failed model calls
    have a data source here (issue #359)."""
    if p.failed_recent < 1:
        return ""
    line = text["failed_one" if p.failed_recent == 1 else "failed_many"].format(count=p.failed_recent)
    return (f'<div class="monitor-attention" role="status"><b>{e(text["attention"])}</b>'
            f"<ul><li>{e(line)}</li></ul></div>")


def _numbers(p: GroupProgress, text: Mapping[str, str]) -> str:
    """The original's numbers row: recordings, summaries, scenes, last activity."""
    parts = [f'{e(text["status_done"])}: <b>{len(p.interviews)}</b>']
    if p.recording:
        parts.append(f'{e(text["status_running"])}: <b>1</b>')
    listing = ", ".join(parts) if p.interviews or p.recording else f'<span class="monitor-none">{e(text["none"])}</span>'
    return (f'<span>{e(text["recordings"]).format(list=listing)}</span>'
            f'<span>{e(text["summaries"]).format(count=f"<b>{len(p.interviews)}</b>")}</span>'
            f'<span>{e(text["scenes"]).format(count=f"<b>{int(p.scenes)}</b>")}</span>'
            f'<span>{e(text["last_activity"]).format(time=e(_date_time_text(p.last_activity, text["date_time"])))}</span>')


def _calls(p: GroupProgress, text: Mapping[str, str]) -> str:
    """The original's calls table; the tool log has no duration, so Median stays empty."""
    if not p.calls_today:
        return f'<p class="monitor-empty">{e(text["no_calls"])}</p>'
    head = "".join(f"<th>{e(c)}</th>" for c in text["call_columns"].split("|"))
    rows = "".join(
        f"<tr><td>{e(c['tool'])}</td><td>{int(c['count'])}</td><td>{int(c['failed'])}</td>"
        f"<td>{e(text['no_model'])}</td></tr>" for c in p.calls_today)
    return f'<table class="monitor-calls"><tr>{head}</tr>{rows}</table>'


def _shown(translate: Callable[[str], str | None] | None, value: str, pending: bool = True) -> str:
    """One free text, escaped, in the operator language when the cache holds
    it. A miss (the lookup answers None) stays in its own language inside
    `monitor-pending`, as the original marked it, when a translation is expected
    (`pending`); without a lookup the text is shown as is. A lookup that fails never breaks the page."""
    if translate is None or not value:
        return e(value)
    try:
        found = translate(value)
    except Exception:  # noqa: BLE001 -- text only; the page must still render
        found = None
    if isinstance(found, str):
        return e(found)
    return f'<span class="monitor-pending">{e(value)}</span>' if pending else e(value)


def _card(p: GroupProgress, text: Mapping[str, str], workbench: Mapping[str, str],
          group_href: Callable[[str], str] | None = None,
          translate: Callable[[str], str | None] | None = None,
          operator_language: str = "en") -> str:
    # A translation is expected unless the group already works in the operator language.
    expected = not (p.language and _same_language(p.language, operator_language))

    def t(value: str) -> str:
        return _shown(translate, value, expected)
    sections = []
    if p.setting:
        sections.append(f'<section class="monitor-setting"><h3>{e(text["setting"])}</h3>'
                        f"<p>{t(p.setting)}</p></section>")
    for css, value, key in (("story", p.story, "story"), ("core-theme", p.core_theme, "core_theme"),
                            ("main-conflict", p.main_conflict, "main_conflict")):
        if value:
            sections.append(f'<section class="monitor-{css}"><h3>{e(text[key])}</h3>'
                            f"<p>{t(value)}</p></section>")
    if p.characters:
        sections.append(f'<section class="monitor-characters"><h3>{e(text["characters"])}</h3><p>'
                        + " · ".join(f"<b>{t(c)}</b>" for c in p.characters) + "</p></section>")
    if p.interviews:
        lines = "".join(
            f"<li><b>{e(progress.interview_label(iv, n, workbench))}</b> "
            f"{' · '.join(t(f) for f in progress.short_forms(iv, limit=None))}</li>"
            for n, iv in enumerate(p.interviews, 1))
        sections.append(f'<section class="monitor-interviews"><h3>{e(text["interviews"])}</h3>'
                        f"<ul>{lines}</ul></section>")
    if p.terms:
        sections.append(f'<section class="monitor-terms"><h3>{e(text["terms"])}</h3>'
                        f"<p>{', '.join(t(x) for x in p.terms)}</p></section>")
    if p.question_groups:
        body = "".join((f'<h4 class="monitor-question-term">{t(g["heading"])}</h4>' if g["heading"] else "")
                       + "<ol>" + "".join(f'<li value="{int(r["n"])}">{t(r["text"])}</li>' for r in g["rows"])
                       + "</ol>" for g in p.question_groups)
        line = (f'<p class="monitor-sorting">{e(text["sorting"].format(kept=p.kept))}</p>'
                if p.sorting else "")
        sections.append(f'<section class="monitor-questions"><h3>{e(text["questions"])}</h3>{body}{line}</section>')
    if not sections:
        sections.append(f'<p class="monitor-empty">{e(text["nothing_yet"])}</p>')
    log = (f'<details class="monitor-log"><summary>{e(text["log"])}</summary>'
           f'<div class="monitor-numbers">{_numbers(p, text)}</div>'
           f'{_calls(p, text)}</details>')
    act = text["act"].format(number=p.number, total=p.total, name=p.phase_name)
    title = e(p.group_id)
    if p.link_token and group_href is not None:
        title = f'<a href="{e(group_href(p.link_token), quote=True)}">{title}</a>'
    badge = f'<span class="monitor-badge">{e(text["interview_mode"])}</span>' if p.recording else ""
    theme = f'<span class="monitor-piece-title">{t(p.title)}</span>' if p.title else ""
    return (f'<li class="monitor-card" data-group="{e(p.group_id, quote=True)}" data-act="{p.number}">'
            f'<div class="monitor-head"><h2>{title}</h2>{theme}{badge}</div>'
            f'<p class="monitor-act">{e(act)}</p>'
            f"{_bar(p)}{_attention(p, text)}{''.join(sections)}{log}</li>")


def _bots(progresses: Sequence[GroupProgress], text: Mapping[str, str]) -> str:
    head = "".join(f"<th>{e(c)}</th>" for c in text["bot_columns"].split("|"))
    rows = "".join(
        f"<tr><td>{e(p.bot['model'] or text['no_model'])}</td><td>{e(p.group_id)}</td>"
        f"<td>{e(text['no_model'])}</td>"
        f"<td>{e(_date_time_text(p.last_activity, text['date_time']))}</td></tr>" for p in progresses)
    return (f'<details class="monitor-bots"><summary>{e(text["bots"])}</summary>'
            f"<table><tr>{head}</tr>{rows}</table></details>")


def monitor_html(progresses: Sequence[GroupProgress], text: Mapping[str, str], as_of: str,
                 workbench: Mapping[str, str] | None = None, language: str = "en",
                 ticker_href: str = "ticker",
                 group_href: Callable[[str], str] | None = None,
                 translate: Callable[[str], str | None] | None = None) -> str:
    """`translate` is a cache-only lookup (text -> translation, or None when
    there is none); it must not call a model."""
    workbench = workbench or page.page_text(language)["workbench"]
    heading = (f'{e(text["heading"])} <span class="monitor-as-of">{e(text["as_of"].format(time=as_of))}</span> '
               f'<a class="monitor-tab-ticker" href="{e(ticker_href, quote=True)}">{e(text["ticker_link"])}</a>')
    ordered = sorted(progresses, key=lambda p: p.group_id)
    if not ordered:
        body = f'<p class="monitor-empty">{e(text["no_groups"])}</p>'
    else:
        body = '<ul class="monitor-groups">' + "".join(_card(p, text, workbench, group_href, translate, language) for p in ordered) + "</ul>"
    body += _bots(ordered, text)
    return _shell(text["title"], heading, body, language, MONITOR_RELOAD_MS)


@dataclass(frozen=True)
class TickerEntry:
    group_id: str
    text: str
    at: float | None
    tech: str | None = None


def _note_time(payload: Mapping) -> float | None:
    at = payload.get(NOTE_AT)
    if not isinstance(at, (int, float)) or isinstance(at, bool):
        return None
    return float(at) if math.isfinite(at) and 0 <= at < 1e11 else None


def ticker_entries(groups: Sequence[Group], translate) -> list[TickerEntry]:
    """Operator notes of every group, newest first by the note's own time
    (`payload["at"]`, set by whoever wrote the note). Notes without a time
    follow, in reverse board order across groups in `host.groups()` order.
    Every note is its own entry, as every line of the original's ticker file was."""
    entries = []
    for group in groups:
        for intent in _operator_intents(group):
            if intent.kind != NOTE_KIND or not isinstance(intent.payload, Mapping):
                continue
            text = intent.payload.get("text")
            if isinstance(text, str) and text.strip():
                entries.append(TickerEntry(group.group_id, translate(text), _note_time(intent.payload),
                                           tech if isinstance(tech := intent.payload.get("tech"), str) else None))
    entries.reverse()
    timed = sorted((x for x in entries if x.at is not None), key=lambda x: x.at, reverse=True)
    return timed + [x for x in entries if x.at is None]


def _age_text(at: float, now: float, text: Mapping[str, str]) -> str:
    minutes = max(0, int((now - at) // 60))
    return text["just_now"] if minutes < 1 else text["minutes_ago"].format(minutes=minutes)


def _ticker_head(entry: TickerEntry, now: float, text: Mapping[str, str]) -> str:
    """Time and age only; the group stands in the content."""
    if entry.at is None:
        return f'<span class="ticker-time">{e(text["no_time"])}</span> <span class="ticker-age"></span>'
    return (f'<span class="ticker-time">{e(_clock_text(entry.at))}</span> '
            f'<span class="ticker-age">{e(_age_text(entry.at, now, text))}</span>')


def _ticker_content(entry: TickerEntry) -> str:
    """The group heading over the note's lines as a list."""
    lines = [line for raw in entry.text.splitlines()
             if (line := raw.strip().removeprefix("\u2022").strip())]
    inner = ("<ul>" + "".join(f"<li>{e(line)}</li>" for line in lines) + "</ul>" if lines
             else '<p class="monitor-empty">\u2013</p>')
    return f'<div class="ticker-content"><h3>{e(entry.group_id)}</h3>{inner}</div>'


def _ticker_tech(entry: TickerEntry, text: Mapping[str, str]) -> str:
    """The note's tech lines as a traffic light that stays closed."""
    if entry.tech is None:
        return ""
    lines = [line for raw in entry.tech.splitlines() if (line := raw.strip())]
    warnings = sum(1 for line in lines if line.startswith("\u26a0"))
    if warnings:
        light, label = "ticker-tech-suspect", text["tech_suspect"].format(count=warnings)
    else:
        light, label = "ticker-tech-ok", text["tech_ok"]
    items = ("".join(f'<li class="ticker-warning">{e(line)}</li>' if line.startswith("\u26a0")
                     else f"<li>{e(line)}</li>" for line in lines) if lines else f"<li>{e(text['tech_ok'])}</li>")
    return (f'<details class="ticker-tech"><summary class="{light}">{e(label)}</summary>'
            f"<ul>{items}</ul></details>")


def _ticker_body(entry: TickerEntry, text: Mapping[str, str]) -> str:
    return _ticker_content(entry) + _ticker_tech(entry, text)


def _ticker_status(newest: TickerEntry, now: float, text: Mapping[str, str]) -> str:
    """The status line: last update, expected next update, and a warning once
    the newest entry is older than `TICKER_STALE_MIN` minutes."""
    if newest.at is None:
        shown, age, following = "\u2014", "", "\u2014"
    else:
        shown, age = _clock_text(newest.at), _age_text(newest.at, now, text)
        following = _clock_text(newest.at + TICKER_INTERVAL_MIN * 60)
    spans = (f"<span>{e(text['last_update'].format(time=shown, age=age))}</span>"
             f"<span>{e(text['next_update'].format(time=following))}</span>")
    if newest.at is not None:
        minutes = max(0, int((now - newest.at) // 60))
        if minutes > TICKER_STALE_MIN:
            spans += f'<span class="ticker-stale">{e(text["stuck"].format(minutes=minutes))}</span>'
    return f'<div class="ticker-status">{spans}</div>'


def ticker_html(entries: Sequence[TickerEntry], text: Mapping[str, str], now: float,
                language: str = "en") -> str:
    """The newest entry open as an `<article>`, every older one a closed
    `<details>`; above them a status line with the last
    update, the expected next one and, when stale, the stuck warning."""
    if not entries:
        body = f'<p class="monitor-empty">{e(text["ticker_empty"])}</p>'
    else:
        newest, older = entries[0], entries[1:]
        body = (_ticker_status(newest, now, text) + '<div class="ticker-list">'
                + f'<article class="ticker-new"><div class="ticker-head">{_ticker_head(newest, now, text)}</div>'
                  f"{_ticker_body(newest, text)}</article>"
                + "".join(f'<details class="ticker-old">'
                          f'<summary class="ticker-head">{_ticker_head(x, now, text)}</summary>'
                          f"{_ticker_body(x, text)}</details>" for x in older)
                + "</div>")
    return _shell(text["ticker_title"], e(text["ticker_heading"]), body, language)


def _translation_block(operator_language: str | None, llm: LlmPort | None,
                       state: StateStore | None) -> Plugin | None:
    """The translation block (`plugins/translation`), reached the way any
    surface reaches a block -- `shared.block_registry.load_block`, never a
    direct `blocks.*` import -- started just enough to serve its
    operator-text cache. None when translation is not configured."""
    if not operator_language or llm is None or state is None:
        return None
    block = load_plugin("translation")
    block.start(PluginContext(
        instance=None, session_dir=state.root, state=state, agent=None, llm=llm,
        language=operator_language, clock=time.time, emit=lambda intent: None,
        artefact=lambda name, text: None), {"operator_language": operator_language})
    return block


_LOG = logging.getLogger(__name__)
MAX_CALLS_PER_PASS = 20
MAX_BACKOFF_S = 600.0


def _same_language(a: str, b: str) -> bool:
    return a.strip().lower().split("-")[0] == b.strip().lower().split("-")[0]


def _card_texts(p: GroupProgress) -> list[str]:
    """Every free text a card shows through the translation lookup."""
    texts = [p.title, p.setting, p.story, p.core_theme, p.main_conflict, *p.characters, *p.terms]
    for iv in p.interviews:
        texts += progress.short_forms(iv, limit=None)
    for g in p.question_groups:
        texts.append(g["heading"])
        texts += [r["text"] for r in g["rows"]]
    return [t for t in texts if isinstance(t, str) and t.strip()]


def _note_texts(group: Group) -> list[str]:
    return [i.payload["text"] for i in _operator_intents(group)
            if i.kind == NOTE_KIND and isinstance(i.payload, Mapping)
            and isinstance(i.payload.get("text"), str) and i.payload["text"].strip()]


def fill_operator_cache(host: SessionHost, translation: Plugin, operator_language: str,
                        language: str, now: float,
                        log: logging.Logger | None = None) -> tuple[int, bool]:
    """The only writer of the operator-text cache, run off the page requests:
    translates every card text and ticker note of a group that works in another
    language than the operator and is not cached yet, at most
    MAX_CALLS_PER_PASS model calls per pass. The pass stops at the first model
    failure (logged as a warning); the text stays original and is tried again
    next pass. Returns (texts translated, whether a model call failed)."""
    log = log or logging.getLogger(__name__)
    done = calls = 0
    for group in host.groups():
        try:
            if _same_language(str(group.language or ""), operator_language):
                continue
            texts = _card_texts(progress.group_progress(group, language, now)) + _note_texts(group)
        except Exception as exc:  # noqa: BLE001 -- one group must not stop the others
            log.warning("operator-text fill: group %s: %s: %s",
                        getattr(group, "group_id", "?"), type(exc).__name__, exc)
            continue
        for text in dict.fromkeys(texts):
            if translation.cached_operator_text(text, operator_language) is not None:
                continue
            if calls >= MAX_CALLS_PER_PASS:
                return done, False
            calls += 1
            try:
                translation.translate_operator_text(text, operator_language)
                done += 1
            except Exception as exc:  # noqa: BLE001 -- model/cache trouble stays off the page
                log.warning("operator-text fill: %s: %s", type(exc).__name__, exc)
                return done, True
    return done, False


def create_app(host: SessionHost, *, operator_language: str | None = None,
               llm: LlmPort | None = None, state: StateStore | None = None,
               clock: Callable[[], float] = time.time, group_base: str = "",
               fill_interval_s: float = FILL_INTERVAL_S) -> FastAPI:
    """`group_base` prefixes the card links `/g/<token>/` (a trailing slash is dropped), for a
    monitor served apart from the group pages.
    `operator_language`/`llm`/`state` are optional together: without all
    three, ticker text is served exactly as the group's blocks wrote it.
    With translation configured, a background thread (started with the app,
    never inside a page request) fills the cache every `fill_interval_s`,
    backing off exponentially after a failed pass;
    `app.state.fill_operator_cache()` runs one pass."""
    base = group_base.rstrip("/")
    translation = _translation_block(operator_language, llm, state)
    language = operator_language or "en"

    def fill_pass() -> tuple[int, bool]:
        if translation is None:
            return 0, False
        return fill_operator_cache(host, translation, operator_language, language, clock(), _LOG)

    def fill() -> int:
        return fill_pass()[0]

    def loop(stop: threading.Event) -> None:
        delay = fill_interval_s
        while not stop.is_set():
            try:
                failed = fill_pass()[1]
            except Exception:  # noqa: BLE001 -- the writer never dies
                _LOG.exception("operator-text fill: pass failed")
                failed = True
            delay = min(max(delay * 2, fill_interval_s), MAX_BACKOFF_S) if failed else fill_interval_s
            stop.wait(delay)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        stop = threading.Event()
        worker = None
        if translation is not None:
            worker = threading.Thread(target=loop, args=(stop,), name="operator-text-fill", daemon=True)
            worker.start()
        try:
            yield
        finally:
            stop.set()
            if worker is not None:
                worker.join(timeout=5)
    app = FastAPI(title="InScribe production operator monitor",
                  docs_url=None, redoc_url=None, lifespan=lifespan)
    app.state.fill_operator_cache = fill

    def words() -> Mapping[str, str]:
        return page.page_text(language)["monitor"]

    def html_response(body: str) -> HTMLResponse:
        return HTMLResponse(body, headers={"Cache-Control": "no-store"})

    def lookup(text: str) -> str | None:
        """Cache only: a page request never waits on a model."""
        if translation is None:
            return None
        return translation.cached_operator_text(text, operator_language)

    def translate(text: str) -> str:
        found = lookup(text)
        return text if found is None else found

    def require_operator(token: str) -> None:
        if not host.verify_operator_token(token):
            raise HTTPException(status_code=404, detail="not found")

    # The inlined tokens.css names `fonts/<flat-name>.woff2`, which a browser
    # resolves next to the page: /dashboard/fonts/ for the monitor and
    # /dashboard/{token}/fonts/ for the ticker. The shared font files are not
    # secret, so neither route asks for the token (same flat-name rule as the
    # external display).
    @app.get("/dashboard/fonts/{name}")
    def monitor_font(name: str):
        return _font(name)

    @app.get("/dashboard/{token}/fonts/{name}")
    def ticker_font(token: str, name: str):
        return _font(name)

    @app.get("/dashboard/{token}", response_class=HTMLResponse)
    def dashboard(token: str):
        require_operator(token)
        text = words()
        now = clock()
        progresses = [progress.group_progress(g, language, now) for g in host.groups()]
        return html_response(monitor_html(progresses, text, _date_time_text(now, text["date_time"]),
                                          language=language, ticker_href=f"/dashboard/{token}/ticker",
                                          group_href=lambda t: f"{base}/g/{t}/",
                                          translate=lookup if translation is not None else None))

    @app.get("/dashboard/{token}/ticker", response_class=HTMLResponse)
    def ticker(token: str):
        require_operator(token)
        return html_response(ticker_html(ticker_entries(host.groups(), translate), words(), clock(), language))

    return app
