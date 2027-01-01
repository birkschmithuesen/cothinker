# CoThinker — plugins/export: export a group's script, needs list and transcripts
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The `export` block (issue #85): a group takes its results out of the
tool. Three artefacts, each a download the group can take to rehearsal:

* the stage script per language, as Markdown, plain text or (`pdf = true`
  in config, default `false`) PDF (`script.py`) -- title, cast and
  setting when the piece has any, then every scene with its current text
  or a placeholder;
* the needs list the group keeps (set, props, technology, costume),
  editable through the `set_needs` tool or an `edit` action on intent
  `export:needs` (`needs.py`);
* one transcript per interview the `interview-round` block's recording
  mode has ended (`transcripts.py`), deterministic, no model call.

Every export is written through `ctx.artefact` and announced with a
`ViewIntent` of kind `"artefact"` (audience `room`), id `export:<kind>:...`
-- a download link for whichever surface renders artefact intents.

Consumes `block_output`: `{"from": "piece-model", "scene_cards": [...]}`
(the scenes as piece-model holds them; see `blocks.piece_model.events`)
and `{"from": "interview-round", "interview_ended": {"id", "name",
"segments"}}` (recording mode, `blocks.interview_round.recording`).

Known gap (see the task's review notes): `scene_cards` carries the
scene rows only, not the piece's title, cast or frame -- piece-model does
not put those on the event bus yet. Until it does, a piece reached only
through that event renders with an empty Cast/Setting section; the pure
`script.render` itself takes the whole piece and is already correct once
that data arrives (or when a test hands it a full piece dict directly).

Config: `pdf` (bool, default `False` -- the instance's PDF switch, the
previous application's `_pdf_aktiv`). Needs-list state should be kept per
group (template config `state_scope = "group"`, `shared.session_runtime`),
so it survives a session the way the piece does.
"""
from __future__ import annotations

import base64
from typing import Mapping, Optional, Sequence

from shared.kernel import PLUGIN_API_VERSION, PluginContext
from shared.instance import InstanceError
from shared.modules import CoreEvent, ToolSpec
from shared.surface import ViewIntent

from . import cues, needs, pdf, script, transcripts

__all__ = ["ExportPlugin", "make_plugin"]

BLOCK_ID = "export"
PIECE_FILE = "piece_cache.json"
NEEDS_FILE = "needs.json"
INTERVIEWS_FILE = "interviews.json"
SCRIPT_FORMATS = ("md", "txt", "pdf")


def _empty_piece() -> dict:
    return {"title": "", "frame": {}, "cast": [], "scenes": []}


class ExportPlugin:
    id = BLOCK_ID
    api_version = PLUGIN_API_VERSION

    def __init__(self) -> None:
        self._ctx: Optional[PluginContext] = None
        self._pdf_enabled = False

    def start(self, ctx: PluginContext, config: Mapping[str, object]) -> None:
        self._ctx = ctx
        self._pdf_enabled = bool(config.get("pdf", False))

    def on_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        if ev.kind == "block_output":
            self._on_output(ev.payload)
        elif ev.kind == "action":
            self._on_action(ev.payload)
        return ()

    def stop(self) -> None:
        self._ctx = None

    # --- events ----------------------------------------------------------------
    def _on_output(self, payload: Mapping[str, object]) -> None:
        cards = payload.get("scene_cards")
        if payload.get("from") == "piece-model" and isinstance(cards, list):
            self._store_scene_cards([c for c in cards if isinstance(c, Mapping)])
        ended = payload.get("interview_ended")
        if payload.get("from") == "interview-round" and isinstance(ended, Mapping):
            self._store_ended_interview(ended)

    def _on_action(self, payload: Mapping[str, object]) -> None:
        if payload.get("intent_id") != "export:needs":
            return
        inner = payload.get("payload") or {}
        if isinstance(inner, Mapping) and isinstance(inner.get("section"), str) \
                and isinstance(inner.get("items"), list):
            self.set_needs(inner["section"], list(inner["items"]))

    def _store_scene_cards(self, rows: Sequence[Mapping]) -> None:
        piece = self._ctx.state.read(PIECE_FILE) or _empty_piece()
        piece["scenes"] = [
            {"order": row.get("order", row.get("id")), "id": row.get("id"), "title": row.get("title", ""),
             "text": dict(row.get("text") or {}), "place": row.get("place", ""),
             "cues": dict(row.get("cues") or {}), "card_confirmed": bool(row.get("card_confirmed"))}
            for row in rows if not row.get("removed")
        ]
        self._ctx.state.write(PIECE_FILE, piece)

    def _store_ended_interview(self, ended: Mapping) -> None:
        iv_id = ended.get("id")
        if not isinstance(iv_id, str):
            return
        data = self._ctx.state.read(INTERVIEWS_FILE)
        items = [row for row in data.get("items", []) if row.get("id") != iv_id]
        items.append({"id": iv_id, "name": ended.get("name", iv_id),
                      "segments": [dict(s) for s in ended.get("segments", []) if isinstance(s, Mapping)]})
        self._ctx.state.write(INTERVIEWS_FILE, {"items": items})

    # --- shared helpers ----------------------------------------------------------
    def _piece(self) -> dict:
        piece = self._ctx.state.read(PIECE_FILE)
        return piece if piece else _empty_piece()

    def _ok(self, data: Mapping, warnings: Sequence[str] = ()) -> dict:
        return {"ok": True, "data": dict(data), "warnings": list(warnings), "rev": None, "error": None}

    def _fail(self, code: str, detail: str) -> dict:
        return {"ok": False, "data": {}, "warnings": [], "rev": None, "error": f"{code}: {detail}"}

    def _write_artefact(self, name: str, text: str) -> None:
        """Write where a surface serves downloads from. The production
        surface's `files/{artefact}` route and its `exists` check read the
        flat `artefacts/<name>`, which `ctx.artefact_bytes` writes; the
        per-block `ctx.artefact` folder is the fallback for a host that
        offers no bytes writer."""
        if self._ctx.artefact_bytes is not None:
            self._ctx.artefact_bytes(name, text.encode("utf-8"))
        else:
            self._ctx.artefact(name, text)

    def _emit_artefact(self, intent_id: str, kind: str, name: str, **extra) -> None:
        # `name` is what `page.artefact_links` reads; `artefact` stays for
        # consumers of the earlier payload shape.
        self._ctx.emit(ViewIntent(id=intent_id, block=self.id, kind="artefact", audience="room",
                                  payload={"name": name, "artefact": name, "kind": kind, **extra}))

    # --- tools ---------------------------------------------------------------------
    def export_script(self, language: str, format: str = "md") -> dict:
        if format not in SCRIPT_FORMATS:
            return self._fail("bad_args", f"format must be one of {SCRIPT_FORMATS}")
        if format == "pdf":
            return self._export_script_pdf(language)
        text = script.render(self._piece(), language, format)
        name = script.artefact_name(language, format)
        self._write_artefact(name, text)
        self._emit_artefact(f"export:script:{language}:{format}", "script", name,
                            language=language, format=format)
        return self._ok({"language": language, "format": format, "artefact": name, "text": text})

    def _export_script_pdf(self, language: str) -> dict:
        if not self._pdf_enabled:
            return {"ok": False, "data": {}, "rev": None, "error": "pdf_disabled",
                    "warnings": ["pdf_disabled: enable 'pdf' in the export block's config to export as PDF"]}
        piece = self._piece()
        text = script.render(piece, language, "md")
        try:
            pdf_bytes = pdf.render_pdf(piece.get("title") or "Script", text)
        except pdf.PdfError as e:
            return {"ok": False, "data": {}, "rev": None, "error": "pdf_failed",
                    "warnings": [f"pdf_failed: {e}"]}
        encoded = base64.b64encode(pdf_bytes).decode("ascii")
        name = script.artefact_name(language, "pdf")
        self._write_artefact(name, encoded)
        self._emit_artefact(f"export:script:{language}:pdf", "script", name, language=language, format="pdf")
        return self._ok({"language": language, "format": "pdf", "artefact": name, "pdf_base64": encoded})

    def set_needs(self, section: str, items: Sequence[str]) -> dict:
        if section not in needs.SECTIONS:
            return self._fail("unknown_section", section)
        if not all(isinstance(item, str) for item in items):
            return self._fail("bad_args", "items must be a list of strings")

        def mutate(current: dict) -> dict:
            return needs.set_section(current if current else needs.empty_needs(), section, items)

        new = self._ctx.state.update(NEEDS_FILE, mutate)
        return self._ok({"section": section, "items": new["sections"][section]})

    def export_needs(self, language: str) -> dict:
        data = self._ctx.state.read(NEEDS_FILE) or needs.empty_needs()
        data = needs.merge_derived(data, needs.derive(self._piece().get("scenes", [])))
        text = needs.render(data, language)
        name = needs.artefact_name(language)
        self._write_artefact(name, text)
        self._emit_artefact(f"export:needs:{language}", "needs", name, language=language)
        return self._ok({"language": language, "artefact": name, "text": text})

    def export_production_pack(self, language: str) -> dict:
        """Cue list, needs list and -- only when the instance supplies it --
        the consent text. A missing consent text is named, never replaced."""
        scenes = self._piece().get("scenes", [])
        cue_text, cue_name = cues.render(scenes, language), cues.artefact_name(language)
        self._write_artefact(cue_name, cue_text)
        self._emit_artefact(f"export:cues:{language}", "cues", cue_name, language=language)
        artefacts = [cue_name, self.export_needs(language)["data"]["artefact"]]
        missing: list[str] = []
        consent = self._consent_text(language)
        if consent is None:
            missing.append("consent")
        else:
            name = f"consent-{language}.md"
            self._write_artefact(name, consent)
            self._emit_artefact(f"export:consent:{language}", "consent", name, language=language)
            artefacts.append(name)
        warnings = [f"{m}_missing: the instance has no {m} text for '{language}'; it is left out" for m in missing]
        return self._ok({"language": language, "artefacts": artefacts, "missing": missing}, warnings)

    def _consent_text(self, language: str) -> Optional[str]:
        """The consent text lives only in the instance's content; there is no default."""
        instance = self._ctx.instance
        if instance is None:
            return None
        try:
            path = instance.content(f"consent.{language}.md")
        except InstanceError:
            return None
        text = path.read_text(encoding="utf-8")
        return text if text.strip() else None

    def export_transcripts(self) -> dict:
        data = self._ctx.state.read(INTERVIEWS_FILE)
        results = []
        for interview in data.get("items", []):
            text = transcripts.render(interview)
            name = transcripts.artefact_name(interview)
            self._write_artefact(name, text)
            self._emit_artefact(f"export:transcript:{interview['id']}", "transcript", name,
                                interview=interview["id"])
            results.append({"id": interview["id"], "name": interview.get("name"), "artefact": name, "text": text})
        return self._ok({"transcripts": results})

    def tools(self) -> list[ToolSpec]:
        return [
            ToolSpec("export_script", "Export the stage script in one language, as Markdown, plain text or "
                     "(when the instance enables it) PDF.",
                     {"type": "object", "properties": {
                         "language": {"type": "string"},
                         "format": {"type": "string", "enum": list(SCRIPT_FORMATS)}},
                      "required": ["language"]}, self.export_script),
            ToolSpec("set_needs", "Replace a needs-list section's unfinished items; items already done "
                     "stay.",
                     {"type": "object", "properties": {
                         "section": {"type": "string", "enum": list(needs.SECTIONS)},
                         "items": {"type": "array", "items": {"type": "string"}}},
                      "required": ["section", "items"]}, self.set_needs),
            ToolSpec("export_needs", "Export the current needs list (set, props, technology, costume).",
                     {"type": "object", "properties": {"language": {"type": "string"}},
                      "required": ["language"]}, self.export_needs),
            ToolSpec("export_production_pack", "Export the production pack: the video/sound/light cue "
                     "list per scene, the needs list (with needs derived from confirmed scene cards) and "
                     "the instance's consent text; a missing consent text is named, not replaced.",
                     {"type": "object", "properties": {"language": {"type": "string"}},
                      "required": ["language"]}, self.export_production_pack),
            ToolSpec("export_transcripts", "Export one transcript per interview the group has recorded.",
                     {"type": "object", "properties": {}}, self.export_transcripts),
        ]


def make_plugin() -> ExportPlugin:
    return ExportPlugin()
