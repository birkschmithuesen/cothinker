# CoThinker — InScribe production surface: the group page
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Builds the HTML of the group page (chat plus co-thinker view plus phase
bar) from the static files and the group's current intents.

Everything the previous long-format application kept in inline strings is
read from `static/` unchanged; the markup that application built in code is
rebuilt here with the same elements, ids and classes. User-facing wording
comes from `page-text.toml`, never from Python.

Intent kinds rendered here (ADR 0006): `prompt` (chat bubbles, co-thinker
cards), `status` (phase bar, co-thinker status line), `choice_list` (button
bar under a bubble, or a selection list in the co-thinker view), `artefact`
(downloads). Anything an extension claims is rendered by the extension.

Payload conventions of the built-in renderer (all keys optional):

* prompt       `{"text": str, "view": "cothinker"}`; without `view` a bot bubble
* choice_list  `{"title": str, "options": [str | {"value","label","state"}],
               "view": "cothinker"}`; without `view` the options are buttons
               under a bubble carrying the title
* status       the phase bar (`phase:bar`, see `shared/session_runtime.py`) or
               `{"state": str}` for the co-thinker status line
* artefact     `{"name": str}` or `{"files": [str]}`: download links
"""
from __future__ import annotations

import html
import json
import re
import tomllib
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Mapping, Sequence

from shared.phases import PhaseSpec
from shared.session_runtime import ARTEFACT_NAME, PHASE_BAR
from shared.surface import ViewIntent

PACKAGE = Path(__file__).resolve().parent
STATIC = PACKAGE / "static"
PAGE_TEXT = PACKAGE / "page-text.toml"
DEFAULT_LANGUAGE = "de"

# Numbers the page hands to the static scripts (values of the previous
# application at its last state).
POLL_MS = 2000
POLL_MS_BACKGROUND = 10000
PTT_MIN_MS = 500
PTT_MAX_MS = 90_000
PTT_LOCK_PX = 60
PTT_CANCEL_PX = 80
UPLOAD_WAIT_MS = (1000, 3000, 8000)
UPLOAD_TIMEOUT_MS = 20_000
UPLOAD_WATCHDOG_MS = 90_000
SEGMENT_MS = 45_000
RELOAD_MS = 10 * 1000
VAD = {"pause_ms": 2500, "max_ms": 90_000, "min_speech_ms": 500, "rms": 0.01,
       "floor_factor": 2.5, "soft_after_ms": 30_000, "soft_pause_ms": 700,
       "calibration": True}
STREAM_OPEN_MIN_MS = 3000
STREAM_RECHECK_MS = 30_000
STREAM_WAIT_MAX_MS = 60_000

#: Where the page's own endpoints are, relative to the page itself (the
#: combined page lives at `/g/<token>/`, the chat-only page one level up at
#: `/g/<token>/chat`; `chat/...` resolves to the same place from both).
BASE = ""
PART_BASE = "parts/"
TABS = ("chat", "stand", "textbuch", "buehne")   # internal keys of the byte-pinned page script
LOOK = "b"

# Look `b` design tokens of the previous application (colour contrast of
# every pair was computed there, not guessed).
_MONO = ('ui-monospace, "SFMono-Regular", Menlo, Consolas, '
         '"Liberation Mono", monospace')
_SERIF = 'ui-serif, Georgia, "Times New Roman", "Liberation Serif", serif'
_SANS = '-apple-system, "Segoe UI", Roboto, "Helvetica Neue", sans-serif'
TOKENS_B = {
    "grund": "#120f10", "grund-2": "#1c1719", "grund-3": "#262022",
    "linie": "#3a3134", "rand": "#75656a", "text": "#f0e6d8",
    "text-leise": "#a79c90", "signal": "#f0b24a", "signal-tief": "#3a2a13",
    "auf-signal": "#120f10", "warn": "#7fd6a0", "auf-warn": "#120f10",
    "rec": "#c0362c", "auf-rec": "#ffffff", "radius": ".7rem",
    "radius-gross": "1.1rem", "tippflaeche": "2.75rem", "rec-hoehe": "4.75rem",
    "tabs-hoehe": "0rem", "schrift-lesen": _SANS, "schrift-tech": _MONO,
    "schrift-skript": _SERIF, "takt-schnell": "90ms", "takt-moment": "560ms",
    "vorhang-1": "#2a0f14", "vorhang-2": "#3a161c",
}

# Selectors the reduced-motion block silences (the look's own and the
# scoped ones of the chat and page styles).
MOVING = (
    "#ux-vorhang", "#ux-ansage", "#ux-belohnung", '#ux-vorhang[data-an="1"]',
    '#ux-belohnung[data-an="1"]', "#interview", "#interview::before",
    "#pegel span", ".tabs button", ".phase-knopf", ".blase.vorlaeufig::after",
    "#tippt::after", '#tippt[data-ux-denkt="1"]::after',
    '#interview[data-ux-zustand="startet"]::before',
    '#interview[data-ux-zustand="laeuft"]::before',
    'html[data-ux-interview="1"] #pegel span',
    'html[data-ux-interview="1"] #ux-rec-zeile',
    'html[data-ux-interview="1"] #interview[data-ux-zustand]',
    'html[data-ux-interview="1"] #interview::before',
    '#ux-belohnung[data-art="aufnahme"]',
)


# -- static files and text ---------------------------------------------------

@lru_cache(maxsize=None)
def static_text(name: str) -> str:
    """A static file exactly as stored (no newline translation)."""
    return (STATIC / name).read_bytes().decode("utf-8")


@lru_cache(maxsize=1)
def look_dark_css() -> str:
    """The authored dark-look rules (`look-dark.css`), kept outside static/
    because that folder holds only the byte-pinned files of the previous
    application."""
    return (PACKAGE / "look-dark.css").read_text(encoding="utf-8")


@lru_cache(maxsize=1)
def display_face_css() -> str:
    """The display face (ADR 0036) for the group pages: the Unbounded 800
    `@font-face` rules and `--ct-font-display`, taken from the generated
    `tokens.css` so the page names no font itself. The files are served at
    `fonts/<name>` next to the page."""
    css = (PACKAGE / "tokens.css").read_text(encoding="utf-8")
    faces = [m.group(0) for m in re.finditer(r"@font-face \{[^}]*\}", css) if "Unbounded" in m.group(0)]
    token = re.search(r"  --ct-font-display:[^;]+;", css).group(0)
    sizes = "\n".join(re.findall(r"  --ct-size-[a-z]+:[^;]+;", css))
    return "\n".join(faces) + "\n:root {\n" + token + "\n" + sizes + "\n}\n"


@lru_cache(maxsize=1)
def script_edit_js() -> str:
    """The authored script of the script view's edit forms (`script-edit.js`)."""
    return (PACKAGE / "script-edit.js").read_text(encoding="utf-8")


