# CoThinker — InScribe production surface: the FastAPI app
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The group page, the typed-turn chat, the phase bar, choice lists,
downloads and the intent stream of the InScribe production surface
(ADR 0017: a FastAPI app next to the session host).

`create_app(host)` takes the `SessionHost` (one `SessionRuntime` per group)
and returns the app; tests inject a host built on temporary directories.
Every group route is `/g/{token}/...` with the group's link token; an
unknown token is 404 on every one of them.

The audio routes (`audio`, `calibration`, `buffer`) connect the group's
browser audio to the in-process STT session `audio.AudioHub` keeps per
group (recognised finals reach `SessionHost.feed_final`); see `audio.py`.
The need list (`bedarf`) of the previous application is not served, and
the field-edit POST is not ported. The page offers the listen and interview
buttons per phase (`listen_offer.py`); `chat/interview` acts `start_interview` /
`end_interview` on the interview-round block, whose recording state
`chat/state` reports as `interviewmodus`. `GET /g/{token}/guide` is the
interview guide page; it reads the guide file the interview-questions block
writes.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import time
from dataclasses import asdict
from pathlib import Path
from typing import Callable

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.responses import (FileResponse, HTMLResponse, JSONResponse,
                               PlainTextResponse, StreamingResponse)

from shared.session_runtime import ARTEFACT_NAME, PHASE_BAR
from shared.surface import UserAction

from . import guide as guide_views
from . import limits, page, phase_complete, progress, workbench
from .audio import AudioHub
from .dashboard import _font
from .extensions import Extension, ExtensionSet, load_extensions
from .group_view import GroupView
from .listen_offer import ListenOffer, previous_application
from .session_host import Group, SessionHost

PERSON = "person"
_PERSON = re.compile(r"^[A-Za-z0-9_-]{1,32}$")
_LIST_ID = re.compile(r"^[A-Za-z0-9:_.-]{1,80}$")
_SELECTION_VALUES = ("ja", "nein", "schaerfen", "")
# card button -> (action kind, name the group's blocks see)
_CARD_ACTIONS = {
    "ja": ("accept", "yes"), "aendern": ("edit", "change"),
    "bauen": ("choose", "build"), "klaeren": ("choose", "clarify"),
    "ueberspringen": ("choose", "skip"),
}


class Refusal(Exception):
    """A refused request: plain text body, as the page script expects."""

    def __init__(self, status: int, text: str) -> None:
        super().__init__(text)
        self.status, self.text = status, text


# The page's static scripts call the previous application's path segments, and
# they are kept byte-identical (static/SOURCES.toml). The canonical path of an
# endpoint is the English one; the second path of a pair exists only because
# those scripts use it. Each handler is registered once and bound under both.
# (method, canonical path under /g/{token}/, path the static scripts use or None, handler)
ROUTES: tuple[tuple[str, str, str | None, str], ...] = (
    ("POST", "chat/send", "chat/senden", "send"),
    ("POST", "chat/phase", None, "phase"),
    ("POST", "chat/button", "chat/knopf", "button"),
    ("POST", "chat/interview", None, "interview"),
    ("POST", "chat/selection", "chat/auswahl", "selection"),
    ("POST", "chat/selection-done", "chat/auswahl_fertig", "selection_done"),
    ("POST", "chat/card", "chat/karte", "card"),
    ("POST", "chat/start", None, "start"),
    ("POST", "chat/edit", None, "edit"),
    ("POST", "chat/audio", None, "audio"),
    ("POST", "chat/calibration", "chat/kalibrierung", "calibration"),
    ("POST", "chat/buffer", "chat/puffer", "buffer"),
    ("GET", "chat/state", "chat/zustand", "state"),
    ("GET", "chat/stream", None, "stream"),
    ("GET", "files/{artefact}", "chat/datei/{artefact}", "files"),
)


