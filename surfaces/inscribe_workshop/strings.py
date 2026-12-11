# CoThinker — surfaces/inscribe_workshop: the phone page's strings per table language
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""`strings.js` rendered for a table's language.

The master language (`de`) is `static/strings.js`, every other language
`static/strings.<code>.js`. Keys a language lacks are filled from the master;
an instance's `content/strings.override.json` (keyed by language) is applied
key by key. When nothing changes the file is served byte for byte, comments
and all. The files are one JS object literal assigned to `export const
STRINGS`; `parse_strings_module` reads that subset (comments, bare keys,
trailing commas, `+`-joined string literals) without a JS engine."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Callable, Union

from shared.instance import InstanceConfig, InstanceError

SUPPORTED: tuple[str, ...] = ("de", "en")   # languages with a strings file in static/
MASTER = "de"                                # the plain-named file the others are filled from


def strings_path(code: str, static_dir: Path) -> Path:
    name = "strings.js" if code == MASTER else f"strings.{code}.js"
    return Path(static_dir) / name


# --- a minimal parser for `export const STRINGS = {...};` ------------------------------
JSValue = Union[dict, list, str, float, int, bool, None]

MODULE_RE = re.compile(r"export\s+const\s+STRINGS\s*=\s*")
_IDENT_START = re.compile(r"[A-Za-z_$]")
_IDENT_CONT = re.compile(r"[A-Za-z0-9_$]")
_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "'": "'", "\\": "\\",
            "/": "/", "b": "\b", "f": "\f"}


