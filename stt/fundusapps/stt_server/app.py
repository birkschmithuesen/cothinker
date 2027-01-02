# import torch
import sys
import json
import queue
import contextlib
import functools
import logging
import os
from http import HTTPStatus
from pathlib import Path

import anyio.to_thread
from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse, Response, StreamingResponse
from fastapi.templating import Jinja2Templates
from starlette.exceptions import HTTPException

from fundusapps.stt_server.args import args, config
from fundusapps.stt_server.botland_callbacks import send_message_to_botland


# Flask served each request on its own thread, so a handler that blocks (the
# recognizer's pause() joins threads, the settings file is written under a
# lock) never held up another request, and every open /events tab held one
# thread for as long as it stayed open. The handlers below are plain blocking
# functions run on AnyIO's worker threads, which are capped (40 by default);
# lift the cap so a handful of operator tabs cannot starve the other routes.
_WORKER_THREADS = 256


@contextlib.asynccontextmanager
async def _lifespan(_app):
    anyio.to_thread.current_default_thread_limiter().total_tokens = _WORKER_THREADS
    yield


# No /docs, /redoc or /openapi.json (the server never had them), and no
# redirect from "/status/" to "/status" (it never had that either: it is a 404).
app = FastAPI(
    title="STT server", lifespan=_lifespan, redirect_slashes=False,
    docs_url=None, redoc_url=None, openapi_url=None,
)
setattr(app, 'sst_server', None)
# settings.RuntimeSettings, gesetzt von __main__. None heisst: dieser Prozess
# speichert nicht (Tests, Einbindung als Bibliothek) — dann meldet jede
# Aenderung ehrlich `persisted: false`, statt zu behaupten, sie ueberlebe.
setattr(app, 'settings_store', None)

_templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))


# --- HTTP plumbing: the wire format the Flask server had -----------------------

class _JsonResponse(Response):
    """What Flask's jsonify() sent: compact, keys sorted, ASCII, one trailing
    newline, Content-Type `application/json`."""

    media_type = "application/json"

    def render(self, content) -> bytes:
        return (json.dumps(content, sort_keys=True, separators=(",", ":"),
                           default=_json_default) + "\n").encode("utf-8")


def _json_default(value):
    import dataclasses
    import decimal
    import uuid
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return dataclasses.asdict(value)
    if isinstance(value, (decimal.Decimal, uuid.UUID)):
        return str(value)
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def jsonify(content, status=200):
    return _JsonResponse(content, status_code=status)


_ERROR_TEXT = {
    400: "The browser (or proxy) sent a request that this server could not understand.",
    404: "The requested URL was not found on the server. If you entered the URL "
         "manually please check your spelling and try again.",
    405: "The method is not allowed for the requested URL.",
    415: "Did not attempt to load JSON data because the request Content-Type "
         "was not 'application/json'.",
    500: "The server encountered an internal error and was unable to complete "
         "your request. Either the server is overloaded or there is an error "
         "in the application.",
}


def _error_page(status: int, description: str | None = None, headers=None) -> HTMLResponse:
    """The small HTML page Flask answered errors with, so a client that only
    looks at the status code or reads the text sees what it always saw."""
    phrase = HTTPStatus(status).phrase
    if not description or description == phrase:
        description = _ERROR_TEXT.get(status, phrase)
    body = (f"<!doctype html>\n<html lang=en>\n<title>{status} {phrase}</title>\n"
            f"<h1>{phrase}</h1>\n<p>{description}</p>\n")
    return HTMLResponse(body, status_code=status, headers=headers)


@app.exception_handler(HTTPException)
async def _http_error(_request: Request, exc: HTTPException):
    return _error_page(exc.status_code, str(exc.detail), exc.headers)


@app.exception_handler(Exception)
async def _unhandled_error(_request: Request, exc: Exception):
    logging.exception("Unhandled error in a request handler", exc_info=exc)
    return _error_page(500)


def _is_json_mimetype(request: Request) -> bool:
    mimetype = request.headers.get("content-type", "").split(";")[0].strip().lower()
    return mimetype == "application/json" or (
        mimetype.startswith("application/") and mimetype.endswith("+json"))


