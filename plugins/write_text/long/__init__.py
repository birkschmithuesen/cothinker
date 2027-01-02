# CoThinker — plugins/write_text/long: the long format's scene text, stage script and stage card
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""`write-text` in `mode = "long"`: the text of a long-format piece, written scene by scene from
the confirmed scene cards.

Tools (every result in the envelope `{"ok", "data", "warnings", "rev", "error"}`; an unmet phase
condition is a warning, never a refusal):

* `write_scene_text(scene, language?)`: the scene's text from its card, one model call.
* `revise_text(scene, instruction)`: rewrite it on the group's instruction; the previous text
  stays as an earlier version; the scene is open again.
* `shorten_scene(scene, factor?)`: the same, shortened (default factor 0.75).
* `accept_version(scene, language)`: marks that language's text final (per language).
* `add_script_note(scene, text, source, confirmed_by?)`: a standing wish for the scene. Rule D:
  `source = "group"` is added; `"agent_proposal"` is held as a proposal until `confirmed_by`
  names who in the group confirmed it.
* `write_stage_card(discussion_ref)`: one model call; the card, or nothing.
* `write_short_story(discussion_ref, direction?)`: one model call, only when config `short_story`
  turns it on; the frame-phase short story, split into sections (`lengths.py`/`short_story.py`).

`run_post_pass` (`passes.py`) is not a tool: it is the length frame's own rewrite, called after a
scene already has text, with config `length_frame` active -- the one further writing run that
shortens or de-machine-speaks a scene that is over its word budget or a language-pass limit.