class _Parser:
    def __init__(self, text: str, pos: int) -> None:
        self.s = text
        self.pos = pos
        self.n = len(text)

    def skip_trivia(self) -> None:
        s, n = self.s, self.n
        while self.pos < n:
            c = s[self.pos]
            if c in " \t\r\n":
                self.pos += 1
            elif c == "/" and self.pos + 1 < n and s[self.pos + 1] == "/":
                nl = s.find("\n", self.pos)
                self.pos = n if nl == -1 else nl + 1
            elif c == "/" and self.pos + 1 < n and s[self.pos + 1] == "*":
                end = s.find("*/", self.pos + 2)
                if end == -1:
                    raise ValueError(f"unterminated /* comment at offset {self.pos}")
                self.pos = end + 2
            else:
                break

    def peek(self) -> str:
        self.skip_trivia()
        return self.s[self.pos] if self.pos < self.n else ""

    def expect(self, ch: str) -> None:
        if self.peek() != ch:
            raise ValueError(f"expected {ch!r} at offset {self.pos}, found {self.peek()!r}")
        self.pos += 1

    def parse_value(self) -> JSValue:
        """A primary value, plus `+`-concatenation of further string literals
        (a long line wrapped as `"..." + "..."`); nothing else uses `+`."""
        value = self._parse_primary()
        while isinstance(value, str) and self.peek() == "+":
            self.pos += 1
            nxt = self._parse_primary()
            if not isinstance(nxt, str):
                raise ValueError(f"'+' concatenation with a non-string at offset {self.pos}")
            value += nxt
        return value

    def _parse_primary(self) -> JSValue:
        c = self.peek()
        if c == "":
            raise ValueError("unexpected end of input")
        if c == "{":
            return self._parse_object()
        if c == "[":
            return self._parse_array()
        if c == '"' or c == "'":
            return self._parse_string()
        if c == "-" or c.isdigit():
            return self._parse_number()
        return self._parse_keyword()

    def _parse_object(self) -> dict:
        self.expect("{")
        out: dict = {}
        if self.peek() == "}":
            self.pos += 1
            return out
        while True:
            key = self._parse_key()
            self.expect(":")
            out[key] = self.parse_value()
            c = self.peek()
            if c == ",":
                self.pos += 1
                if self.peek() == "}":
                    self.pos += 1
                    return out
                continue
            self.expect("}")
            return out

    def _parse_key(self) -> str:
        c = self.peek()
        if c == '"' or c == "'":
            return self._parse_string()
        start = self.pos
        if not (self.pos < self.n and _IDENT_START.match(self.s[self.pos])):
            raise ValueError(f"expected an object key at offset {self.pos}")
        self.pos += 1
        while self.pos < self.n and _IDENT_CONT.match(self.s[self.pos]):
            self.pos += 1
        return self.s[start:self.pos]

    def _parse_array(self) -> list:
        self.expect("[")
        out: list = []
        if self.peek() == "]":
            self.pos += 1
            return out
        while True:
            out.append(self.parse_value())
            c = self.peek()
            if c == ",":
                self.pos += 1
                if self.peek() == "]":
                    self.pos += 1
                    return out
                continue
            self.expect("]")
            return out

    def _parse_string(self) -> str:
        quote = self.s[self.pos]
        self.pos += 1
        out: list = []
        while True:
            if self.pos >= self.n:
                raise ValueError("unterminated string")
            c = self.s[self.pos]
            if c == quote:
                self.pos += 1
                return "".join(out)
            if c == "\n":
                raise ValueError(f"unterminated string (newline) at offset {self.pos}")
            if c == "\\":
                self.pos += 1
                if self.pos >= self.n:
                    raise ValueError("unterminated escape sequence")
                e = self.s[self.pos]
                if e in _ESCAPES:
                    out.append(_ESCAPES[e])
                    self.pos += 1
                elif e == "u":
                    hexs = self.s[self.pos + 1:self.pos + 5]
                    if len(hexs) != 4 or not re.fullmatch(r"[0-9a-fA-F]{4}", hexs):
                        raise ValueError(f"bad \\u escape at offset {self.pos}")
                    out.append(chr(int(hexs, 16)))
                    self.pos += 5
                elif e == "\n":
                    self.pos += 1   # JS line continuation inside a string
                else:
                    out.append(e)
                    self.pos += 1
                continue
            out.append(c)
            self.pos += 1

    def _parse_number(self) -> Union[int, float]:
        start = self.pos
        if self.s[self.pos] == "-":
            self.pos += 1
        while self.pos < self.n and (self.s[self.pos].isdigit() or self.s[self.pos] in ".eE+-"):
            self.pos += 1
        token = self.s[start:self.pos]
        try:
            return int(token)
        except ValueError:
            pass
        try:
            return float(token)
        except ValueError:
            raise ValueError(f"bad number {token!r} at offset {start}") from None

    def _parse_keyword(self) -> Union[bool, None]:
        start = self.pos
        while self.pos < self.n and _IDENT_CONT.match(self.s[self.pos]):
            self.pos += 1
        token = self.s[start:self.pos]
        if token == "true":
            return True
        if token == "false":
            return False
        if token == "null":
            return None
        raise ValueError(f"unexpected token {token!r} at offset {start}")


def parse_strings_module(text: str) -> dict:
    """`export const STRINGS = {...};` -> the object as plain Python values.
    `ValueError` on invalid syntax, a non-object top level or trailing content."""
    m = MODULE_RE.search(text)
    if not m:
        raise ValueError("no 'export const STRINGS = ...' assignment found")
    p = _Parser(text, m.end())
    value = p.parse_value()
    p.skip_trivia()
    if p.peek() == ";":
        p.pos += 1
    p.skip_trivia()
    if p.pos != p.n:
        raise ValueError(f"unexpected trailing content at offset {p.pos}")
    if not isinstance(value, dict):
        raise ValueError("STRINGS must be an object")
    return value


# --- rendering --------------------------------------------------------------------------
def _fill_missing(target: dict, master: dict) -> tuple[dict, bool]:
    """`target` with every key `master` has and `target` lacks filled in
    (recursively); `changed` is False when nothing was missing."""
    changed = False
    out = dict(target)
    for key, master_value in master.items():
        if key not in out:
            out[key] = master_value
            changed = True
        elif isinstance(master_value, dict) and isinstance(out[key], dict):
            merged, sub_changed = _fill_missing(out[key], master_value)
            if sub_changed:
                out[key] = merged
                changed = True
    return out, changed