@lru_cache(maxsize=1)
def _all_text() -> dict:
    return tomllib.loads(PAGE_TEXT.read_text(encoding="utf-8"))


def page_languages() -> tuple[str, ...]:
    """The languages the page has copy for (the top-level tables of `page-text.toml`)."""
    return tuple(sorted(_all_text()))


def page_text(language: str | None) -> dict[str, dict[str, str]]:
    """The copy tables for `language`; keys a language lacks fall back to
    the default language."""
    tables = _all_text()
    merged = {sec: dict(vals) for sec, vals in tables[DEFAULT_LANGUAGE].items()}
    for sec, vals in tables.get(language or DEFAULT_LANGUAGE, {}).items():
        merged.setdefault(sec, {}).update(vals)
    return merged


def scope_css(css: str, scope: str) -> str:
    """Restricts every rule of a panel's CSS to the panel: `body` becomes the
    scope itself, everything else gets it as an ancestor. `@media` blocks stay
    and have their content scoped. Comments are left in place."""
    rule = re.compile(r"([^{}]+)\{([^{}]*)\}")

    def one_selector(selector: str) -> str:
        if selector == "body" or selector.startswith(("body[", "body.")):
            return scope + selector[len("body"):]
        if selector.startswith("body "):
            return f"{scope} {selector[len('body '):]}"
        if selector == "*":
            return f"{scope} *"
        return f"{scope} {selector}"

    def one(match: re.Match) -> str:
        selectors = match.group(1).strip()
        new = ", ".join(one_selector(s.strip()) for s in selectors.split(",") if s.strip())
        return f"{new} {{{match.group(2)}}}"

    out, rest = [], css
    while True:
        block = re.search(r"@media[^{]*\{", rest)
        if block is None:
            out.append(rule.sub(one, rest))
            break
        out.append(rule.sub(one, rest[:block.start()]))
        depth, i = 1, block.end()
        while i < len(rest) and depth:
            depth += {"{": 1, "}": -1}.get(rest[i], 0)
            i += 1
        out.append(block.group(0))
        out.append(rule.sub(one, rest[block.end():i - 1]))
        out.append("}")
        rest = rest[i:]
    return "".join(out)


def _tokens_css() -> str:
    lines = "\n".join(f"  --{k}: {v};" for k, v in TOKENS_B.items())
    return ":root {\n" + lines + "\n}\n"


def _reduced_motion_block() -> str:
    selectors = ",\n".join(MOVING)
    return ("@media (prefers-reduced-motion: reduce) {\n"
            f"{selectors} {{\n  animation: none !important;\n"
            "  transition: none !important;\n}\n"
            "#ux-vorhang { display: none !important; }\n}\n")


def js_text(text: str) -> str:
    """A text as a JS expression: JSON quotes and escapes, `</` defused so no
    text can end the script element. Substituted WITHOUT surrounding quotes."""
    return json.dumps(text, ensure_ascii=True).replace("</", "<\\/")


# -- safe HTML of bot text ---------------------------------------------------

_ALLOWED_TAGS = ("b", "i", "u", "s", "code", "pre", "blockquote")
_TAGS = re.compile(r"&lt;(/?)(" + "|".join(_ALLOWED_TAGS) + r")&gt;", re.IGNORECASE)
_LINK = re.compile(r"&lt;a href=&quot;(https?://[^&\s]+)&quot;&gt;", re.IGNORECASE)
_LINK_END = re.compile(r"&lt;/a&gt;", re.IGNORECASE)
_EVENT_ATTR = re.compile(r'\bon\w+\s*=\s*(".*?"|\'.*?\'|[^\s>]*)', re.IGNORECASE)
_DANGEROUS_SCHEME = re.compile(r"\b(javascript|data|vbscript):", re.IGNORECASE)
_BOLD = re.compile(r"\*\*([^*]+)\*\*")
_ITALIC = re.compile(r"\*([^*]+)\*")


