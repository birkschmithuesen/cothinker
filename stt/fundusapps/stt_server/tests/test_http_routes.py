"""Characterization of every HTTP route of the STT server.

These tests pin what the server answers today -- status codes, content types,
exact bodies, error cases (missing or malformed input, unknown route, wrong
method), the side effects on the recognizer, and the concurrency behaviour --
so that a change of web framework cannot alter any of it unnoticed. They talk
to the server only through `tests/http_client.py`.
"""
import json
import queue
import sys
import threading
import time

import pytest

_original_argv = sys.argv.copy()
sys.argv = ["pytest", "vosk"]

from fundusapps.stt_server import app as app_module  # noqa: E402
from fundusapps.stt_server.app import app  # noqa: E402
from fundusapps.stt_server.events import EventBus, TranscriptionEvent  # noqa: E402
from fundusapps.stt_server.tests.http_client import make_client, open_client  # noqa: E402

sys.argv = _original_argv


class VoskBackend:
    """Its class name is what the operator page shows ("vosk")."""


class FakeThread:
    def __init__(self, recognizer_id):
        self.recognizer_id = recognizer_id


class FakeStore:
    def __init__(self, result=(True, None)):
        self.result = result
        self.updates = []

    def update(self, **values):
        self.updates.append(values)
        return self.result


class FakeStt:
    """Everything the routes read from or call on the recognizer server."""

    def __init__(self):
        self.status = "running"
        self.enable_audio_logging = False
        self.audio_log_folder = ""
        self.backend = VoskBackend()
        self.threads = [FakeThread("left"), FakeThread("right")]
        self.vad_energy_threshold = 0.012
        self.calls = []
        self.record_cb = None
        self.partial_cb = None
        self.pause_gate = None
        self.device_error = None
        self.gate = {"threshold": 0.002, "release_ratio": 0.5, "debounce_ms": 1500}

    def pause(self):
        self.calls.append("pause")
        if self.pause_gate is not None:
            self.pause_gate.wait(10)

    def resume(self):
        self.calls.append("resume")

    def set_external_record_callback(self, cb):
        self.record_cb = cb

    def set_external_partial_callback(self, cb):
        self.partial_cb = cb

    def describe_sources(self):
        return [{"recognizer_id": "left", "level": 0.25}]

    def describe_mic_gate(self):
        return {"enabled": False}

    def set_vad_energy_threshold(self, value):
        self.calls.append(("vad", value))
        if not isinstance(value, (int, float)) or value <= 0:
            raise ValueError("threshold must be a positive number")
        self.vad_energy_threshold = float(value)
        return float(value)

    def configure_mic_gate(self, value=None, debounce_ms=None, release_ratio=None):
        self.calls.append(("gate", value, debounce_ms, release_ratio))
        if value is not None and value < 0:
            raise ValueError("gate threshold must not be negative")
        return dict(self.gate, **{k: v for k, v in (
            ("threshold", value), ("debounce_ms", debounce_ms),
            ("release_ratio", release_ratio)) if v is not None})

    def list_input_devices(self):
        return [{"index": 0, "name": "Mic"}]

    def set_audio_device(self, device, sample_rate=None):
        self.calls.append(("device", device, sample_rate))
        if self.device_error is not None:
            raise self.device_error
        return {"device": device, "sample_rate": sample_rate or 16000}


@pytest.fixture
def stt():
    server = FakeStt()
    previous = (app.sst_server, app.settings_store, getattr(app, "event_bus", None))
    app.sst_server = server
    app.settings_store = None
    try:
        yield server
    finally:
        app.sst_server, app.settings_store, app.event_bus = previous


@pytest.fixture
def client(stt):
    return make_client(app)


@pytest.fixture
def bare_client():
    """No recognizer server at all: the process has not finished starting."""
    previous = (app.sst_server, app.settings_store, getattr(app, "event_bus", None))
    app.sst_server = None
    app.settings_store = None
    try:
        yield make_client(app)
    finally:
        app.sst_server, app.settings_store, app.event_bus = previous


def is_json(resp):
    return resp.content_type == "application/json"


# --- framework-level behaviour ---------------------------------------------

def test_unknown_route_is_a_plain_404(client):
    resp = client.get("/nope")
    assert resp.status_code == 404
    assert resp.content_type.startswith("text/html")
    assert "<title>404 Not Found</title>" in resp.text