async def _get_json(request: Request, silent: bool = False):
    """Flask's request.get_json(): 415 for a body that is not declared as JSON,
    400 for one that does not parse. With silent=True both yield None."""
    if not _is_json_mimetype(request):
        if silent:
            return None
        raise HTTPException(415)
    try:
        return json.loads(await request.body())
    except ValueError as e:
        if silent:
            return None
        raise HTTPException(400, f"Failed to decode JSON object: {e}")


def _endpoint(path: str, methods: list[str], body: str | None = None,
              with_request: bool = False):
    """Register a blocking handler the way Flask ran it: on a worker thread,
    so it can block without stalling the event loop or other requests.

    body: None  - the request body is not read;
          'json' - parsed like request.get_json() (an error answers 400/415);
          'silent' - parsed like `request.get_json(silent=True) or {}`.
    with_request: the handler also receives the Request.
    GET routes also answer HEAD, like Flask's."""
    if "GET" in methods:
        methods = methods + ["HEAD"]

    def register(fn):
        async def endpoint(request: Request):
            call_args = (request,) if with_request else ()
            if body == "json":
                call_args += (await _get_json(request),)
            elif body == "silent":
                call_args += ((await _get_json(request, silent=True)) or {},)
            response = await run_in_threadpool(fn, *call_args)
            if request.method == "HEAD":
                response.body = b""
            return response

        endpoint.__name__ = fn.__name__
        app.add_api_route(path, endpoint, methods=methods, include_in_schema=False)
        return fn

    return register


def _persist(**values):
    """Die gerade angewandte Aenderung in die Einstellungsdatei schreiben.

    Reihenfolge ist Absicht: erst validieren, dann anwenden, dann schreiben.
    Ein Schreibfehler macht die Laufzeitaenderung NICHT rueckgaengig — eine
    nicht beschreibbare Platte darf die Vorstellung nicht anhalten. Er wird
    laut geloggt und als `persisted: false` gemeldet, damit der Operator es
    neben dem Regler sieht.
    """
    store = getattr(app, 'settings_store', None)
    if store is None:
        return False, 'keine Einstellungsdatei konfiguriert'
    return store.update(**values)



@_endpoint('/status', ['GET'])
def get_status():
    return jsonify({
        'status': app.sst_server.status if app.sst_server else 'not initialized',
        'audio_logging_enabled': app.sst_server.enable_audio_logging if app.sst_server else False,

    })

@_endpoint('/listen', ['POST'], body='json')
def listen(data):
    sid = data.get('session') if data else None
    users = data.get('users') if data else None

    if sid:
        logging.info(f"Session ID: {sid}")
        if users:
            logging.info(f"Users: {users}")
        else:
            logging.warning("No users provided in /listen request. Using default user display name.")
    else:
        logging.warning("No session ID provided in /listen request. Using default callback without session.")

    def _user_name(i):
        if users:
            try:
                return users[i]
            except IndexError:
                pass
        return f"User {i}"

    # turn_id -> cumulative text already POSTed for that turn. Whisper-
    # streaming partials are GROWING prefixes ("Das ist ein" → "Das ist ein
    # Test" → …). To avoid sending the same words twice, we POST only the
    # NEW tail (the suffix beyond what was already POSTed). The botserver
    # concatenates messages in order — the result must read as one clean
    # sentence with no duplications.
    posted_so_far: dict[str, str] = {}

    def _suffix(text: str, turn_id: str) -> str:
        prev = posted_so_far.get(turn_id, "")
        if prev and text.startswith(prev):
            return text[len(prev):].lstrip()
        if prev:
            # Defensive: LocalAgreement-2 should guarantee monotonic prefix
            # growth. If we ever see a non-extending update, log and post
            # the full text so nothing is silently dropped.
            logging.warning(
                f"[partial] turn={turn_id} text is not an extension of "
                f"already-posted prefix; posting full text. "
                f"prev={prev!r} new={text!r}"
            )
        return text

    def _record_cb(i, text, turn_id):
        # Final: send only the tail beyond what partials already covered.
        suffix = _suffix(text, turn_id) if text else ""
        posted_so_far.pop(turn_id, None)  # turn done — clean up
        if not suffix:
            return
        send_message_to_botland(
            [{"role": "user", "user_display_name": _user_name(i), "content": suffix}],
            sid=sid,
            turn_id=turn_id,
        )

    def _partial_cb(i, text, turn_id, partial_seq):
        if not text:
            return
        suffix = _suffix(text, turn_id)
        if len(suffix.split()) < 3:
            return  # gate on ≥3 NEW words so we don't spam per-word commits
        posted_so_far[turn_id] = text
        send_message_to_botland(
            [{"role": "user", "user_display_name": _user_name(i), "content": suffix}],
            sid=sid,
            turn_id=turn_id,
        )

    app.sst_server.set_external_record_callback(_record_cb)
    app.sst_server.set_external_partial_callback(_partial_cb)

    return jsonify({'status': 'listening started'})