def safe_html(text) -> str:
    """Bot text as safe HTML: unescape once, drop event attributes and script
    schemes, escape everything, then re-allow a closed list of tags and
    http(s) links and the light markdown (`**bold**`, `*italic*`)."""
    raw = html.unescape(text or "")
    raw = _EVENT_ATTR.sub("", raw)
    raw = _DANGEROUS_SCHEME.sub("", raw)
    masked = html.escape(raw, quote=True)
    masked = _BOLD.sub(r"<b>\1</b>", masked)
    masked = _ITALIC.sub(r"<i>\1</i>", masked)
    tagged = _TAGS.sub(lambda t: f"<{t.group(1)}{t.group(2).lower()}>", masked)
    linked = _LINK.sub(lambda t: (f'<a href="{t.group(1)}" target="_blank" '
                                  'rel="noopener noreferrer">'), tagged)
    linked = _LINK_END.sub("</a>", linked)
    return linked.replace("\n", "<br>")


_CARD_BOLD = re.compile(r"\*\*([^*]+)\*\*")
_CARD_ITALIC = re.compile(r"\*([^*]+)\*")
_CARD_HEADING = re.compile(r"^\*\*([^*]+)\*\*$")


def _card_inline(line: str) -> str:
    line = _CARD_BOLD.sub(r"<strong>\1</strong>", line)
    return _CARD_ITALIC.sub(r"<em>\1</em>", line)


def card_markdown(text: str) -> str:
    """A co-thinker card as a small safe HTML subset: blank lines separate
    paragraphs, `- ` starts a list, a line of exactly one `**label**` is a
    heading. Escapes first, then applies bold/italic to the escaped line."""
    blocks: list[str] = []
    items: list[str] = []

    def close_list() -> None:
        if items:
            blocks.append("<ul>" + "".join(f"<li>{z}</li>" for z in items) + "</ul>")
            items.clear()

    for raw in html.escape(text or "").split("\n"):
        line = raw.strip()
        if not line:
            close_list()
            continue
        bullet = re.match(r"^(?:-|•)\s+(.+)$", line)
        if bullet:
            items.append(_card_inline(bullet.group(1)))
            continue
        close_list()
        heading = _CARD_HEADING.match(line)
        if heading:
            blocks.append('<p class="buehne-ueberschrift"><strong>'
                          f'{heading.group(1)}</strong></p>')
            continue
        blocks.append(f"<p>{_card_inline(line)}</p>")
    close_list()
    return "".join(blocks)


# -- the phase bar -----------------------------------------------------------

def _title(titles: Mapping[str, str], language: str) -> str:
    return (titles.get(language) or titles.get("en")
            or next(iter(titles.values()), ""))


@dataclass(frozen=True)
class PhaseEntry:
    number: int            # 1-based position in the template's phase list
    id: str
    name: str
    sentence: str
    active: bool


def phase_entries(phases: Sequence[PhaseSpec], current: str, language: str) -> list[PhaseEntry]:
    return [PhaseEntry(i, p.id, _title(p.titles, language), _title(p.goal, language),
                       p.id == current)
            for i, p in enumerate(phases, start=1)]


def stepper_html(entries: Sequence[PhaseEntry], text: Mapping[str, str]) -> str:
    """Seven numbered segments, arrows to the previous and next phase, and the
    bottom sheet a tap opens (the phase-bar stepper UI)."""
    if not entries:
        return ""
    active = next((p for p in entries if p.active), entries[0])
    index = entries.index(active)
    previous = entries[index - 1] if index > 0 else None
    following = entries[index + 1] if index + 1 < len(entries) else None
    esc = html.escape

    segments = []
    for phase in entries:
        state = ("erledigt" if phase.number < active.number
                 else "aktiv" if phase.number == active.number else "kommend")
        mark = "✓" if state == "erledigt" else str(phase.number)
        segments.append(
            f'<li class="stepper-segment {state}" data-phase="{phase.number}" '
            f'data-bezeichnung="{esc(phase.name, quote=True)}" '
            f'data-satz="{esc(phase.sentence, quote=True)}" '
            f'data-bereit="1" data-fehlt="" '
            f'role="button" tabindex="0" '
            f'aria-label="{esc(phase.name, quote=True)}">'
            f'<span class="stepper-marke">{mark}</span></li>')

    def arrow(target: PhaseEntry | None, direction: int, css_class: str) -> str:
        if target is None:
            return f'<span class="{css_class}" aria-hidden="true"></span>'
        sign = "‹ " if direction == -1 else " ›"
        label = (f"{sign}{esc(target.name)}" if direction == -1
                 else f"{esc(target.name)}{sign}")
        return (f'<button type="button" class="{css_class}" '
                f'data-phase="{target.number}" '
                f'data-bezeichnung="{esc(target.name, quote=True)}" '
                f'data-satz="{esc(target.sentence, quote=True)}" '
                f'data-bereit="1" data-fehlt="">{label}</button>')

    sheet = (
        '<div class="sheet" id="phasensheet" hidden role="dialog" '
        'aria-modal="true" aria-labelledby="phasensheet-titel">'
        '<div class="sheet-hintergrund"></div>'
        '<div class="sheet-inhalt">'
        '<h3 id="phasensheet-titel"></h3>'
        '<p id="phasensheet-satz"></p>'
        '<p id="phasensheet-status"></p>'
        '<div class="sheet-knoepfe">'
        '<button type="button" id="phasensheet-los"></button>'
        f'<button type="button" id="phasensheet-bleib">{esc(text["sheet_stay"])}</button>'
        '</div></div></div>')
    hint = (f'<p class="stepper-hinweis" id="stepper-hinweis" hidden>'
            f'{esc(text["stepper_hint"])}</p>')
    return (
        f'<header class="phasenav" id="roadmap" data-stepper="1" '
        f'data-aktive-phase="{active.number}" data-begriffsboard="1">'
        f'<ol class="stepper" role="list">{"".join(segments)}</ol>'
        f'<div class="phasenav-zeile">'
        f'{arrow(previous, -1, "phasenav-zurueck")}'
        f'<span class="phasenav-aktuell">{esc(active.name)}</span>'
        f'{arrow(following, 1, "phasenav-vor")}'
        f'</div>'
        f'<p id="ux-naechstes" hidden></p>'
        f'{hint}'
        f'</header>\n{sheet}')