def test_wrong_method_is_a_405(client):
    for method, path in (("POST", "/status"), ("GET", "/pause"), ("PUT", "/vad_threshold"),
                         ("DELETE", "/operator"), ("GET", "/listen"), ("POST", "/events")):
        resp = client.request(method, path)
        assert resp.status_code == 405, (method, path)
        assert resp.content_type.startswith("text/html"), (method, path)
        assert "<title>405 Method Not Allowed</title>" in resp.text, (method, path)


def test_trailing_slash_is_not_redirected(client):
    for path in ("/status/", "/operator/", "/levels/"):
        resp = client.get(path)
        assert resp.status_code == 404, path
        assert "Location" not in resp.headers, path
    assert client.post("/pause/").status_code == 404


def test_query_string_is_ignored(client):
    assert client.get("/status?x=1").status_code == 200


def test_head_on_a_get_route_answers_without_a_body(client):
    resp = client.head("/status")
    assert resp.status_code == 200
    assert resp.content_type == "application/json"
    assert resp.data == b""


def test_json_bodies_are_compact_sorted_and_newline_terminated(client):
    resp = client.get("/status")
    assert resp.status_code == 200
    assert is_json(resp)
    assert resp.text == '{"audio_logging_enabled":false,"status":"running"}\n'


def test_there_is_no_request_size_limit(client, stt):
    big = {"value": 0.02, "padding": "x" * (3 * 1024 * 1024)}
    resp = client.post("/vad_threshold", json=big)
    assert resp.status_code == 200
    assert resp.get_json()["vad_energy_threshold"] == 0.02


# --- /status ---------------------------------------------------------------

def test_status_reports_the_server_state(client, stt):
    stt.status = "paused"
    stt.enable_audio_logging = True
    assert client.get("/status").get_json() == {
        "status": "paused", "audio_logging_enabled": True}


def test_status_before_initialisation(bare_client):
    resp = bare_client.get("/status")
    assert resp.status_code == 200
    assert resp.get_json() == {"status": "not initialized", "audio_logging_enabled": False}


# --- /pause, /resume -------------------------------------------------------

def test_pause_and_resume_call_the_server(client, stt):
    resp = client.post("/pause")
    assert (resp.status_code, resp.get_json()) == (200, {"status": "listening paused"})
    resp = client.post("/resume")
    assert (resp.status_code, resp.get_json()) == (200, {"status": "listening resumed"})
    assert stt.calls == ["pause", "resume"]


def test_pause_ignores_a_request_body(client, stt):
    assert client.post("/pause", data="garbage", content_type="text/plain").status_code == 200


def test_pause_and_resume_fail_with_500_before_initialisation(bare_client):
    for path in ("/pause", "/resume"):
        resp = bare_client.post(path)
        assert resp.status_code == 500, path
        assert resp.content_type.startswith("text/html"), path


# --- /listen ---------------------------------------------------------------

def test_listen_registers_both_callbacks(client, stt):
    resp = client.post("/listen", json={"session": "s1", "users": ["Ada"]})
    assert (resp.status_code, resp.get_json()) == (200, {"status": "listening started"})
    assert callable(stt.record_cb) and callable(stt.partial_cb)


@pytest.mark.parametrize("payload", [{}, {"session": "s"}, None])
def test_listen_accepts_a_missing_session_or_users(client, stt, payload):
    if payload is None:
        resp = client.post("/listen", data="null", content_type="application/json")
    else:
        resp = client.post("/listen", json=payload)
    assert resp.status_code == 200
    assert resp.get_json() == {"status": "listening started"}
    assert stt.record_cb is not None


@pytest.mark.parametrize("kwargs,status", [
    (dict(), 415),                                               # no body, no content type
    (dict(data="x", content_type="text/plain"), 415),            # not JSON
    (dict(data="{broken", content_type="application/json"), 400),  # malformed JSON
    (dict(data="", content_type="application/json"), 400),       # empty JSON body
    (dict(data="[1, 2]", content_type="application/json"), 500),  # JSON, but no object
])
def test_listen_rejects_bad_bodies(client, stt, kwargs, status):
    resp = client.post("/listen", **kwargs)
    assert resp.status_code == status
    assert resp.content_type.startswith("text/html")
    assert stt.record_cb is None  # nothing was registered


