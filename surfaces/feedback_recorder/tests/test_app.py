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
    a.include_router(create_router(tmp_path, token="room", secret="s3"))  # pragma: allowlist secret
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


ARABIC_TABLE = "%D9%A0%D9%A1"  # two Arabic-Indic digits, a Unicode \d match


def test_non_ascii_table_with_wrong_token_is_the_plain_404_on_the_page(client):
    r = client.get(f"/feedback/?t=zz&table={ARABIC_TABLE}&seat=1")
    assert r.status_code == 404 and r.content == client.get("/feedback/nothing-here").content


def test_non_ascii_table_with_wrong_token_is_the_plain_404_on_upload(client):
    r = client.post(f"/feedback/upload?t=zz&table={ARABIC_TABLE}&seat=1", content=b"a")
    assert r.status_code == 404


def test_non_ascii_table_with_room_token_is_refused_and_creates_no_folder(client, tmp_path):
    assert client.get(f"/feedback/?t=room&table={ARABIC_TABLE}&seat=1").status_code == 404
    r = client.post(f"/feedback/upload?t=room&table={ARABIC_TABLE}&seat=1", content=b"a")
    assert r.status_code in (400, 404)
    assert not [p for p in tmp_path.rglob("*") if p.is_file()]


def test_table_token_of_another_table_is_refused_on_upload_and_writes_nothing(client, tmp_path):
    t = table_token("s3", "02")
    r = client.post(f"/feedback/upload?t={t}&table=01&seat=1", content=b"a")
    assert r.status_code == 404
    assert not [p for p in tmp_path.rglob("*") if p.is_file()]


def test_oversized_declared_length_never_reads_the_body(client, tmp_path, monkeypatch):
    from starlette.requests import Request

    async def boom(self):
        raise AssertionError("body was read")
    monkeypatch.setattr(Request, "body", boom)
    big = str(MAX_UPLOAD_BYTES + 1)
    r = client.post("/feedback/upload?t=room&table=01&seat=1", content=b"a", headers={"Content-Length": big})
    assert r.status_code == 400
    assert not [p for p in tmp_path.rglob("*") if p.is_file()]


@pytest.mark.parametrize("method", ["post", "put", "delete", "patch", "options"])
@pytest.mark.parametrize("path", ["/feedback/", "/feedback/feedback.js", "/feedback/fonts/x.woff2"])
def test_other_methods_on_get_paths_are_the_plain_404(client, method, path):
    r = getattr(client, method)(path + "?t=room&table=01&seat=1")
    assert r.status_code == 404 and r.content == b"not found" and "allow" not in r.headers


def test_get_on_upload_is_the_plain_404(client):
    r = client.get("/feedback/upload?t=room&table=01&seat=1")
    assert r.status_code == 404 and r.content == b"not found"


def test_static_assets_need_no_token_because_the_page_links_them_without_one(client):
    # The original served one page behind the token; the port splits script and style
    # out of it, and a browser requests them without the query string.
    assert client.get("/feedback/feedback.js").status_code == 200