def tabs_html(active: str, text: Mapping[str, str], cothinker_visible: bool) -> str:
    labels = {"chat": text["tab_chat"], "stand": text["tab_workbench"],
              "textbuch": text["tab_script"], "buehne": text["tab_cothinker"]}
    buttons = "".join(
        f'<button type="button" role="tab" data-tab="{tab}" '
        f'aria-selected="{"true" if tab == active else "false"}"'
        f'{" hidden" if tab == "buehne" and not cothinker_visible else ""}>'
        f'{labels[tab]}</button>'
        for tab in TABS)
    return f'<nav class="tabs" role="tablist">{buttons}</nav>'


#: Phases (1-based) in which the co-thinker tab shows: as the previous
#: application at its last state, with the discussion and scene-card
#: profiles on.
COTHINKER_PHASES = frozenset({1, 2, 4, 5, 6})


# -- chat --------------------------------------------------------------------

def bubble_html(message: Mapping, shortcut_label: str, base: str = "") -> str:
    """One message as a bubble, with its button bar below if it has buttons."""
    kind = message.get("typ", "text")
    cls = "system" if kind == "system" else "text"
    parts = [f'<div class="blase {message["von"]} {cls}" data-id="{message["id"]}">'
             f'{safe_html(message.get("text"))}</div>']
    buttons = message.get("knoepfe") or []
    if buttons:
        rendered = "".join(
            f'<button type="button" data-message="{message["id"]}" '
            f'data-daten="{html.escape(data, quote=True)}">{html.escape(label)}</button>'
            for label, data in buttons)
        parts.append(f'<div class="leiste-label">{html.escape(shortcut_label)}</div>')
        parts.append(f'<div class="leiste" data-message="{message["id"]}">{rendered}</div>')
    return "\n".join(parts)


def _placeholder(phase_number: int | None, text: Mapping[str, str]) -> str:
    if phase_number == 4:
        return text["input_setting"]
    return text["input"]


def calibration_panel_html(text: Mapping[str, str]) -> str:
    e = html.escape
    return (
        f'  <button type="button" id="kalibrierung-neu" hidden>{e(text["calibration_again"])}</button>\n'
        '  <div class="kalibrierung-erinnerung" id="kalibrierung-erinnerung" '
        'role="status" hidden></div>\n'
        '  <div class="kalibrierung" id="kalibrierung" hidden>\n'
        '    <p id="kalibrierung-text"></p>\n'
        '    <div class="kalibrierung-balken" id="kalibrierung-balken" hidden '
        f'aria-label="{e(text["calibration_meter"], quote=True)}">\n'
        '      <span></span><i class="kalibrierung-marke"></i>\n'
        '    </div>\n'
        '    <div class="kalibrierung-knoepfe">\n'
        f'      <button type="button" id="kalibrierung-start" hidden>{e(text["calibration_start"])}</button>\n'
        f'      <button type="button" id="kalibrierung-sprechen" hidden>{e(text["calibration_speak"])}</button>\n'
        f'      <button type="button" id="kalibrierung-nochmal-hoeren" hidden>{e(text["calibration_again"])}</button>\n'
        f'      <button type="button" id="kalibrierung-versuch" hidden>{e(text["calibration_retry"])}</button>\n'
        f'      <button type="button" id="kalibrierung-weiter-trotzdem" hidden>{e(text["calibration_continue"])}</button>\n'
        f'      <button type="button" id="kalibrierung-ja" hidden>{e(text["calibration_yes"])}</button>\n'
        f'      <button type="button" id="kalibrierung-nein" hidden>{e(text["calibration_no"])}</button>\n'
        '    </div>\n'
        f'    <button type="button" id="kalibrierung-skip">{e(text["calibration_skip"])}</button>\n'
        '  </div>\n')


def ptt_display_html(text: Mapping[str, str]) -> str:
    e = html.escape
    return (
        '  <div id="ptt-anzeige" hidden>\n'
        '    <span id="ptt-schloss">🔒 ↑</span>\n'
        f'    <span id="ptt-wisch-hinweis">‹ {e(text["ptt_swipe"])}</span>\n'
        '    <span id="ptt-zeit"></span>\n'
        '    <div class="pegel" id="ptt-pegel" hidden><span></span></div>\n'
        '    <span id="ptt-hinweistext" hidden></span>\n'
        f'    <button type="button" id="ptt-senden" hidden>■ {e(text["send"])}</button>\n'
        f'    <button type="button" id="ptt-verwerfen" hidden '
        f'aria-label="{e(text["ptt_discard"], quote=True)}">✕</button>\n'
        '  </div>\n')