def test_listen_fails_with_500_before_initialisation(bare_client):
    assert bare_client.post("/listen", json={"session": "s"}).status_code == 500


@pytest.fixture
def sent(monkeypatch):
    messages = []

    def fake_send(batch, sid=None, turn_id=None):
        messages.append({"batch": batch, "sid": sid, "turn_id": turn_id})

    monkeypatch.setattr(app_module, "send_message_to_botland", fake_send)
    return messages


def test_partials_post_only_the_new_tail(client, stt, sent):
    client.post("/listen", json={"session": "s1", "users": ["Ada", "Bob"]})

    stt.partial_cb(1, "das ist ein", "t1", 1)
    stt.partial_cb(1, "das ist ein Test mit mehr", "t1", 2)
    stt.record_cb(1, "das ist ein Test mit mehr Worten", "t1")

    assert [m["batch"][0]["content"] for m in sent] == [
        "das ist ein", "Test mit mehr", "Worten"]
    assert all(m["sid"] == "s1" and m["turn_id"] == "t1" for m in sent)
    assert sent[0]["batch"] == [
        {"role": "user", "user_display_name": "Bob", "content": "das ist ein"}]


def test_partials_with_fewer_than_three_new_words_are_held_back(client, stt, sent):
    client.post("/listen", json={"session": "s1"})
    stt.partial_cb(0, "zwei Worte", "t1", 1)
    assert sent == []
    stt.partial_cb(0, "", "t1", 2)
    assert sent == []
    stt.record_cb(0, "zwei Worte", "t1")  # the final sends what the gate held back
    assert [m["batch"][0]["content"] for m in sent] == ["zwei Worte"]


def test_a_non_extending_partial_posts_the_full_text(client, stt, sent):
    client.post("/listen", json={})
    stt.partial_cb(0, "eins zwei drei", "t1", 1)
    stt.partial_cb(0, "ganz anderer neuer Text", "t1", 2)
    assert [m["batch"][0]["content"] for m in sent] == [
        "eins zwei drei", "ganz anderer neuer Text"]


def test_user_names_fall_back_to_a_numbered_default(client, stt, sent):
    client.post("/listen", json={"session": "s", "users": ["Ada"]})
    stt.record_cb(0, "hallo", "t1")
    stt.record_cb(3, "hallo", "t2")
    client.post("/listen", json={})
    stt.record_cb(0, "hallo", "t3")
    assert [m["batch"][0]["user_display_name"] for m in sent] == ["Ada", "User 3", "User 0"]
    assert sent[-1]["sid"] is None


def test_an_empty_final_posts_nothing(client, stt, sent):
    client.post("/listen", json={})
    stt.record_cb(0, "", "t1")
    assert sent == []


# --- /levels ---------------------------------------------------------------

def test_levels_reports_sources_threshold_and_gate(client, stt):
    resp = client.get("/levels")
    assert resp.status_code == 200 and is_json(resp)
    assert resp.get_json() == {
        "status": "running",
        "sources": [{"recognizer_id": "left", "level": 0.25}],
        "vad_energy_threshold": 0.012,
        "mic_gate": {"enabled": False},
    }


def test_levels_before_initialisation_is_503(bare_client):
    resp = bare_client.get("/levels")
    assert resp.status_code == 503
    assert resp.get_json() == {"error": "not initialized"}


# --- /vad_threshold --------------------------------------------------------

def test_vad_threshold_applies_and_reports_not_persisted_without_a_store(client, stt):
    resp = client.post("/vad_threshold", json={"value": 0.03})
    assert resp.status_code == 200
    assert resp.get_json() == {
        "status": "ok", "vad_energy_threshold": 0.03, "persisted": False,
        "persist_error": "keine Einstellungsdatei konfiguriert"}
    assert stt.vad_energy_threshold == 0.03


def test_vad_threshold_persists_through_the_store(client, stt):
    app.settings_store = FakeStore()
    resp = client.post("/vad_threshold", json={"value": 0.03})
    assert resp.get_json() == {"status": "ok", "vad_energy_threshold": 0.03, "persisted": True}
    assert app.settings_store.updates == [{"vad_energy_threshold": 0.03}]