@_endpoint('/pause', ['POST'])
def pause():
    app.sst_server.pause()
    return jsonify({'status': 'listening paused'})

@_endpoint('/resume', ['POST'])
def resume():
    app.sst_server.resume()
    return jsonify({'status': 'listening resumed'})

@_endpoint('/levels', ['GET'])
def levels():
    """Input level per capture source, polled by the operator page.

    Levels keep updating while the server is paused — pause only mutes the
    recognizer threads, the stream stays open — which is exactly when the
    operator wants to check whether the microphone delivers anything.
    """
    if app.sst_server is None:
        return jsonify({'error': 'not initialized'}, 503)
    return jsonify({
        'status': app.sst_server.status,
        'sources': app.sst_server.describe_sources(),
        # The threshold the VAD actually compares against — RMS, same 0..1
        # scale as each source's `level_rms` (NOT as `level`, which is peak).
        # The operator page reads it back from here after every change rather
        # than trusting its own slider: the server is the truth.
        'vad_energy_threshold': app.sst_server.vad_energy_threshold,
        # Second, independent threshold: microphone switched on vs. off. Also
        # RMS, also 0..1, so the operator page can draw it into the same bar in
        # a different colour. {"enabled": false} when the gate is not running.
        'mic_gate': app.sst_server.describe_mic_gate(),
    })


@_endpoint('/vad_threshold', ['POST'], body='silent')
def set_vad_threshold(data):
    """Move the VAD's speech/silence threshold at runtime. Body: {"value": 0.012}.

    Takes effect on the running chunkers immediately, is remembered on the
    server (so a recognizer rebuilt later keeps it) and is written to the
    settings file (so a restart keeps it). `persisted` says whether the last
    part worked; `persist_error` carries the reason when it did not.
    """
    if app.sst_server is None:
        return jsonify({'error': 'not initialized'}, 503)
    if 'value' not in data:
        return jsonify({'status': 'error', 'error': 'no value given'}, 400)
    try:
        value = app.sst_server.set_vad_energy_threshold(data['value'])
    except ValueError as e:
        return jsonify({'status': 'error', 'error': str(e)}, 400)
    persisted, reason = _persist(vad_energy_threshold=value)
    body = {'status': 'ok', 'vad_energy_threshold': value, 'persisted': persisted}
    if not persisted:
        body['persist_error'] = reason
    return jsonify(body)


@_endpoint('/mic_gate', ['POST'], body='silent')
def set_mic_gate(data):
    """Retune the microphone-switch gate. Body: any of
    {"value": 0.002, "debounce_ms": 1500, "release_ratio": 0.5}.

    Separate from /vad_threshold on purpose: the VAD separates speech from
    pauses, this separates a switched-on microphone from a switched-off one.
    A rejected field changes nothing at all — the gate is never left half
    adjusted.
    """
    if app.sst_server is None:
        return jsonify({'error': 'not initialized'}, 503)
    try:
        gate = app.sst_server.configure_mic_gate(
            value=data.get('value'),
            debounce_ms=data.get('debounce_ms'),
            release_ratio=data.get('release_ratio'),
        )
    except ValueError as e:
        return jsonify({'status': 'error', 'error': str(e)}, 400)
    # Alle drei Werte, nicht nur der geaenderte: nach einem erfolgreichen Aufruf
    # sind alle drei gueltig, und die Datei beschreibt dann das ganze Gate statt
    # eines Ausschnitts davon.
    persisted, reason = _persist(
        mic_gate_threshold=gate['threshold'],
        mic_gate_release_ratio=gate['release_ratio'],
        mic_gate_debounce_ms=gate['debounce_ms'],
    )
    body = {'status': 'ok', 'mic_gate': gate, 'persisted': persisted}
    if not persisted:
        body['persist_error'] = reason
    return jsonify(body)