@dataclass(frozen=True)
class ChatView:
    title: str
    messages: Sequence[Mapping]
    last: int
    change: int
    phase_number: int | None
    nonce: str = ""


def chat_body(chat: ChatView, text: Mapping[str, str], *, base: str = BASE,
              group_link: bool = True) -> str:
    """The chat panel: heading, history, typing line, the foot with the
    input row and the (shown per phase by the page script, see `listen_offer.py`) listen and interview
    controls. Same elements, ids and classes as the previous application."""
    e = html.escape
    bubbles = "\n".join(bubble_html(m, text["shortcut"], base) for m in chat.messages)
    if not bubbles:
        bubbles = f'<p class="leer">{e(text["empty"])}</p>'
    nonce_field = (f'<input type="hidden" id="nonce" value="{e(chat.nonce, quote=True)}">\n')
    link = (f'<p><a href="./">{e(text["to_group_page"])}</a></p>\n' if group_link else "")
    vad = VAD
    listen_text = text["listen_on"]
    return (
        f"<h1>{e(chat.title or text['title'])}</h1>\n"
        f"{link}"
        f'<noscript><p class="leer">{e(text["no_script"])}</p></noscript>\n'
        f'<div class="verlauf" id="verlauf" data-letzte="{chat.last}" '
        f'data-aenderung="{chat.change}" '
        f'data-phase="{chat.phase_number or ""}">\n'
        f"{bubbles}\n</div>\n"
        '<div class="tippt" id="tippt"></div>\n'
        f"{nonce_field}"
        f'<div class="fuss" id="fuss" data-segment-ms="{SEGMENT_MS}"\n'
        f'     data-vad-pause-ms="{vad["pause_ms"]}" '
        f'data-vad-max-ms="{vad["max_ms"]}" '
        f'data-vad-min-speech-ms="{vad["min_speech_ms"]}"\n'
        f'     data-vad-rms="{vad["rms"]}" '
        f'data-vad-floor-faktor="{vad["floor_factor"]}"\n'
        f'     data-vad-weich-ab-ms="{vad["soft_after_ms"]}" '
        f'data-vad-weich-pause-ms="{vad["soft_pause_ms"]}"\n'
        f'     data-vad-kalibrierung="{1 if vad["calibration"] else 0}"\n'
        '     data-kalibrierung-modus=""\n'
        '     data-kalibrierung-boden="" '
        'data-kalibrierung-rede="" '
        'data-kalibrierung-schwelle=""\n'
        f'     data-interview="0" data-basis="{e(base, quote=True)}">\n'
        '  <div class="uhr" id="uhr" hidden></div>\n'
        '  <div class="pegel" id="pegel" hidden>'
        '<span></span><i class="pegel-schwelle"></i></div>\n'
        f"{calibration_panel_html(text) if vad['calibration'] else ''}"
        '  <div class="warteschlange" id="warteschlange"></div>\n'
        '  <div class="upload-warnung" id="upload-warnung" role="alert" hidden></div>\n'
        '  <div class="fehler" id="fehler" role="alert" hidden></div>\n'
        '  <p class="mitlauf-hinweis" id="mitlauf-hinweis" role="status" hidden></p>\n'
        '  <div class="angehalten" id="angehalten" role="alert" hidden>\n'
        '    <p id="angehalten-text"></p>\n'
        f'    <button type="button" id="nachreichen">{e(text["rest_submit"])}</button>\n'
        f'    <button type="button" id="verwerfen">{e(text["rest_discard"])}</button>\n'
        '  </div>\n'
        '  <button type="button" id="diskussion" data-laeuft="0" '
        'data-mithoeren-ziel="diskussion" hidden'
        f'>{e(listen_text)}</button>\n'
        '  <div class="interview-aktionen" id="diskussion-aktionen" hidden>\n'
        '    <button type="button" id="diskussion-beenden" data-discussion-done="1">'
        f'{e(text["listen_done"])}</button>\n'
        '  </div>\n'
        '  <button type="button" id="interview" data-laeuft="0" '
        'data-pausiert="0" hidden>'
        f'{e(text["interview_on"])}</button>\n'
        '  <div class="interview-aktionen" id="interview-aktionen" hidden>\n'
        f'    <button type="button" id="interview-pause">{e(text["interview_pause"])}</button>\n'
        f'    <button type="button" id="interview-beenden">{e(text["interview_end"])}</button>\n'
        '  </div>\n'
        '  <p class="interview-fremd-hinweis" id="interview-fremd-hinweis" '
        'role="status" hidden>'
        f'{e(text["listen_blocked"].format(beenden=text["interview_end"]))}</p>\n'
        f"{ptt_display_html(text)}"
        '  <div class="zeile">\n'
        '    <textarea id="eingabe" autocomplete="off" rows="1" '
        f'placeholder="{e(_placeholder(chat.phase_number, text), quote=True)}"></textarea>\n'
        f'    <button type="button" id="ptt" title="{e(text["ptt"], quote=True)}">🎤</button>\n'
        f'    <button type="button" id="senden">{e(text["send"])}</button>\n'
        "  </div>\n"
        "</div>\n"
        '<div class="bild-overlay" id="bild-overlay" hidden>\n'
        '  <button type="button" id="bild-overlay-schliessen" '
        f'aria-label="{e(text["close_image"], quote=True)}">✕</button>\n'
        '  <img id="bild-overlay-img" src="" alt="">\n'
        "</div>\n")