def test_vad_threshold_reports_a_failed_write_but_keeps_the_change(client, stt):
    app.settings_store = FakeStore(result=(False, "disk full"))
    resp = client.post("/vad_threshold", json={"value": 0.03})
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["persisted"] is False and body["persist_error"] == "disk full"
    assert stt.vad_energy_threshold == 0.03


@pytest.mark.parametrize("kwargs", [
    dict(json={}),
    dict(json={"other": 1}),
    dict(data="", content_type="application/json"),
    dict(data="{broken", content_type="application/json"),
    dict(data="value=0.1", content_type="text/plain"),
    dict(data="[1]", content_type="application/json"),
    dict(),
])
def test_vad_threshold_without_a_value_is_400(client, stt, kwargs):
    resp = client.post("/vad_threshold", **kwargs)
    assert resp.status_code == 400
    assert resp.get_json() == {"status": "error", "error": "no value given"}
    assert ("vad", 0.1) not in stt.calls


def test_vad_threshold_rejects_a_bad_value_with_the_servers_message(client, stt):
    app.settings_store = FakeStore()
    resp = client.post("/vad_threshold", json={"value": -1})
    assert resp.status_code == 400
    assert resp.get_json() == {"status": "error", "error": "threshold must be a positive number"}
    assert app.settings_store.updates == []  # nothing is written for a rejected value


def test_vad_threshold_is_503_before_initialisation(bare_client):
    resp = bare_client.post("/vad_threshold", json={"value": 0.01})
    assert resp.status_code == 503
    assert resp.get_json() == {"error": "not initialized"}


# --- /mic_gate -------------------------------------------------------------

def test_mic_gate_retunes_and_persists_all_three_values(client, stt):
    app.settings_store = FakeStore()
    resp = client.post("/mic_gate", json={"value": 0.006})
    assert resp.status_code == 200
    assert resp.get_json() == {
        "status": "ok", "persisted": True,
        "mic_gate": {"threshold": 0.006, "release_ratio": 0.5, "debounce_ms": 1500}}
    assert stt.calls == [("gate", 0.006, None, None)]
    assert app.settings_store.updates == [{
        "mic_gate_threshold": 0.006, "mic_gate_release_ratio": 0.5,
        "mic_gate_debounce_ms": 1500}]


def test_mic_gate_passes_all_three_fields_through(client, stt):
    client.post("/mic_gate", json={"value": 0.01, "debounce_ms": 900, "release_ratio": 0.4})
    assert stt.calls == [("gate", 0.01, 900, 0.4)]


def test_mic_gate_without_a_store_says_not_persisted(client, stt):
    body = client.post("/mic_gate", json={"debounce_ms": 800}).get_json()
    assert body["persisted"] is False
    assert body["persist_error"] == "keine Einstellungsdatei konfiguriert"


def test_mic_gate_a_failed_write_is_reported(client, stt):
    app.settings_store = FakeStore(result=(False, "read-only"))
    resp = client.post("/mic_gate", json={"value": 0.006})
    assert resp.status_code == 200
    assert resp.get_json()["persist_error"] == "read-only"


@pytest.mark.parametrize("kwargs", [dict(), dict(data="{broken", content_type="application/json"),
                                    dict(data="x", content_type="text/plain")])
def test_mic_gate_with_no_usable_body_retunes_nothing(client, stt, kwargs):
    resp = client.post("/mic_gate", **kwargs)
    assert resp.status_code == 200
    assert stt.calls == [("gate", None, None, None)]


def test_mic_gate_rejects_a_bad_value_and_writes_nothing(client, stt):
    app.settings_store = FakeStore()
    resp = client.post("/mic_gate", json={"value": -0.5})
    assert resp.status_code == 400
    assert resp.get_json() == {"status": "error", "error": "gate threshold must not be negative"}
    assert app.settings_store.updates == []


def test_mic_gate_is_503_before_initialisation(bare_client):
    resp = bare_client.post("/mic_gate", json={"value": 0.01})
    assert resp.status_code == 503
    assert resp.get_json() == {"error": "not initialized"}


# --- /audio_devices, /audio_device ----------------------------------------

def test_audio_devices_lists_the_input_devices(client):
    resp = client.get("/audio_devices")
    assert resp.status_code == 200
    assert resp.get_json() == {"devices": [{"index": 0, "name": "Mic"}]}