The block never writes the piece. Every text leaves as
`block_output {"from": "write-text", "text": {"scene", "language", "text", "source"[, "final"]}}`
for piece-model to store (`final: true` marks the accepted version: piece-model marks the stored
version final and does not store the text again). A tool cannot return events,
so it queues them; they are handed out when the host's `block_output {"from": "write-text",
"tool_call": ...}` for that call reaches `on_event`.

Consumes: `block_output {"scene_cards": [...]}` with the scenes as piece-model holds them (`id`,
`order`, `title`, `card_type`, `card_about`, `points`, `card_quotes`, `card_confirmed`, `text` and
`final` per language, `text_versions`; piece-model sends it after storing a text; scenes are taken
in the piece's `order`, a card that is not confirmed is a warning), `block_output {"discussion": {"ref", "terms",
"questions", "setting", "figures", "story", "agreements", "transcript"}}`, and with
`chat_text_is_script` the conversation's `agent_reply {"text"}`: a reply that is a complete
version of a scene becomes the scene's text (source `chat`), announced as a `status` intent
`write-text:script_note {"scene", "message"}`, the paragraph diff with `change_in_chat`.

Config: `chat_text_is_script`, `change_in_chat`, `bilingual` (with `second_language`),
`writer_model` (handed to the model port only when `complete` takes a `model` argument; the shared
port does not, so the host builds the block's `llm` with that model, the block warns
`writer_model_ignored` and a version records `model` only when one was passed),
`text_kind` (`script`, default, or `prose`), `omit_quotes`, `frame` (the group's frame text for the
scene prompts), `transcript_chars`, `prompt_language` (default the session's, `de` or `en`),
`length_frame` and `language_pass` (read by `lengths.py`/`passes.py`, both off by default), and
`short_story` (`{"active"}`, gates the `write_short_story` tool).
"""
from __future__ import annotations

import dataclasses
import inspect
from typing import Mapping, Optional, Sequence

from shared.kernel import PluginContext
from shared.modules import CoreEvent, ToolSpec
from shared.surface import ViewIntent

from . import revise, script, short_story, stage_card
from . import scene as scene_mod

NOTE_INTENT = "write-text:script_note"
SOURCES = ("group", "agent_proposal")


class LongFormat:
    block_id = "write-text"

    def start(self, ctx: PluginContext, config: Mapping[str, object]) -> None:
        self.ctx = ctx
        cfg = dict(config)
        if ctx.instance is not None:
            cfg = {**ctx.instance.plugin_config(self.block_id), **cfg}
        self.primary = str(cfg.get("language") or ctx.language)
        self.second: Optional[str] = None
        if cfg.get("bilingual"):
            self.second = str(cfg.get("second_language") or "")
            if not self.second or self.second == self.primary:
                raise ValueError("write-text: bilingual needs a second_language different from the language")
        self.chat_text_is_script = bool(cfg.get("chat_text_is_script"))
        self.change_in_chat = bool(cfg.get("change_in_chat"))
        self.writer_model = cfg.get("writer_model") or None
        self.model_used: Optional[str] = None   # the model the last call was actually given
        self.text_kind = str(cfg.get("text_kind", "script"))
        if self.text_kind not in ("script", "prose"):
            raise ValueError(f"write-text: unsupported text_kind {self.text_kind!r}")
        self.omit_quotes = bool(cfg.get("omit_quotes"))
        self.frame = str(cfg.get("frame") or "")
        self.transcript_chars = int(cfg.get("transcript_chars") or stage_card.DEFAULT_TRANSCRIPT_CHARS)
        wanted = str(cfg.get("prompt_language") or ctx.language)
        self.prompt_language = wanted if wanted in ("de", "en") else "en"
        self.config = cfg                  # the length frame, the language pass and the short story read from here
        self.short_story_active = bool((cfg.get("short_story") or {}).get("active", False))
        self.book = script.ScriptBook(ctx.state)
        self.discussions: dict[str, Mapping] = {}
        self.calls: list[str] = []         # the kind of every model call, in order
        self._outbox: list[dict] = []

    # --- events ------------------------------------------------------------------------
    def on_event(self, ev: CoreEvent) -> Sequence[CoreEvent]:
        payload = ev.payload
        if ev.kind == "block_output":
            if payload.get("from") == self.block_id:
                return self._drain() if "tool_call" in payload else ()
            cards = payload.get("scene_cards")
            if isinstance(cards, list):
                self.book.load_cards([c for c in cards if isinstance(c, Mapping)])
            discussion = payload.get("discussion")
            if isinstance(discussion, Mapping) and isinstance(discussion.get("ref"), str):
                self.discussions[discussion["ref"]] = dict(discussion)
        elif ev.kind == "agent_reply" and self.chat_text_is_script:
            return self._take_chat_version(payload.get("text"))
        return ()

    def _drain(self) -> list[CoreEvent]:
        out, self._outbox = self._outbox, []
        return [CoreEvent("block_output", p) for p in out]

    def queue(self, payload: dict) -> None:
        self._outbox.append(payload)

    def emit_text(self, number: int, language: str, text: str, source: str, final: bool = False) -> None:
        body = {"scene": number, "language": language, "text": text, "source": source}
        if final:
            body["final"] = True
        self.queue({"from": self.block_id, "text": body})

    def _take_chat_version(self, text) -> Sequence[CoreEvent]:
        hit = script.chat_version(self.book.ordered(), text, self.primary)
        if hit is None:
            return ()
        number, version = hit
        rec = self.book.scene(number)
        old = rec["texts"].get(self.primary)
        self.book.set_text(rec, self.primary, version, "chat")
        rec["chat_text"] = version
        self.book.save()
        total = len(self.book.scenes)
        message = script.diff_message(number, total, old, version, None, self.prompt_language) \
            if self.change_in_chat else None
        message = message or script.ready_message(number, total, rec["title"], self.prompt_language)
        self.ctx.emit(ViewIntent(id=NOTE_INTENT, block=self.block_id, kind="status", audience="room",
                                 payload={"scene": number, "message": message}))
        self.emit_text(number, self.primary, version, "chat")
        return self._drain()

    # --- helpers the writing modules use ------------------------------------------------
    def complete(self, kind: str, system: str, user: str, timeout_s: float) -> str:
        llm = self.ctx.llm
        if llm is None:
            raise RuntimeError("no model configured")
        self.calls.append(kind)
        kwargs: dict = {"timeout_s": timeout_s}
        self.model_used = None
        if self.writer_model and _takes_model(llm.complete):
            kwargs["model"] = self.model_used = self.writer_model
        return llm.complete(system, user, **kwargs)

    def writing_warnings(self, rec: Mapping, language: str) -> list[str]:
        """Warnings a writing run starts with: a configured `writer_model` the port cannot take
        (the host builds the block's `llm` with that model instead), a card the group has not
        confirmed, and a final text that this run opens again."""
        out = []
        if self.writer_model and self.model_used is None:
            out.append("writer_model_ignored: the model port takes no model argument; the host picks it")
        if rec.get("confirmed") is False:
            out.append(f"card_not_confirmed: the card of scene {rec['number']} is not confirmed yet")
        if rec["final"].get(language):
            out.append(f"reopened: scene {rec['number']} ({language}) was final and is open again")
        return out

    def ok(self, data: Mapping, warnings: Sequence[str] = ()) -> dict:
        return {"ok": True, "data": dict(data), "warnings": list(warnings), "rev": None, "error": None}

    def fail(self, code: str, detail: str) -> dict:
        return {"ok": False, "data": {}, "warnings": [], "rev": None, "error": f"{code}: {detail}"}

    def consume_notes(self, rec: dict) -> None:
        """A written run applied the pending notes: they stay as standing wishes for later runs."""
        for n in rec["notes"]["pending"]:
            if n["text"] not in rec["notes"]["used"]:
                rec["notes"]["used"].append(n["text"])
        rec["notes"]["pending"] = []

    def written(self, rec: dict, language: str, previous: Optional[str], warnings: Sequence[str],
                short: Optional[str] = None) -> dict:
        versions = rec["versions"].get(language, [])
        return self.ok({
            "scene": rec["number"], "language": language, "text": rec["texts"][language],
            "texts": dict(rec["texts"]), "final": {lang: bool(rec["final"].get(lang)) for lang in rec["texts"]},
            "stage_head": self.book.head.get(language), "version": versions[-1]["number"],
            "previous": previous, "versions": [dict(v) for v in versions], "short": short,
            "first_open_scene": self.book.first_open(self.primary)}, warnings)

    def _scene_or_fail(self, number) -> tuple[Optional[dict], Optional[dict]]:
        rec = self.book.scene(number) if isinstance(number, int) and not isinstance(number, bool) else None
        return rec, (None if rec else self.fail("unknown_scene", str(number)))

    # --- tools -------------------------------------------------------------------------
    def write_scene_text(self, scene: int, language: Optional[str] = None) -> dict:
        _, error = self._scene_or_fail(scene)
        if error:
            return error
        if self.text_kind == "prose":
            return scene_mod.write_prose(self, scene, language=language)
        return script.write_script(self, scene, language=language)

    def revise_text(self, scene: int, instruction: str) -> dict:
        if not isinstance(instruction, str):
            return self.fail("bad_args", "instruction must be a string")
        return revise.revise_text(self, scene, instruction)

    def shorten_scene(self, scene: int, factor: Optional[float] = None) -> dict:
        return revise.shorten_scene(self, scene, factor)

    def accept_version(self, scene: int, language: str) -> dict:
        rec, error = self._scene_or_fail(scene)
        if error:
            return error
        if not (rec["texts"].get(language) or "").strip():
            return self.fail("no_text", f"scene {scene} has no {language} text to accept")
        warnings: list[str] = []
        if rec["final"].get(language):
            warnings.append(f"already_final: scene {scene} ({language}) was accepted and is unchanged")
        else:
            earlier = self.book.first_open(language)
            rec["final"][language] = True
            if earlier is not None and earlier < scene:
                warnings.append(f"scene {earlier} is still open: accepted anyway")
            self.book.journal.append(f"scene {scene} accepted ({language}): {rec['title']}")
            self.emit_text(scene, language, rec["texts"][language], script.SOURCE, final=True)
            self.book.save()
        return self.ok({"scene": scene, "language": language,
                        "final": {lang: bool(rec["final"].get(lang)) for lang in rec["texts"]},
                        "first_open_scene": self.book.first_open(self.primary)}, warnings)

    def add_script_note(self, scene: int, text: str, source: str, confirmed_by: Optional[str] = None) -> dict:
        if source not in SOURCES:
            return self.fail("bad_args", f"source must be one of {', '.join(SOURCES)}")
        if not isinstance(text, str) or not text.strip():
            return self.fail("bad_args", "text must not be empty")
        rec, error = self._scene_or_fail(scene)
        if error:
            return error
        text, warnings, added = text.strip(), [], True
        if source == "agent_proposal" and not (confirmed_by or "").strip():
            added = False
            if text not in rec["proposals"]:
                rec["proposals"].append(text)
            warnings.append("needs_group_confirmation: held as a proposal until the group confirms it "
                            "(call again with confirmed_by)")
        else:
            rec["notes"]["pending"].append({"text": text, "source": source,
                                            "confirmed_by": (confirmed_by or "").strip() or None})
            if text in rec["proposals"]:
                rec["proposals"].remove(text)
        self.book.save()
        return self.ok({"scene": scene, "added": added, "pending": [n["text"] for n in rec["notes"]["pending"]],
                        "proposals": list(rec["proposals"])}, warnings)

    def write_stage_card(self, discussion_ref: str) -> dict:
        return stage_card.write_stage_card(self, discussion_ref)

    def write_short_story(self, discussion_ref: str, direction: Optional[str] = None) -> dict:
        return short_story.write_short_story(self, discussion_ref, direction)

    def tools(self) -> list[ToolSpec]:
        num = {"type": "integer"}
        return [_fresh_outbox(self, spec) for spec in self._tools(num)]

    def _tools(self, num: dict) -> list[ToolSpec]:
        tools = [
            ToolSpec("write_scene_text", "Write the text of a scene from its confirmed card (one model call); "
                     "stored as a new version, handed to piece-model.",
                     {"type": "object", "properties": {"scene": num, "language": {"type": "string"}},
                      "required": ["scene"]}, self.write_scene_text),
            ToolSpec("revise_text", "Rewrite a scene on the group's instruction; the previous text stays as an "
                     "earlier version and the scene is open again.",
                     {"type": "object", "properties": {"scene": num, "instruction": {"type": "string"}},
                      "required": ["scene", "instruction"]}, self.revise_text),
            ToolSpec("shorten_scene", "Shorten a scene (factor 0.75 = a quarter shorter); same events, same "
                     "order.",
                     {"type": "object", "properties": {"scene": num, "factor": {"type": "number"}},
                      "required": ["scene"]}, self.shorten_scene),
            ToolSpec("accept_version", "Mark a scene's text in one language as final.",
                     {"type": "object", "properties": {"scene": num, "language": {"type": "string"}},
                      "required": ["scene", "language"]}, self.accept_version),
            ToolSpec("add_script_note", "A standing wish for a scene's script. source 'group' is added; an "
                     "'agent_proposal' is held until confirmed_by names who in the group confirmed it.",
                     {"type": "object", "properties": {
                         "scene": num, "text": {"type": "string"},
                         "source": {"type": "string", "enum": list(SOURCES)}, "confirmed_by": {"type": "string"}},
                      "required": ["scene", "text", "source"]}, self.add_script_note),
            ToolSpec("write_stage_card", "Write one short stage card from a spoken discussion (one model "
                     "call); returns the card or nothing.",
                     {"type": "object", "properties": {"discussion_ref": {"type": "string"}},
                      "required": ["discussion_ref"]}, self.write_stage_card),
        ]
        if self.short_story_active:
            tools.append(ToolSpec(
                "write_short_story", "Draft the whole piece as one short story (one model call); its sections "
                "become the scenes' texts. Needs a planned scene sequence for the section count to bind.",
                {"type": "object", "properties": {"discussion_ref": {"type": "string"},
                                                   "direction": {"type": "string"}},
                 "required": ["discussion_ref"]}, self.write_short_story))
        return tools


def _takes_model(fn) -> bool:
    try:
        params = inspect.signature(fn).parameters
    except (TypeError, ValueError):
        return False
    return "model" in params or any(p.kind is inspect.Parameter.VAR_KEYWORD for p in params.values())


def _fresh_outbox(block: "LongFormat", spec: ToolSpec) -> ToolSpec:
    """A call that failed after queuing output (the host then sends no `tool_call`) must not leak
    that output into the next call's hand-out."""
    def run(**args):
        block._outbox.clear()
        return spec.fn(**args)
    return dataclasses.replace(spec, fn=run)
