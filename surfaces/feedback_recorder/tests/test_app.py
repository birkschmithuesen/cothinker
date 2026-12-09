import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from surfaces.feedback_recorder import app as app_mod
from surfaces.feedback_recorder.app import MAX_UPLOAD_BYTES, create_router
from surfaces.feedback_recorder.tokens import table_token


@pytest.fixture
def client(tmp_path):
    a = FastAPI()
    a.include_router(create_router(tmp_path, token="room", secret="s3"))
    return TestClient(a)


def test_page_has_the_buttons_and_the_info(client):
    r = client.get("/feedback/?t=room&table=01&seat=1")
    assert r.status_code == 200
    for frag in ('id="speak"', 'id="done" hidden', 'id="retry" hidden', 'id="saved"'):
        assert frag in r.text
    assert 'data-info="Table 01 · Seat 1"' in r.text
    assert 'src="/feedback/feedback.js"' in r.text and "<script>" not in r.text


def test_speak_comes_before_done(client):
    t = client.get("/feedback/?t=room&table=01&seat=1").text
    assert t.index('id="speak"') < t.index('id="done"')


def test_own_table_token_opens_the_page_but_not_another_table(client):
    t = table_token("s3", "01")
    assert client.get(f"/feedback/?t={t}&table=01&seat=1").status_code == 200
    assert client.get(f"/feedback/?t={t}&table=02&seat=1").status_code == 404


def test_wrong_token_is_the_same_404_as_an_unknown_path(client):
    a = client.get("/feedback/?t=nope&table=01&seat=1")
    b = client.get("/feedback/nothing-here")
    assert a.status_code == b.status_code == 404 and a.content == b.content


def test_page_with_bad_table_or_seat_is_404(client):
    assert client.get("/feedback/?t=room&table=1&seat=1").status_code == 404
    assert client.get("/feedback/?t=room&table=01&seat=9").status_code == 404


def test_assets_by_allow_list(client):
    assert client.get("/feedback/feedback.js?t=room").status_code == 200
    assert client.get("/feedback/feedback.css").status_code == 200
    assert client.get("/feedback/tokens.css").status_code == 200
    assert client.get("/feedback/__init__.py").status_code == 404
    assert client.get("/feedback/fonts/..%2Fapp.py").status_code == 404


def test_upload_wrong_token_404(client):
    assert client.post("/feedback/upload?t=x&table=01&seat=1", content=b"a").status_code == 404


def test_seat_six_refused(client):
    assert client.post("/feedback/upload?t=room&table=01&seat=6", content=b"a").status_code == 400


def test_bad_table_refused(client):
    assert client.post("/feedback/upload?t=room&table=1&seat=1", content=b"a").status_code == 400


def test_oversized_declared_length_refused_without_reading(client, monkeypatch):
    big = str(MAX_UPLOAD_BYTES + 1)
    r = client.post("/feedback/upload?t=room&table=01&seat=1", content=b"a", headers={"Content-Length": big})
    assert r.status_code == 400


def test_good_upload(client, tmp_path):
    r = client.post("/feedback/upload?t=room&table=01&seat=3", content=b"abc", headers={"Content-Type": "audio/mp4"})
    assert r.status_code == 200 and r.json()["ok"] is True
    assert (tmp_path / r.json()["file"]).read_bytes() == b"abc"
    assert json.loads((tmp_path / "feedback" / "index.jsonl").read_text())["seat"] == 3
