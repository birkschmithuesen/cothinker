# CoThinker — InScribe production surface: template renderer extensions
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The extension point `extensions` (ADR 0007).

A template may ship a renderer for exactly one intent kind. It lives at
`templates/<template>/extensions/<name>/extension.toml` and plugs in here;
the surface itself stays generic. Only the loading and claiming mechanism
lives in this module.

Schema of `extension.toml` (all keys are strings):

    id            required  [a-z][a-z0-9-]{0,39}, unique within the template
    intent_prefix required  non-empty; the extension claims intents whose id
                            starts with it
    kind          required  exactly ONE intent kind (shared.surface.INTENT_KINDS)
    fragment      optional  file name inside the extension folder holding an
                            HTML fragment; default "fragment.html"

An intent is claimed by an extension if and only if its id starts with the
extension's `intent_prefix` AND its kind equals the extension's `kind`.
If several extensions match, the longest prefix wins. A claimed intent is
rendered by the extension and by nothing else; every other intent goes to
the built-in renderer (or is dropped there if its kind is unknown).

The fragment is a `string.Template` text. Placeholders are substituted with
HTML-escaped values: `${intent_id}`, `${block}`, `${audience}`, `${kind}`,
`${text}` (the payload's `text` entry or empty) and `${payload_json}`
(the payload as JSON). A fragment cannot run code.

An extension folder may additionally ship `<id>.css` and/or `<id>.js` (e.g.
`workbench.css`/`workbench.js` next to `workbench`'s `extension.toml`); no
manifest key names them, they are found by the extension's own id. The
surface serves each under `/g/{token}/extensions/{id}/{filename}`
(`surfaces/inscribe_production/app.py`) and references it from the
delivered page (`surfaces/inscribe_production/page.py`).
"""
from __future__ import annotations

import html
import json
import re
import string
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from shared.surface import INTENT_KINDS, ViewIntent

EXTENSIONS_DIRNAME = "extensions"
MANIFEST_NAME = "extension.toml"
DEFAULT_FRAGMENT = "fragment.html"
_ID = re.compile(r"^[a-z][a-z0-9-]{0,39}$")
_KEYS = {"id", "intent_prefix", "kind", "fragment"}


class ExtensionError(ValueError):
    """An `extension.toml` that does not follow the schema."""


#: The two asset suffixes a template may ship next to its manifest, named
#: after the extension's own id (e.g. `workbench.js`, `workbench.css`); no
#: manifest key is needed, so the existing four-key schema stays untouched.
ASSET_SUFFIXES = (".css", ".js")


@dataclass(frozen=True)
class Extension:
    id: str
    intent_prefix: str
    kind: str
    fragment: str            # the template text, read at load time
    path: Path

    def claims(self, intent: ViewIntent) -> bool:
        return intent.kind == self.kind and intent.id.startswith(self.intent_prefix)

    @property
    def asset_names(self) -> tuple[str, ...]:
        """The extension's own `<id>.css` / `<id>.js`, for each that exists
        in `path`."""
        return tuple(name for suffix in ASSET_SUFFIXES
                     if (self.path / (name := f"{self.id}{suffix}")).is_file())

    def render(self, intent: ViewIntent) -> str:
        payload = intent.payload
        text = payload.get("text", "") if isinstance(payload, dict) else ""
        values = {
            "intent_id": intent.id, "block": intent.block,
            "audience": intent.audience, "kind": intent.kind,
            "text": text if isinstance(text, str) else "",
            "payload_json": json.dumps(payload, ensure_ascii=False, default=str,
                                        sort_keys=True),
        }
        escaped = {k: html.escape(v, quote=True) for k, v in values.items()}
        return string.Template(self.fragment).safe_substitute(escaped)


class ExtensionSet:
    def __init__(self, extensions: Sequence[Extension] = ()) -> None:
        self._extensions = sorted(extensions, key=lambda e: -len(e.intent_prefix))

    def __iter__(self):
        return iter(self._extensions)

    def __len__(self) -> int:
        return len(self._extensions)

    def claiming(self, intent: ViewIntent) -> Extension | None:
        """The extension that claims `intent`, else None."""
        for extension in self._extensions:
            if extension.claims(intent):
                return extension
        return None

    def get(self, extension_id: str) -> Extension | None:
        """The extension with this id, else None."""
        return next((e for e in self._extensions if e.id == extension_id), None)


def load_extensions(template_dir: Path | str | None) -> ExtensionSet:
    """Loads every `<template_dir>/extensions/*/extension.toml`. A missing
    directory means no extensions; a malformed manifest raises
    `ExtensionError` (a template bug must not pass silently)."""
    if template_dir is None:
        return ExtensionSet()
    root = Path(template_dir) / EXTENSIONS_DIRNAME
    if not root.is_dir():
        return ExtensionSet()
    found: list[Extension] = []
    seen: set[str] = set()
    for manifest in sorted(root.glob(f"*/{MANIFEST_NAME}")):
        extension = _load_one(manifest)
        if extension.id in seen:
            raise ExtensionError(f"{manifest}: duplicate extension id {extension.id!r}")
        seen.add(extension.id)
        found.append(extension)
    return ExtensionSet(found)


def _load_one(manifest: Path) -> Extension:
    try:
        doc = tomllib.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as e:
        raise ExtensionError(f"{manifest}: unreadable: {e}") from e
    unknown = set(doc) - _KEYS
    if unknown:
        raise ExtensionError(f"{manifest}: unknown keys {sorted(unknown)}")
    ext_id, prefix, kind = doc.get("id"), doc.get("intent_prefix"), doc.get("kind")
    if not isinstance(ext_id, str) or not _ID.match(ext_id):
        raise ExtensionError(f"{manifest}: invalid id {ext_id!r}")
    if not isinstance(prefix, str) or not prefix:
        raise ExtensionError(f"{manifest}: intent_prefix must be a non-empty string")
    if not isinstance(kind, str):
        raise ExtensionError(f"{manifest}: kind must be exactly one intent kind (a string)")
    if kind not in INTENT_KINDS:
        raise ExtensionError(f"{manifest}: unknown intent kind {kind!r}")
    fragment_name = doc.get("fragment", DEFAULT_FRAGMENT)
    if not isinstance(fragment_name, str) or Path(fragment_name).name != fragment_name:
        raise ExtensionError(f"{manifest}: fragment must be a file name in the extension folder")
    try:
        fragment = (manifest.parent / fragment_name).read_text(encoding="utf-8")
    except OSError as e:
        raise ExtensionError(f"{manifest}: fragment unreadable: {e}") from e
    return Extension(ext_id, prefix, kind, fragment, manifest.parent)