def test_audio_devices_is_503_before_initialisation(bare_client):
    resp = bare_client.get("/audio_devices")
    assert (resp.status_code, resp.get_json()) == (503, {"error": "not initialized"})


@pytest.mark.parametrize("body,expected", [
    ({"device": 2}, 2),
    ({"device": 0}, 0),                    # index 0 is a device, not "no device"
    ({"index": 3}, 3),
    ({"name": "Mikrofon"}, "Mikrofon"),
    ({"device": 1, "index": 9, "name": "x"}, 1),   # device wins over index over name
])
def test_audio_device_switch_accepts_device_index_or_name(client, stt, body, expected):
    resp = client.post("/audio_device", json=dict(body, sample_rate=44100))
    assert resp.status_code == 200
    assert resp.get_json() == {"status": "ok",
                               "source": {"device": expected, "sample_rate": 44100}}
    assert stt.calls == [("device", expected, 44100)]


@pytest.mark.parametrize("kwargs", [
    dict(json={}),
    dict(json={"device": None}),
    dict(),
    dict(data="{broken", content_type="application/json"),
    dict(data="device=1", content_type="text/plain"),
])
def test_audio_device_without_a_device_is_400(client, stt, kwargs):
    resp = client.post("/audio_device", **kwargs)
    assert resp.status_code == 400
    assert resp.get_json() == {"status": "error", "error": "no device given"}
    assert stt.calls == []


def test_audio_device_failure_is_a_400_with_the_reason(client, stt):
    stt.device_error = RuntimeError("device busy")
    resp = client.post("/audio_device", json={"device": 1})
    assert resp.status_code == 400
    assert resp.get_json() == {"status": "error", "error": "device busy"}


def test_audio_device_is_503_before_initialisation(bare_client):
    resp = bare_client.post("/audio_device", json={"device": 1})
    assert (resp.status_code, resp.get_json()) == (503, {"error": "not initialized"})


# --- /audio_logs -----------------------------------------------------------

def test_audio_logs_disabled(client):
    assert client.get("/audio_logs").get_json() == {"enabled": False, "log_folder": None}


def test_audio_logs_before_initialisation(bare_client):
    resp = bare_client.get("/audio_logs")
    assert (resp.status_code, resp.get_json()) == (200, {"enabled": False})


def test_audio_logs_lists_the_ten_newest_files(client, stt, tmp_path):
    for i in range(12):
        (tmp_path / f"rec_{i:02d}.wav").write_bytes(b"")
    stt.enable_audio_logging = True
    stt.audio_log_folder = str(tmp_path)
    body = client.get("/audio_logs").get_json()
    assert body["enabled"] is True
    assert body["log_folder"] == str(tmp_path)
    assert body["recent_logs"] == [f"rec_{i:02d}.wav" for i in range(11, 1, -1)]


def test_audio_logs_with_a_missing_folder_lists_nothing(client, stt, tmp_path):
    stt.enable_audio_logging = True
    stt.audio_log_folder = str(tmp_path / "absent")
    body = client.get("/audio_logs").get_json()
    assert body == {"enabled": True, "log_folder": str(tmp_path / "absent")}


# --- /operator -------------------------------------------------------------

def test_operator_page_is_html_and_names_backend_and_recognizers(client):
    resp = client.get("/operator")
    assert resp.status_code == 200
    assert resp.content_type == "text/html; charset=utf-8"
    assert "<title>STT Operator — vosk</title>" in resp.text
    assert "STT Operator — backend: vosk" in resp.text
    assert 'data-id="left"' in resp.text and 'data-id="right"' in resp.text
    assert 'EventSource("/events")' in resp.text


def test_operator_page_before_initialisation_uses_safe_defaults(bare_client):
    resp = bare_client.get("/operator")
    assert resp.status_code == 200
    assert "<title>STT Operator — unknown</title>" in resp.text
    assert 'data-id="left"' in resp.text and 'data-id="right"' in resp.text


def test_operator_page_without_recognizer_threads_keeps_the_defaults(client, stt):
    stt.threads = []
    assert 'data-id="right"' in client.get("/operator").text


def test_operator_page_escapes_recognizer_ids(client, stt):
    stt.threads = [FakeThread('<b id="x">')]
    text = client.get("/operator").text
    assert "<b id=" not in text
    assert "&lt;b id=&#34;x&#34;&gt;" in text


