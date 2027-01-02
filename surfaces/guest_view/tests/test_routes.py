"""Guest view routes (spec §4.4), through FastAPI's TestClient (issue #381)."""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from plugins.release.logic import build_release, build_withdrawal
from shared.surface import ViewIntent
from surfaces.guest_view.app import create_router

REPO = Path(__file__).resolve().parents[3]
EXAMPLE = REPO / "instances" / "example-workshop"
PHASES = ["0", "0b", "1", "1b", "2", "3", "4", "5", "6", "7", "8", "9"]
P = {"narration": "n", "lines": [{"role": "A", "text": "t", "verbatim": []}], "ending": ""}


def rec(nn, withdrawn=False):
    r = build_release(version=2, quote=None, prologue=P, table=nn, at_ms=1,
                      poster={"artefact": "p.png", "title": "T", "w": 1, "h": 1, "version": 2})
    return build_withdrawal(r, 2) if withdrawn else r


def intents(phase=None, *records):
    out = [ViewIntent(id=f"release:{r['table']}", block="release", kind="artefact", audience="room",
                      payload={"target": "guest-view", "released": r}) for r in records]
    if phase:
        out.append(ViewIntent(id="phase:bar", block="phase", kind="status", audience="room",
                              payload={"current": phase, "phases": [{"id": p, "titles": {}} for p in PHASES]}))
    return out


def client(items, **kw):
    app = FastAPI()
    app.include_router(create_router(lambda: items, instance_root=EXAMPLE,
                                     poster_source=lambda nn: b"PNG" if nn == "01" else None, **kw))
    return TestClient(app, follow_redirects=False)


def test_root_is_landing_before_phase_8_even_with_releases():
    r = client(intents("7", rec("01"))).get("/")
    assert r.status_code == 200 and '<body class="lp">' in r.text


def test_root_redirects_from_phase_8_with_a_release():
    r = client(intents("8", rec("01"))).get("/")
    assert (r.status_code, r.headers["location"]) == (302, "/results/")


def test_root_stays_landing_from_phase_8_without_a_release():
    assert client(intents("9")).get("/").status_code == 200


def test_root_without_landing_content_is_404():
    app = FastAPI()
    app.include_router(create_router(lambda: intents("5"), instance_root=None))
    assert TestClient(app).get("/").status_code == 404


def test_results_without_slash_redirects():
    r = client(intents()).get("/results")
    assert (r.status_code, r.headers["location"]) == (301, "/results/")


def test_prologue_and_graph_only_for_a_shown_table():
    c = client(intents("6", rec("01"), rec("02", withdrawn=True)))
    assert c.get("/results/tisch/01/").status_code == 200
    assert c.get("/results/tisch/01/graph/").status_code == 200
    assert c.get("/results/tisch/02/").status_code == 404
    assert c.get("/results/tisch/03/graph/").status_code == 404
    assert c.get("/results/tisch/01").headers["location"] == "/results/tisch/01/"


def test_text_file_is_an_attachment():
    r = client(intents("6", rec("01"))).get("/results/tisch/01.txt")
    assert r.headers["content-disposition"] == 'attachment; filename="prolog-tisch-01.txt"'


def test_poster_only_its_current_version():
    c = client(intents("6", rec("01")))
    assert c.get("/results/plakat/tisch-01-v2-titled.png").content == b"PNG"
    assert c.get("/results/plakat/tisch-01-v1-titled.png").status_code == 404


def test_static_allow_list():
    c = client(intents())
    assert c.get("/results/results.js").status_code == 200
    assert c.get("/results/app.py").status_code == 404


def test_html_headers():
    h = client(intents()).get("/results/").headers
    assert "default-src 'self'" in h["content-security-policy"]
    assert h["cache-control"] == "no-store" and h["x-robots-tag"].startswith("noindex")


def test_no_write_method():
    c = client(intents("8", rec("01")))
    for path in ("/", "/results/", "/results/tisch/01/"):
        for method in ("POST", "PUT", "DELETE", "PATCH"):
            assert c.request(method, path).status_code == 404, (method, path)


def test_head_answers_like_get_without_body():
    c = client(intents("8", rec("01")))
    for path in ("/results/", "/results/tisch/01/"):
        g, h = c.get(path), c.head(path)
        assert h.status_code == g.status_code == 200 and h.content == b""
        assert h.headers["content-security-policy"] == g.headers["content-security-policy"]
        assert h.headers["x-robots-tag"] == g.headers["x-robots-tag"]


def test_landing_robots_header_has_noarchive():
    r = client(intents()).get("/")
    assert r.status_code == 200 and r.headers["x-robots-tag"] == "noindex, nofollow, noarchive"


def test_table_prefix_without_table_is_plain_404():
    for path in ("/results/tisch/", "/results/tisch"):
        assert client(intents("8", rec("01"))).get(path).status_code == 404


def test_included_app_keeps_later_single_segment_routes():
    app = FastAPI()
    app.include_router(create_router(lambda: [], instance_root=EXAMPLE))

    @app.get("/other")
    def other():
        return {"ok": True}

    r = TestClient(app, follow_redirects=False).get("/other")
    assert r.status_code == 200 and r.json() == {"ok": True}