# -- co-thinker view -----------------------------------------------------------

def options_of(payload: Mapping) -> list[dict]:
    out = []
    for raw in payload.get("options") or []:
        if isinstance(raw, str):
            out.append({"value": raw, "label": raw, "state": ""})
        elif isinstance(raw, Mapping):
            label = str(raw.get("label") if raw.get("label") is not None else raw.get("value", ""))
            out.append({"value": str(raw.get("value", label)), "label": label,
                        "state": str(raw.get("state") or "")})
    return out


def is_cothinker(intent: ViewIntent) -> bool:
    return isinstance(intent.payload, Mapping) and intent.payload.get("view") == "cothinker"


def for_group(intent: ViewIntent) -> bool:
    """Whether the group page may show an intent: only the room's and a
    person's. Operator intents belong to the operator surface, never here."""
    return intent.audience == "room" or intent.audience.startswith("person:")


def selection_list_html(intent: ViewIntent, cothinker: Mapping[str, str]) -> str:
    """A selection list in the co-thinker view: per entry the three buttons
    (keep / drop / reword), a counter and a done button."""
    e = html.escape
    options = options_of(intent.payload)
    counts = {k: 0 for k in ("ja", "nein", "schaerfen", "offen")}
    for option in options:
        counts[option["state"] if option["state"] in counts else "offen"] += 1
    head = cothinker["selection_counter"].format(**counts)
    buttons = (("ja", "✓", cothinker["selection_yes"]), ("nein", "✗", cothinker["selection_no"]),
               ("schaerfen", "✎", cothinker["selection_sharpen"]))
    rows = []
    for number, option in enumerate(options, start=1):
        row = "".join(
            f'<button type="button" class="auswahl-knopf" data-wert="{value}" '
            f'aria-pressed="{"true" if value == option["state"] else "false"}" '
            f'aria-label="{e(name, quote=True)}">{mark}</button>'
            for value, mark, name in buttons)
        rows.append(f'<li data-nummer="{number}" data-zustand="{e(option["state"] or "offen", quote=True)}">'
                    f'<span class="auswahl-text">{e(option["label"])}</span>'
                    f'<span class="auswahl-knoepfe">{row}</span></li>')
    parts = [f'<div id="buehne-panel" data-ansicht="auswahl" data-liste="{e(intent.id, quote=True)}">',
             f'<p class="auswahl-zaehler">{e(head)}</p>']
    title = intent.payload.get("title")
    if title:
        parts.append(f'<h3 class="auswahl-titel">{e(str(title))}</h3>')
    if rows:
        parts.append(f'<ul class="auswahl">{"".join(rows)}</ul>')
    parts.append(f'<button type="button" class="auswahl-fertig">{e(cothinker["selection_done"])}</button></div>')
    return "".join(parts)


def status_line_html(intent: ViewIntent, states: Mapping[str, str]) -> str:
    payload = intent.payload if isinstance(intent.payload, Mapping) else {}
    state = str(payload.get("state") or "")
    if not state:
        return ""
    labels = {"listening": states["listens"], "transcribing": states["transcribes"],
              "thinking": states["thinks"], "working": states["thinks"],
              "silent": states["silent"]}
    label = labels.get(state, state)
    e = html.escape
    out = (f'<div id="cothinker-status" class="co-status co-{e(state)}" '
           f'data-zustand="{e(state)}" data-seit="">'
           '<span class="co-icon" aria-hidden="true"></span>'
           f'<span class="co-text">{e(label)}</span>'
           '<span class="co-dauer"></span></div>')
    detail = payload.get("detail")
    buffered = detail.get("count") if isinstance(detail, Mapping) else None
    if isinstance(buffered, int) and not isinstance(buffered, bool) and buffered > 0:
        out += (f'<div id="cothinker-puffer" class="co-puffer" data-anzahl="{buffered}">'
                f'{e(states["buffer"].format(n=buffered))}</div>')
    return out


def artefact_links(intent: ViewIntent, exists) -> list[str]:
    """The downloadable artefact names an artefact intent points at."""
    payload = intent.payload if isinstance(intent.payload, Mapping) else {}
    names = list(payload.get("files") or [])
    if payload.get("name"):
        names.append(payload["name"])
    return [n for n in names if isinstance(n, str) and ARTEFACT_NAME.match(n) and exists(n)]


def extension_asset_tags(extension_id: str, asset_names: Sequence[str]) -> str:
    """A `<link>`/`<script>` per asset of a loaded extension, pointing at
    the route that serves `templates/<template>/extensions/<id>/<name>`
    (`surfaces/inscribe_production/app.py`). The href/src is relative to the
    group page (`/g/<token>/...`), so it resolves the same whether the
    markup came from the full page or from the `buehne` fragment reload."""
    e = html.escape
    tags = []
    for name in asset_names:
        href = f"extensions/{e(extension_id, quote=True)}/{e(name, quote=True)}"
        if name.endswith(".css"):
            tags.append(f'<link rel="stylesheet" href="{href}">')
        elif name.endswith(".js"):
            tags.append(f'<script src="{href}"></script>')
    return "".join(tags)