# --- /events ---------------------------------------------------------------

def test_events_is_503_without_a_bus(bare_client):
    app.event_bus = None
    resp = bare_client.get("/events")
    assert resp.status_code == 503
    assert resp.content_type == "text/html; charset=utf-8"
    assert resp.text == "event bus not initialized"


def publish_once_subscribed(bus, event):
    """Publish from a helper thread: opening the stream may not return before
    the first chunk exists, so the publisher cannot wait on the test body."""
    def run():
        deadline = time.time() + 5
        while not bus._subscribers and time.time() < deadline:
            time.sleep(0.01)
        bus.publish(event)

    threading.Thread(target=run, daemon=True).start()


def test_events_frames_events_as_server_sent_events(client):
    bus = EventBus()
    app.event_bus = bus
    event = TranscriptionEvent(recognizer_id="left", type="final", text="hallo",
                               timestamp=2.0, backend="vosk")
    publish_once_subscribed(bus, event)
    with client.stream("/events") as (status, headers, chunks):
        assert status == 200
        assert headers["Content-Type"] == "text/event-stream; charset=utf-8"
        first = next(chunks)
    assert first.decode() == f"data: {json.dumps(event.to_dict())}\n\n"


def test_events_sends_a_keep_alive_comment_when_idle(client):
    class IdleSub:
        def __init__(self):
            self.calls = 0

        def get(self, timeout):
            self.calls += 1
            if self.calls == 1:
                raise queue.Empty
            time.sleep(0.05)
            raise queue.Empty

        def put_nowait(self, item):
            pass

    class Bus:
        def __init__(self):
            self.sub = IdleSub()
            self.unsubscribed = threading.Event()

        def subscribe(self):
            return self.sub

        def unsubscribe(self, sub):
            assert sub is self.sub
            self.unsubscribed.set()

    bus = Bus()
    app.event_bus = bus
    with client.stream("/events") as (status, _headers, chunks):
        assert status == 200
        assert next(chunks).decode() == ": keep-alive\n\n"
    assert bus.unsubscribed.wait(5), "the subscriber was not released after the client left"


def test_head_on_events_answers_the_headers_and_subscribes_nothing(client):
    bus = EventBus()
    app.event_bus = bus
    bus.subscribe = lambda: pytest.fail("HEAD must not open a subscription")
    resp = client.head("/events")
    assert resp.status_code == 200
    assert resp.content_type == "text/event-stream; charset=utf-8"
    assert resp.data == b""


def test_events_releases_the_subscriber_when_the_client_leaves(client):
    bus = EventBus()
    app.event_bus = bus
    publish_once_subscribed(bus, TranscriptionEvent(
        recognizer_id="left", type="partial", text="x", timestamp=1.0, backend="vosk"))
    with client.stream("/events") as (_status, _headers, chunks):
        next(chunks)
        assert len(bus._subscribers) == 1
        time.sleep(0.2)  # let the wait for the next event start
        left = time.monotonic()
    # Leaving waits for the request to finish: at once, not after the 15 s
    # wait for the next event has run out.
    assert time.monotonic() - left < 5
    assert bus._subscribers == []


# --- concurrency -----------------------------------------------------------

def test_a_blocking_request_does_not_hold_up_other_requests(stt):
    stt.pause_gate = threading.Event()
    with open_client(app) as client:
        blocked = threading.Thread(target=lambda: client.post("/pause"), daemon=True)
        blocked.start()
        deadline = time.time() + 2
        while "pause" not in stt.calls and time.time() < deadline:
            time.sleep(0.01)
        assert "pause" in stt.calls, "the slow request never started"

        started = time.time()
        resp = client.get("/status")
        assert resp.status_code == 200
        assert time.time() - started < 2.0
        assert blocked.is_alive(), "the slow request finished early; the test proves nothing"

        stt.pause_gate.set()
        blocked.join(5)
        assert not blocked.is_alive()


@pytest.mark.parametrize("content_type", ["application/vnd.stt+json",
                                          "application/merge-patch+json; charset=utf-8"])
def test_a_plus_json_media_type_is_read_as_json(client, stt, content_type):
    resp = client.post("/vad_threshold", data='{"value": 0.02}', content_type=content_type)
    assert resp.status_code == 200
    assert stt.vad_energy_threshold == 0.02