@_endpoint('/audio_devices', ['GET'])
def audio_devices():
    if app.sst_server is None:
        return jsonify({'error': 'not initialized'}, 503)
    return jsonify({'devices': app.sst_server.list_input_devices()})


@_endpoint('/audio_device', ['POST'], body='silent')
def set_audio_device(data):
    """Switch the capture device at runtime. Body: {"device": <index|name>,
    "sample_rate": <optional int>}.

    Any failure leaves the previous device running (see
    STTServer.set_audio_device) and is reported as 400 rather than silently
    dropping recognition.
    """
    if app.sst_server is None:
        return jsonify({'error': 'not initialized'}, 503)
    device = data.get('device', data.get('index', data.get('name')))
    if device is None:
        return jsonify({'status': 'error', 'error': 'no device given'}, 400)
    try:
        source = app.sst_server.set_audio_device(device, data.get('sample_rate'))
    except Exception as e:
        logging.error(f"Audio device switch to {device!r} failed: {e}")
        return jsonify({'status': 'error', 'error': str(e)}, 400)
    return jsonify({'status': 'ok', 'source': source})


@_endpoint('/audio_logs', ['GET'])
def audio_logs():
    """Get information about audio logging status and log files."""
    if not hasattr(app.sst_server, 'enable_audio_logging'):
        return jsonify({'enabled': False})

    response = {
        'enabled': app.sst_server.enable_audio_logging,
        'log_folder': app.sst_server.audio_log_folder if app.sst_server.enable_audio_logging else None,
    }

    # Optionally list recent log files
    if app.sst_server.enable_audio_logging and os.path.exists(app.sst_server.audio_log_folder):
        try:
            log_files = sorted(os.listdir(app.sst_server.audio_log_folder), reverse=True)[:10]  # List 10 most recent files
            response['recent_logs'] = log_files
        except Exception as e:
            response['error'] = str(e)

    return jsonify(response)


@app.api_route('/events', methods=['GET', 'HEAD'], include_in_schema=False)
async def events(request: Request):
    bus = getattr(app, 'event_bus', None)
    if bus is None:
        return Response('event bus not initialized', status_code=503, media_type='text/html')
    if request.method == 'HEAD':  # the headers only: there is no body to wait for
        return Response(media_type='text/event-stream')

    sub = bus.subscribe()

    async def stream():
        try:
            while True:
                try:
                    # The blocking wait runs on a worker thread so the event
                    # loop stays free; on a cancel (the client left) it is
                    # abandoned and the subscription released right away.
                    ev = await anyio.to_thread.run_sync(
                        functools.partial(sub.get, timeout=15.0),
                        abandon_on_cancel=True)
                    yield f"data: {json.dumps(ev.to_dict())}\n\n"
                except queue.Empty:
                    # SSE keep-alive comment so proxies don't close the connection
                    yield ": keep-alive\n\n"
        finally:
            bus.unsubscribe(sub)
            # Wake the abandoned wait. Left blocked, its worker thread holds
            # the exit of the process back until the 15 s are over.
            with contextlib.suppress(queue.Full):  # full: nobody is waiting
                sub.put_nowait(None)

    return StreamingResponse(stream(), media_type='text/event-stream')


@_endpoint("/operator", ["GET"], with_request=True)
def operator(request: Request):
    backend_name = "unknown"
    recognizer_ids = ["left", "right"]  # safe default if server not yet initialized
    if app.sst_server is not None:
        if getattr(app.sst_server, "backend", None) is not None:
            backend_name = type(app.sst_server.backend).__name__.replace("Backend", "").lower()
        threads = getattr(app.sst_server, "threads", None)
        if threads:
            recognizer_ids = [t.recognizer_id for t in threads]
    return _templates.TemplateResponse(
        request, "operator.html",
        {"backend": backend_name, "recognizer_ids": recognizer_ids})