def questions_overview_html(entries: Sequence[tuple[str, Sequence[str]]],
                            cothinker: Mapping[str, str]) -> str:
    """The questions-phase CoThinker view (issue #358): per term its
    questions, or that it has none yet; the original's markup, so the
    byte-pinned look-b-cothinker.css styles it."""
    e = html.escape
    if not entries:
        return ('<div id="buehne-panel" data-ansicht="fragen">'
                f'<p class="buehne-leer">{e(cothinker["questions_empty"])}</p></div>')
    items = []
    for term, questions in entries:
        attrs = f' data-begriff="{e(term, quote=True)}"'
        head = f'<span class="begriff">{e(term)}</span>' if term else ""
        if questions:
            inner = '<ul class="fragen">' + "".join(f"<li>{e(q)}</li>" for q in questions) + "</ul>"
        else:
            attrs += ' data-offen="1"'
            inner = f'<p class="fragen-offen">{e(cothinker["questions_open"])}</p>'
        items.append(f"<li{attrs}>{head}{inner}</li>")
    return ('<div id="buehne-panel" data-ansicht="fragen">'
            f'<h2 class="fragen-kopf">{e(cothinker["questions_heading"])}</h2>'
            f'<ol class="fragenuebersicht">{"".join(items)}</ol></div>')


def cothinker_panel(cards: Sequence[ViewIntent], lists: Sequence[ViewIntent],
                    statuses: Sequence[ViewIntent], artefacts: Sequence[str],
                    extension_fragments: Sequence[str], extension_assets: str,
                    cothinker: Mapping[str, str], states: Mapping[str, str],
                    overview: str = "") -> str:
    """The co-thinker board: status line, then a selection list if there is
    one, else the phase's `overview` (the questions overview) if given, else
    the newest card with history navigation; downloads and extension
    fragments (plus their `<link>`/`<script>` assets) below."""
    e = html.escape
    status_html = "".join(status_line_html(s, states) for s in statuses)
    if lists:
        body = selection_list_html(lists[0], cothinker)
    elif overview:
        body = overview
    else:
        newest_first = [c for c in cards if str(c.payload.get("text") or "").strip()][::-1]
        parts = []
        if newest_first:
            parts.append(f'<div id="buehne-tafel">{card_markdown(newest_first[0].payload["text"])}</div>')
        if len(newest_first) >= 2:
            parts.append('<div id="buehne-nav"></div>')
        if newest_first:
            payload = {
                "karten": [{"id": i, "text": c.payload["text"]}
                           for i, c in enumerate(reversed(newest_first), start=1)],
                "zurueck_text": cothinker["back"], "neu_praefix": cothinker["new_prefix"]}
            parts.append('<script type="application/json" id="buehne-verlauf-daten">'
                         + json.dumps(payload, ensure_ascii=True).replace("</", "<\\/")
                         + "</script>")
        if not parts:
            parts.append(f'<p class="buehne-leer">{e(cothinker["empty"])}</p>')
        body = f'<div id="buehne-panel">{"".join(parts)}</div>'
    if artefacts:
        links = "".join(f'<li><a href="files/{e(n, quote=True)}" download>{e(n)}</a></li>'
                        for n in artefacts)
        body += f'<ul class="buehne-downloads" id="buehne-downloads">{links}</ul>'
    if extension_fragments:
        body += ('<div class="buehne-extensions">' + "".join(extension_fragments)
                 + extension_assets + "</div>")
    return f"{status_html}{body}"


# -- the whole page --------------------------------------------------------------

def _filled(template: str, values: Mapping[str, str]) -> str:
    for key, value in values.items():
        template = template.replace(key, value)
    return template


def _chat_script(texts: Mapping[str, Mapping[str, str]]) -> str:
    return _filled(static_text("chat.js"), {
        "__POLL_MS__": str(POLL_MS), "__POLL_MS_HINTERGRUND__": str(POLL_MS_BACKGROUND),
        "__PTT_MIN_MS__": str(PTT_MIN_MS), "__PTT_MAX_MS__": str(PTT_MAX_MS),
        "__PTT_LOCK_PX__": str(PTT_LOCK_PX), "__PTT_CANCEL_PX__": str(PTT_CANCEL_PX),
        "__UPLOAD_WARTEN_MS__": json.dumps(list(UPLOAD_WAIT_MS)),
        "__UPLOAD_TIMEOUT_MS__": str(UPLOAD_TIMEOUT_MS),
        "__WATCHDOG_MS__": str(UPLOAD_WATCHDOG_MS),
        "__TEXTE__": json.dumps(dict(texts["js_chat"]), ensure_ascii=True).replace("</", "<\\/"),
    })


def _effects_script(texts: Mapping[str, Mapping[str, str]]) -> str:
    blocks = "".join(static_text(f"look-b-effects-{n}.js") for n in
                     ("thinking", "progress", "recording", "moments", "interview"))
    return _filled(static_text("look-b-effects.js.tmpl"), {
        "__TAKT_MOMENT__": TOKENS_B["takt-moment"].removesuffix("ms"),
        "__MOMENT__": "vorhang",
        "__TEXTE__": json.dumps(dict(texts["js_effects"]), ensure_ascii=False),
        "__BAUSTEINE__": blocks,
    })


