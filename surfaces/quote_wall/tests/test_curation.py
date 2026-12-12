# CoThinker — level-1 tests for the curation API (issue #380, block 2)
"""python3 -m pytest -q surfaces/quote_wall/tests/test_curation.py"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from surfaces.quote_wall.curation import create_curation_router

PASSWORD = "correct horse"  # pragma: allowlist secret


def item(n, active=True):
    return {"id": f"quote-c-{n}", "kind": "quote", "active": active, "published_at": 1765280190000,
            "changed_at": 1765280190000, "payload": {"quote": f"Quote {n}.", "question_id": "q1",
                                                     "question": "Q?", "crew": "Blue Herons"}}


class FakeStore:
    def __init__(self):
        self.items = {"quote-c-2": item(2), "quote-c-1": item(1)}
        self.calls = []

    def list_items(self):
        return list(self.items.values())

    def set_active(self, item_id, active):
        self.calls.append((item_id, active))
        if item_id not in self.items:
            return None
        self.items[item_id] = {**self.items[item_id], "active": active}
        return self.items[item_id]


def client(password=PASSWORD):
    store = FakeStore()
    app = FastAPI()
    app.include_router(create_curation_router(list_items=store.list_items, set_active=store.set_active,
                                              password=password))
    return store, TestClient(app)


AUTH = {"Authorization": f"Bearer {PASSWORD}"}


def test_the_list_needs_a_password():
    _, c = client()
    assert c.get("/curation/api/items").status_code == 401


def test_a_wrong_password_is_refused():
    _, c = client()
    assert c.get("/curation/api/items", headers={"Authorization": "Bearer nope"}).status_code == 401


def test_a_prefix_of_the_password_is_refused():
    _, c = client()
    assert c.get("/curation/api/items", headers={"Authorization": "Bearer correct"}).status_code == 401


def test_a_change_needs_a_password():
    store, c = client()
    c.post("/curation/api/items/quote-c-1/active", json={"active": False})
    assert store.calls == []


def test_without_a_configured_password_everything_is_refused():
    _, c = client(password=None)
    assert c.get("/curation/api/items", headers=AUTH).status_code == 503


def test_an_empty_configured_password_is_no_password():
    _, c = client(password="")  # pragma: allowlist secret
    assert c.get("/curation/api/items", headers={"Authorization": "Bearer "}).status_code == 503


def test_the_list_shows_every_item_including_inactive_ones():
    store, c = client()
    store.items["quote-c-1"]["active"] = False
    assert [i["id"] for i in c.get("/curation/api/items", headers=AUTH).json()["items"]] == ["quote-c-2", "quote-c-1"]


def test_an_item_shows_its_times_as_iso_utc():
    _, c = client()
    first = c.get("/curation/api/items", headers=AUTH).json()["items"][0]
    assert first["published_at"] == "2025-12-09T11:36:30Z"


def test_deactivating_passes_the_item_and_the_flag():
    store, c = client()
    r = c.post("/curation/api/items/quote-c-1/active", json={"active": False}, headers=AUTH)
    assert (r.status_code, store.calls, r.json()["active"]) == (200, [("quote-c-1", False)], False)


def test_reactivating_passes_true():
    store, c = client()
    c.post("/curation/api/items/quote-c-1/active", json={"active": True}, headers=AUTH)
    assert store.calls == [("quote-c-1", True)]


def test_an_unknown_item_is_404():
    _, c = client()
    assert c.post("/curation/api/items/nope/active", json={"active": False}, headers=AUTH).status_code == 404


def test_the_page_itself_loads_without_a_password():
    _, c = client()
    r = c.get("/curation/")
    assert r.status_code == 200 and "text/html" in r.headers["content-type"]


def test_only_the_page_assets_are_served():
    _, c = client()
    assert c.get("/curation/offline-buffer.js").status_code == 404


def test_a_font_named_by_the_tokens_is_served_and_nothing_else_from_that_directory():
    _, c = client()
    ok = c.get("/curation/fonts/archivo-400-latin.woff2")
    assert (ok.status_code, ok.headers["content-type"], c.get("/curation/fonts/PROVENANCE.json").status_code,
            c.get("/curation/fonts/..%2Ftokens.css").status_code) == (200, "font/woff2", 404, 404)


def test_the_bearer_scheme_is_case_insensitive():
    _, c = client()
    for scheme in ("bearer", "BEARER", "Bearer"):
        r = c.get("/curation/api/items", headers={"Authorization": f"{scheme} {PASSWORD}"})
        assert r.status_code == 200, scheme


def test_the_token_itself_stays_case_sensitive():
    _, c = client()
    assert c.get("/curation/api/items", headers={"Authorization": f"bearer {PASSWORD.upper()}"}).status_code == 401