def create_app(host: SessionHost, *, template_dir: Path | str | None = None,
               extensions: ExtensionSet | None = None,
               limiter: limits.RateLimiter | None = None,
               audio_hub: AudioHub | None = None,
               listen_offer: Callable[[int], ListenOffer] = previous_application,
               clock: Callable[[], float] = time.time,
               stream_idle_s: float = 20.0, stream_tick_s: float = 0.15,
               stream_max_s: float = 300.0, keepalive_s: float = 15.0) -> FastAPI:
    """`extensions` default to those of the host's template directory.
    The stream of a request ends after `stream_idle_s` without a new intent
    update (a client reconnects), at the latest after `stream_max_s`, and as
    soon as the client is gone; `stream_tick_s` is its polling interval.
    `audio_hub` defaults to one reading its Speechmatics key from
    `SPEECHMATICS_API_KEY`; a test passes its own, built with an
    `engine_factory`, so it never needs a real key. `listen_offer` says per
    phase number which listen controls the page shows (`listen_offer.py`)."""
    if extensions is None:
        extensions = load_extensions(template_dir if template_dir is not None
                                     else host.template_path.parent)
    limiter = limiter or limits.RateLimiter()
    audio_hub = audio_hub or AudioHub(host, api_key=os.environ.get("SPEECHMATICS_API_KEY"),
                                      clock=clock)
    app = FastAPI(title="InScribe production surface", docs_url=None, redoc_url=None)
    app.include_router(host.router())
    views: dict[str, GroupView] = {}

    def view_of(group: Group) -> GroupView:
        view = views.get(group.group_id)
        if view is None:
            view = views.setdefault(group.group_id, GroupView(group.runtime, extensions))
        return view

    def texts_of(group: Group) -> dict:
        return page.page_text(group.language)

    # -- errors ------------------------------------------------------------------
    @app.exception_handler(Refusal)
    def _refusal(_request: Request, exc: Refusal):
        return PlainTextResponse(exc.text, status_code=exc.status)

    @app.exception_handler(HTTPException)
    def _http_error(_request: Request, exc: HTTPException):
        headers = dict(exc.headers or {})
        if exc.status_code == 429:
            return PlainTextResponse(page.page_text(None)["chat"]["too_fast"],
                                     status_code=429, headers=headers)
        return JSONResponse({"detail": exc.detail}, status_code=exc.status_code, headers=headers)

    # -- dependencies: token, rate limit, body ---------------------------------------
    def group_of(token: str) -> Group:
        group = host.group_for_token(token)
        if group is None:
            raise HTTPException(status_code=404, detail="not found")
        return group

    def guard(bucket: str):
        def dependency(token: str) -> Group:
            group = group_of(token)
            limits.enforce(limiter, bucket, group.group_id)
            return group
        return dependency

    async def json_body(request: Request) -> dict:
        declared = request.headers.get("content-length")
        if declared and declared.isdigit() and int(declared) > limits.MAX_POST_BYTES:
            raise Refusal(413, "request too large")
        raw = await request.body()
        if len(raw) > limits.MAX_POST_BYTES:
            raise Refusal(413, "request too large")
        try:
            data = json.loads(raw.decode("utf-8")) if raw else {}
        except (UnicodeDecodeError, ValueError):
            data = None
        if not isinstance(data, dict):
            raise Refusal(400, page.page_text(None)["chat"]["error_request"])
        return data

    async def raw_audio(request: Request) -> bytes:
        declared = request.headers.get("content-length")
        if declared and declared.isdigit() and int(declared) > limits.MAX_AUDIO_BYTES:
            raise Refusal(413, "request too large")
        raw = await request.body()
        if len(raw) > limits.MAX_AUDIO_BYTES:
            raise Refusal(413, "request too large")
        if not raw:
            raise Refusal(400, page.page_text(None)["chat"]["error_request"])
        return raw

    def person_of(data: dict) -> str:
        person = data.get("person")
        return person if isinstance(person, str) and _PERSON.match(person) else PERSON

    def act(group: Group, intent_id: str, kind: str, person: str, payload: dict) -> None:
        group.runtime.act(UserAction(intent_id=intent_id, kind=kind, person=person,
                                     payload=payload, at=clock()))

    def int_field(data: dict, name: str) -> int | None:
        value = data.get(name)
        return value if isinstance(value, int) and not isinstance(value, bool) else None

    def accepted(payload: dict) -> JSONResponse:
        return JSONResponse(payload, status_code=202)

    # -- the pages -----------------------------------------------------------------
    def chat_view(group: Group, view: GroupView) -> page.ChatView:
        state = view.state()
        runtime = group.runtime
        ids = [p.id for p in runtime.cfg.template.phases]
        number = ids.index(runtime.phases.current().id) + 1
        return page.ChatView(title=group.group_id, messages=view.messages,
                             last=state["letzte"], change=state["aenderung"],
                             phase_number=number)

    def cothinker_html(group: Group, view: GroupView) -> str:
        view.sync()
        text = texts_of(group)
        artefact_dir = Path(group.runtime.cfg.session_dir) / "artefacts"
        cards, lists, statuses, files, fragments = [], [], [], [], []
        used_extensions: dict[str, Extension] = {}
        for intent in view.visible_intents():
            claimed = extensions.claiming(intent)
            if claimed is not None:
                fragments.append(claimed.render(intent))
                used_extensions.setdefault(claimed.id, claimed)
            elif intent.id == PHASE_BAR:
                continue
            elif intent.kind == "status":
                statuses.append(intent)
            elif intent.kind == "artefact":
                files.extend(n for n in page.artefact_links(
                    intent, lambda n: (artefact_dir / n).is_file()) if n not in files)
            elif page.is_cothinker(intent) and intent.kind == "prompt":
                cards.append(intent)
            elif page.is_cothinker(intent) and intent.kind == "choice_list":
                lists.append(intent)
        asset_tags = "".join(page.extension_asset_tags(e.id, e.asset_names)
                             for e in used_extensions.values())
        runtime = group.runtime
        current = next(p for p in runtime.cfg.template.phases if p.id == runtime.phases.current().id)
        overview = (page.questions_overview_html(progress.questions_by_term(view.visible_intents()),
                                                 text["cothinker"])
                    if progress.QUESTIONS_BLOCK in current.blocks else "")
        return page.cothinker_panel(cards, lists, statuses, files, fragments, asset_tags,
                                    text["cothinker"], text["cothinker_state"], overview=overview)

    def workbench_body(group: Group, view: GroupView) -> str:
        view.sync()
        runtime = group.runtime
        artefact_dir = Path(runtime.cfg.session_dir) / "artefacts"
        return workbench.workbench_html(
            group.group_id, runtime.cfg.template.phases, runtime.phases.current().id,
            group.language, view.visible_intents(), lambda n: (artefact_dir / n).is_file(),
            guide=progress.guide_of(runtime.cfg.session_dir, group.language))

    def script_body(group: Group, view: GroupView) -> str:
        view.sync()
        artefact_dir = Path(group.runtime.cfg.session_dir) / "artefacts"
        # the piece's live scenes (id, title, text per language), as its own block answers a query;
        # empty when piece-model is not an active block of the phase
        answers = group.runtime.collect("block_output", {"scene_cards_query": {}}, "piece-model")
        scenes = next((a["scene_rows"] for a in answers if "scene_rows" in a), [])
        return workbench.script_html(group.group_id, group.language,
                                     view.visible_intents(), artefact_dir, scenes)

    def phase_entries(group: Group) -> list[page.PhaseEntry]:
        runtime = group.runtime
        return page.phase_entries(runtime.cfg.template.phases,
                                  runtime.phases.current().id, group.language)

    def html_response(body: str) -> HTMLResponse:
        return HTMLResponse(body, headers={"Cache-Control": "no-store"})

    group_pages = APIRouter(prefix="/g/{token}")

    @group_pages.get("/", response_class=HTMLResponse)
    def group_page(group: Group = Depends(group_of)):
        view = view_of(group)
        return html_response(page.group_page(
            group.group_id, group.language, phase_entries(group), chat_view(group, view),
            cothinker_html(group, view), workbench_html=workbench_body(group, view),
            script_html=script_body(group, view)))

    @group_pages.get("/chat", response_class=HTMLResponse)
    def chat_page(group: Group = Depends(group_of)):
        view = view_of(group)
        return html_response(page.chat_page(group.group_id, group.language,
                                            chat_view(group, view)))

    @group_pages.get("/guide", response_class=HTMLResponse)
    def guide_page(group: Group = Depends(group_of)):
        """The interview guide, large and printable (issue #358). No static
        script calls it, so it sits outside ROUTES and has no second path."""
        guide = progress.guide_of(group.runtime.cfg.session_dir, group.language)
        return html_response(guide_views.page_html(group.group_id, guide, group.language))

    @group_pages.get("/parts/{name}", response_class=HTMLResponse)
    def part(name: str, group: Group = Depends(group_of)):
        """The fragments the page script re-fetches: the phase bar, the
        co-thinker view, the Workbench and the Script tab. The names are dictated by the static scripts, so
        they have no English twin and sit outside ROUTES."""
        if name == "roadmap":
            return html_response(page.stepper_html(phase_entries(group),
                                                   texts_of(group)["page"]))
        if name == "buehne":
            return html_response(cothinker_html(group, view_of(group)))
        if name == "stand":
            return html_response(workbench_body(group, view_of(group)))
        if name == "textbuch":
            return html_response(script_body(group, view_of(group)))
        raise HTTPException(status_code=404, detail="not found")

    @group_pages.get("/extensions/{ext_id}/{filename}")
    def extension_asset(ext_id: str, filename: str, _group: Group = Depends(group_of)):
        """`<id>.css`/`<id>.js` of a loaded extension (`extensions.py`'s
        `Extension.asset_names`), referenced by `page.extension_asset_tags`.
        Only a name the extension actually ships is ever served."""
        extension = extensions.get(ext_id)
        if extension is None or filename not in extension.asset_names:
            raise HTTPException(status_code=404, detail="not found")
        target = (extension.path / filename).resolve()
        if target.parent != extension.path.resolve() or not target.is_file():
            raise HTTPException(status_code=404, detail="not found")
        media = ("text/css; charset=utf-8" if filename.endswith(".css")
                 else "application/javascript; charset=utf-8")
        return FileResponse(target, media_type=media, headers={"Cache-Control": "no-store"})

    # -- the handlers (each registered once, see ROUTES) --------------------------------
    def send(group: Group = Depends(guard(limits.BUCKET_MESSAGE)), data: dict = Depends(json_body)):
        text = str(data.get("text") or "").strip()
        chat = texts_of(group)["chat"]
        if not text:
            raise Refusal(400, chat["error_empty"])
        if len(text) > limits.MAX_TEXT_CHARS:
            raise Refusal(400, chat["error_long"])
        message_id = view_of(group).add_group_message(text)
        act(group, "chat:message", "message", person_of(data), {"text": text})
        return accepted({"message_id": message_id})

    def phase(group: Group = Depends(guard(limits.BUCKET_MESSAGE)), data: dict = Depends(json_body)):
        phases = group.runtime.cfg.template.phases
        page_text = texts_of(group)["page"]
        if not (data.get("confirmed") or data.get("bestaetigt")):
            raise Refusal(400, page_text["unconfirmed_phase"])
        if data.get("back") is True:
            payload: dict = {"back": True}
        else:
            number = int_field(data, "number") or int_field(data, "nummer")
            named = data.get("phase")
            if isinstance(named, str) and any(p.id == named for p in phases):
                target = named
            elif number is not None and 1 <= number <= len(phases):
                target = phases[number - 1].id
            else:
                raise Refusal(400, page_text["invalid_phase"])
            payload = {"to": target}
        change_phase(group, payload, person_of(data))
        return JSONResponse({"ok": True, "phase": group.runtime.phases.current().id})

    def change_phase(group: Group, payload: dict, person: str, announce=None) -> None:
        """A tap on any phase moves there, forward or back; the engine records
        the move with this person as the cause. `announce(number)` is told the
        new phase number when the phase really changed, before its intro."""
        phases = group.runtime.cfg.template.phases
        view = view_of(group)
        before = group.runtime.phases.current().id
        # An interview still open is closed while interview-round and condense are
        # still active, so it is written up and does not stay open in later phases.
        current = next(p for p in phases if p.id == before)
        if progress.RECORDING_BLOCK in current.blocks and progress.is_recording(view.visible_intents()):
            act(group, interview_actions[False], "tap", person, {})
        view.sync()              # the intro of the phase being left, if nobody has read it yet
        act(group, PHASE_BAR, "tap", person, payload)
        if announce is not None and group.runtime.phases.current().id != before:
            announce([p.id for p in phases].index(group.runtime.phases.current().id) + 1)
        view.sync()              # the intro of the entered phase, even if nobody polls in between

    def button(group: Group = Depends(guard(limits.BUCKET_MESSAGE)), data: dict = Depends(json_body)):
        view = view_of(group)
        message_id = int_field(data, "message_id")
        message = view.message(message_id) if message_id else None
        chosen = data.get("data")
        allowed = [value for _label, value in (message or {}).get("knoepfe") or []]
        if not message or not isinstance(chosen, str) or chosen not in allowed:
            raise Refusal(400, texts_of(group)["chat"]["error_button"])
        if message.get("shortcut") is not None:
            return phase_shortcut(group, view, message_id, chosen, person_of(data))
        act(group, message["intent_id"], "choose", person_of(data), {"value": chosen})
        return accepted({"post_id": message_id})

    def phase_shortcut(group: Group, view: GroupView, message_id: int, chosen: str, person: str):
        """The two buttons under a phase-complete message (issue #397): "Continue
        to phase N" moves the group there, as a tap on the phase bar does, and says
        where it is now; "Change something first" keeps the phase and answers."""
        taken = view.take_shortcut(message_id, chosen)
        if taken is None:
            raise Refusal(400, texts_of(group)["chat"]["error_button"])
        kind, stage = taken
        if kind == phase_complete.CONTINUE and stage == phase_complete.FINAL_CHECK_STAGE:
            view.ask_final(stage)             # "Is this final?" first; nothing moves yet
        elif kind in (phase_complete.CONTINUE, phase_complete.CONFIRM):
            target = group.runtime.cfg.template.phases[stage - 1].id
            change_phase(group, {"to": target}, person, announce=view.say_phase_moved)
        elif kind == phase_complete.REVISE:
            view.decline_offer(stage, "final_change_ask")
        else:
            view.decline_offer(stage)
        return accepted({"post_id": message_id})

    _LANGUAGE = re.compile(r"^[a-z]{2,3}$")

    def edit(group: Group = Depends(guard(limits.BUCKET_MESSAGE)), data: dict = Depends(json_body)):
        """The script view's edit form: a scene text of one language, word for word. The piece
        block stores it as a group-manual version (or answers with a conflict note)."""
        scene, language, text = int_field(data, "scene"), data.get("language"), data.get("text")
        finalize = data.get("finalize") is True          # the Finalise button sends no text
        if (scene is None or not isinstance(language, str) or not _LANGUAGE.match(language)
                or not (finalize or isinstance(text, str))):
            raise Refusal(400, texts_of(group)["chat"]["error_request"])
        if not finalize and len(text) > limits.MAX_EDIT_CHARS:
            raise Refusal(400, texts_of(group)["chat"]["error_long"])
        action = UserAction(intent_id=f"edit:{scene}:{language}", kind="edit", person=person_of(data),
                            payload=({"scene": scene, "language": language, "finalize": True} if finalize
                                 else {"scene": scene, "language": language, "text": text}), at=clock())
        # dispatch is synchronous: the piece's answer is back before this returns
        answers = group.runtime.collect("action", asdict(action), "piece-model")
        shown = {"scene": scene, "language": language}
        if any("scene_cards" in a for a in answers):
            return JSONResponse({**shown, "stored": True})
        refused = next((a["text_refused"] for a in answers if "text_refused" in a), None)
        return JSONResponse({**shown, "stored": False, "error": (refused or {}).get("error", "dropped"),
                             "note": (refused or {}).get("note", "")}, status_code=409)

    #: chat/interview on/off -> the action the interview-round block (mode recording) takes
    interview_actions = {True: "start_interview", False: "end_interview"}

    def interview(group: Group = Depends(guard(limits.BUCKET_MESSAGE)), data: dict = Depends(json_body)):
        on = data.get("an", data.get("on"))
        if not isinstance(on, bool):
            raise Refusal(400, texts_of(group)["chat"]["error_request"])
        act(group, interview_actions[on], "tap", person_of(data), {})
        return accepted({"ok": True})

    def audio(group: Group = Depends(guard(limits.BUCKET_UPLOAD)), pcm: bytes = Depends(raw_audio)):
        return accepted(audio_hub.handle_audio(group, pcm))

    def calibration(group: Group = Depends(guard(limits.BUCKET_MESSAGE)), data: dict = Depends(json_body)):
        try:
            result = audio_hub.handle_calibration(group, data)
        except ValueError:
            raise Refusal(400, texts_of(group)["chat"]["error_request"])
        return JSONResponse(result)

    def buffer(group: Group = Depends(guard(limits.BUCKET_MESSAGE)), data: dict = Depends(json_body)):
        return accepted(audio_hub.handle_buffer_report(group, data))

    def selection(group: Group = Depends(guard(limits.BUCKET_SELECTION)), data: dict = Depends(json_body)):
        listing, number, value = data.get("liste", data.get("list")), int_field(data, "nummer"), data.get("wert", data.get("value"))
        invalid = texts_of(group)["page"]["invalid_selection"]
        if (not isinstance(listing, str) or not _LIST_ID.match(listing) or number is None
                or number < 1 or not isinstance(value, str) or value not in _SELECTION_VALUES):
            raise Refusal(400, invalid)
        intent = view_of(group).intent(listing)
        if (intent is None or intent.kind != "choice_list" or not page.is_cothinker(intent)
                or number > len(page.options_of(intent.payload))):
            raise Refusal(400, invalid)
        act(group, listing, "choose", person_of(data), {"number": number, "value": value})
        return JSONResponse({"ok": True})

    def selection_done(group: Group = Depends(guard(limits.BUCKET_MESSAGE)), data: dict = Depends(json_body)):
        listing = data.get("liste", data.get("list"))
        invalid = texts_of(group)["page"]["invalid_selection"]
        intent = (view_of(group).intent(listing)
                  if isinstance(listing, str) and _LIST_ID.match(listing) else None)
        if intent is None or intent.kind != "choice_list" or not page.is_cothinker(intent):
            raise Refusal(400, invalid)
        act(group, listing, "accept", person_of(data), {"done": True})
        return accepted({"ok": True})

    def card(group: Group = Depends(guard(limits.BUCKET_MESSAGE)), data: dict = Depends(json_body)):
        mapped = _CARD_ACTIONS.get(data.get("aktion", data.get("action")))
        number = int_field(data, "nummer") or int_field(data, "number")
        if mapped is None or number is None or number < 1:
            raise Refusal(400, texts_of(group)["page"]["invalid_selection"])
        kind, name = mapped
        act(group, f"card:{number}", kind, person_of(data), {"action": name, "number": number})
        return accepted({"ok": True})

    def start(group: Group = Depends(guard(limits.BUCKET_START)), data: dict = Depends(json_body)):
        """The first page load of a group: the session itself is started with
        the group (`SessionHost.start_group`); this only tells the blocks once
        that a page is open, so one can greet. Later calls do nothing."""
        view = view_of(group)
        first = view.claim_start()
        if first:
            act(group, "session:start", "tap", PERSON, {})
        return accepted({"started": first})

    def state(request: Request, group: Group = Depends(group_of)):
        view = view_of(group)
        answer = view.state(_count(request, "nach"), _count(request, "seit"))
        number = [p.id for p in group.runtime.cfg.template.phases].index(
            group.runtime.phases.current().id) + 1
        offer = listen_offer(number)
        answer.update(
            phase=number,
            platzhalter=page_placeholder(group),
            segment_ms=page.SEGMENT_MS, nonce="",
            interviewmodus=progress.is_recording(view_of(group).visible_intents()), tippt=False,
            interview_knopf=offer.interview, diskussion_knopf=offer.discussion,
            mithoeren_ziel=offer.target,
            antworten={}, antworten_bezug={})
        return JSONResponse(answer, headers={"Cache-Control": "no-store"})

    def page_placeholder(group: Group) -> str:
        chat = texts_of(group)["chat"]
        index = [p.id for p in group.runtime.cfg.template.phases].index(
            group.runtime.phases.current().id) + 1
        return chat["input_setting"] if index == 4 else chat["input"]

    def stream(request: Request, group: Group = Depends(group_of)):
        view = view_of(group)
        header = request.headers.get("last-event-id", "")
        if header.isdigit():
            last = int(header)                          # standard: after this id
        else:
            last = max(_count(request, "nach") - 1, 0)  # the script's `nach`: from this id

        async def events():
            nonlocal last
            started = idle_since = last_sent = time.monotonic()
            while True:
                fresh = view.events_from(last)
                for event in fresh:
                    last = event["id"]
                    yield f"id: {event['id']}\ndata: {json.dumps(event, ensure_ascii=False, default=str)}\n\n"
                now = time.monotonic()
                if fresh:
                    idle_since = last_sent = now
                if (now - idle_since >= stream_idle_s or now - started >= stream_max_s
                        or await request.is_disconnected()):
                    return
                if now - last_sent >= keepalive_s:
                    last_sent = now
                    yield ": ping\n\n"
                await asyncio.sleep(stream_tick_s)

        return StreamingResponse(
            events(), media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    def files(artefact: str, group: Group = Depends(group_of)):
        directory = (Path(group.runtime.cfg.session_dir) / "artefacts").resolve()
        # Only plain artefact names: no path parts, no hidden or temporary files.
        if not ARTEFACT_NAME.match(artefact) or artefact.startswith("."):
            raise HTTPException(status_code=404, detail="not found")
        target = (directory / artefact).resolve()
        if target.parent != directory or not target.is_file():
            raise HTTPException(status_code=404, detail="not found")
        media = "text/markdown; charset=utf-8" if artefact.endswith(".md") else "application/octet-stream"
        return FileResponse(target, media_type=media, filename=artefact)

    handlers = {"send": send, "phase": phase, "button": button, "interview": interview,
                "audio": audio, "calibration": calibration, "buffer": buffer,
                "selection": selection, "selection_done": selection_done, "card": card,
                "start": start, "edit": edit, "state": state, "stream": stream, "files": files}
    for method, canonical, static_script_path, name in ROUTES:
        for path, shown in ((canonical, True), (static_script_path, False)):
            if path is not None:
                group_pages.add_api_route("/" + path, handlers[name], methods=[method],
                                          include_in_schema=shown)
    # The display face (ADR 0036): the pages name `fonts/<flat-name>.woff2`,
    # which resolves next to the page. The shared files are not secret.
    @group_pages.get("/fonts/{name}")
    def font(name: str):
        return _font(name)

    app.include_router(group_pages)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    return app


def _count(request: Request, name: str) -> int:
    """A non-negative integer query parameter (ASCII digits, at most 18);
    anything else counts as 0, so a typo in the address bar is no error."""
    raw = request.query_params.get(name, "")
    return int(raw) if raw.isascii() and raw.isdigit() and len(raw) <= 18 else 0