def _shell(title: str, css: str, body: str, script: str, language: str) -> str:
    return (
        "<!doctype html>\n"
        f'<html lang="{html.escape(language)}"><head><meta charset="utf-8">\n'
        f"{static_text('viewport-meta.html')}\n"
        f"<title>{html.escape(title)}</title>\n"
        f"<style>{static_text('page-common.css')}{css}</style></head>\n<body>\n"
        f"{body}\n"
        f"<script>{script}</script>\n"
        "</body></html>\n")


def group_page(title: str, language: str, entries: Sequence[PhaseEntry], chat: ChatView,
               cothinker_html: str, workbench_html: str = "", script_html: str = "") -> str:
    """The combined page: phase bar, tabs, chat, Workbench, Script and
    co-thinker panels."""
    texts = page_text(language)
    page, phase_js = texts["page"], texts["js_phase"]
    active = next((p for p in entries if p.active), None)
    number = active.number if active else None
    visible = number in COTHINKER_PHASES
    body = [stepper_html(entries, page), tabs_html("chat", page, visible),
            f'<section class="panel panel-chat" id="tab-chat" role="tabpanel">\n'
            f'{chat_body(chat, texts["chat"], group_link=False)}\n</section>',
            f'<section class="panel panel-stand" id="tab-stand" role="tabpanel" hidden>\n'
            f'{workbench_html}\n</section>',
            f'<section class="panel panel-textbuch" id="tab-textbuch" role="tabpanel" hidden>\n'
            f'{script_html}\n</section>',
            # Hidden at load in every phase, as in the previous application:
            # the page script shows it when the phase allows and the tab is chosen.
            f'<section class="panel panel-buehne" id="tab-buehne" role="tabpanel" hidden>\n'
            f'{cothinker_html}\n</section>']
    css = (
        static_text("combined-page.css")
        + static_text("cothinker-keyframes.css")
        + scope_css(static_text("cothinker.css"), ".panel-buehne")
        + scope_css(static_text("chat.css"), ".panel-chat")
        + _tokens_css() + static_text("look-b-base.css") + static_text("look-b-tabs.css")
        + static_text("look-b-roadmap.css") + static_text("look-b-moments.css")
        + static_text("look-b-reward.css") + static_text("look-b-keyframes.css")
        + _reduced_motion_block() + static_text("look-b-print.css")
        + scope_css(static_text("look-b-chat.css"), ".panel-chat")
        + static_text("look-b-interview.css")
        + scope_css(static_text("look-b-cothinker.css"), ".panel-buehne")
        + scope_css(static_text("cothinker-cards.css") + static_text("cothinker-card-fields.css"),
                    ".panel-buehne")
        + static_text("mobile-shell.css.fmt").format(tabs_reihenfolge="order: 1;")
        + static_text("look-b-stepper.css")
        + display_face_css() + look_dark_css())
    script = (
        static_text("viewport-height.js")
        + _filled(static_text("combined-page.js"), {
            "__TABS__": json.dumps(list(TABS)),
            "__KARTEN_PHASE__": "(p === '6' && rm.dataset.begriffsboard === '1') || ",
            "__VORGABE__": "chat", "__BASIS__": BASE, "__BASIS_TEIL__": PART_BASE,
            "__NACHLADEN_MS__": str(RELOAD_MS),
            "__FEHLT__": js_text(phase_js["missing_hint"]),
            "__FEHLER_NETZ__": js_text(phase_js["network_error"]),
        })
        + _chat_script(texts)
        + _filled(static_text("intent-stream.js"), {
            "__BASIS__": BASE, "__STROM__": "stream",
            "__OEFFNEN_MIN_MS__": str(STREAM_OPEN_MIN_MS),
            "__NACHSEHEN_MS__": str(STREAM_RECHECK_MS),
            "__WARTEN_MAX_MS__": str(STREAM_WAIT_MAX_MS)})
        + _filled(static_text("phase-stepper.js"), {
            "__BASIS__": BASE, "__BASIS_TEIL__": PART_BASE,
            "__SHEET_FEHLER_NETZ__": js_text(phase_js["network_error"]),
            "__SHEET_STATUS_BEREIT__": js_text(phase_js["sheet_status_ready"]),
            "__SHEET_STATUS_OFFEN__": js_text(phase_js["sheet_status_open"]),
            "__SHEET_GEHE_ZU__": js_text(phase_js["sheet_go_to"])})
        + _filled(static_text("selection-list.js"), {
            "__BASIS__": BASE, "__BASIS_TEIL__": PART_BASE,
            "__AUSWAHL_ZAEHLER_FRAGEN__": js_text(texts["cothinker"]["selection_counter"]),
            "__AUSWAHL_ZAEHLER_SCHAERFUNG__": js_text(texts["cothinker"]["sharpening_counter"]),
            "__AUSWAHL_FEHLER_NETZ__": js_text(phase_js["network_error"]),
            "__AUSWAHL_FEHLER_UNGUELTIG__": js_text(page["invalid_selection"]),
            "__KARTE_JA__": js_text(texts["js_selection"]["card_yes"])})
        + script_edit_js()
        + _effects_script(texts))
    return _shell(title, css, "\n".join(body), script, language)


def chat_page(title: str, language: str, chat: ChatView) -> str:
    """The chat-only page (`/g/<token>/chat`): the chat panel alone."""
    texts = page_text(language)
    return _shell(title, static_text("chat.css"),
                  chat_body(chat, texts["chat"], group_link=True),
                  _chat_script(texts), language)