def _apply_override(target: dict, override: dict) -> tuple[dict, bool]:
    """`target` with every key `override` names replaced (recursively); the
    instance wins key by key, sibling keys keep the surface's default."""
    changed = False
    out = dict(target)
    for key, override_value in override.items():
        if isinstance(override_value, dict) and isinstance(out.get(key), dict):
            merged, sub_changed = _apply_override(out[key], override_value)
            if sub_changed:
                out[key] = merged
                changed = True
        elif out.get(key) != override_value:
            out[key] = override_value
            changed = True
    return out, changed


def _load_override(instance: InstanceConfig | None, language: str) -> dict:
    """The optional `content/strings.override.json`; absent or broken -> {}."""
    if instance is None:
        return {}
    try:
        path = instance.content("strings.override.json")
    except InstanceError:
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    value = raw.get(language) if isinstance(raw, dict) else None
    return value if isinstance(value, dict) else {}


def _module(strings: dict) -> bytes:
    return (f"export const STRINGS = {json.dumps(strings, ensure_ascii=False, indent=2)};\n"
            ).encode("utf-8")


ROOM_WORDS_CONTENT = "external-display/strings.json"


def _load_room_words(instance: InstanceConfig | None,
                     log: Callable[[str], None] = print) -> dict:
    """The instance's room-mode words (`room` section of the wall's strings), keyed like the
    layout's `label_key` -- one source for the wall and the phone; absent or broken -> {}."""
    if instance is None:
        return {}
    try:
        path = instance.content(ROOM_WORDS_CONTENT)
    except InstanceError:
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        log(f"room words {ROOM_WORDS_CONTENT} unreadable ({exc}); using none")
        return {}
    room = raw.get("room") if isinstance(raw, dict) else None
    if not isinstance(room, dict):
        return {}
    return {k: v for k, v in room.items() if isinstance(k, str) and isinstance(v, str)}


def render_strings_bytes(language: str, static_dir: Path, instance: InstanceConfig | None = None,
                         log: Callable[[str], None] = print) -> bytes:
    """Raises `OSError` for a missing file and `ValueError` for an invalid one."""
    raw = strings_path(language, static_dir).read_text(encoding="utf-8")
    parsed = parse_strings_module(raw)        # proves the file is valid
    room_words = _load_room_words(instance, log)
    override, _ = _apply_override({"room": room_words} if room_words else {},
                                  _load_override(instance, language))
    if language == MASTER:
        merged, changed = _apply_override(parsed, override)
    else:
        master = parse_strings_module(strings_path(MASTER, static_dir).read_text(encoding="utf-8"))
        merged, changed = _fill_missing(parsed, master)
        merged, override_changed = _apply_override(merged, override)
        changed = changed or override_changed
    if not changed:
        return raw.encode("utf-8")
    log(f"strings {language}: rendered with filled or overridden keys")
    return _module(merged)


CUE_SHEET_CONTENT = "cue-sheet.json"
CUE_SHEET_STATIC = "cue-sheet-data.js"


def render_cue_sheet_bytes(static_dir: Path, instance: InstanceConfig | None = None) -> bytes:
    """The overview desk's cue sheet: the instance's `content/cue-sheet.json` as the module
    `gp-desk.js` imports, else the template's own example file unchanged. Raises `OSError` /
    `ValueError` for a missing static file or a broken instance file."""
    if instance is not None:
        try:
            path = instance.content(CUE_SHEET_CONTENT)
        except InstanceError:
            path = None
        if path is not None and path.is_file():
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or not isinstance(data.get("cues"), list):
                raise ValueError(f"{CUE_SHEET_CONTENT}: expected an object with a cues list")
            return (f"export const CUE_SHEET = {json.dumps(data, ensure_ascii=False, indent=2)};\n"
                    ).encode("utf-8")
    return (static_dir / CUE_SHEET_STATIC).read_bytes()
