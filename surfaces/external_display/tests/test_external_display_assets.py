# CoThinker — surfaces/external_display: asset URLs the token stylesheet names
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q surfaces/external_display/tests/test_external_display_assets.py

The URLs tokens.css names must resolve on the server and in the floor demo bundle."""
from __future__ import annotations

import importlib.util
import re
from pathlib import Path
from urllib.parse import urljoin

import pytest
from fastapi.testclient import TestClient

from surfaces.external_display.app import create_app
from surfaces.external_display.display import ExternalDisplay
from surfaces.external_display.layout import default_layout

REPO = Path(__file__).resolve().parents[3]
STATIC = REPO / "surfaces" / "external_display" / "static"
TOKEN = "example-wall-token"
FONT_URL = re.compile(r"url\(\"?([^\")]+\.woff2)\"?\)")


def _font_urls(prefix: str) -> list[str]:
    css = (STATIC / "tokens.css").read_text(encoding="utf-8")
    base = f"/{prefix}/static/tokens.css"
    return [urljoin(base, u) for u in FONT_URL.findall(css)]


@pytest.mark.parametrize("prefix", ["wall", "floor", "room"])
def test_font_urls_named_by_tokens_css_resolve(prefix, tmp_path):
    urls = _font_urls(prefix)
    assert urls, "tokens.css names no font"
    for u in urls:
        (tmp_path / u.rsplit("/", 1)[1]).write_bytes(b"wOF2dummy")
    client = TestClient(create_app(ExternalDisplay(None, default_layout()),
                                   token=TOKEN, font_dir=tmp_path))
    for u in urls:
        assert u.startswith(f"/{prefix}/static/fonts/"), u
        assert client.get(u).status_code == 200, u


@pytest.mark.parametrize("prefix", ["wall", "floor", "room"])
def test_font_route_rejects_traversal_and_missing(prefix, tmp_path):
    (tmp_path / "secret.txt").write_text("x")
    (tmp_path / "ok.woff2").write_bytes(b"wOF2")
    client = TestClient(create_app(ExternalDisplay(None, default_layout()),
                                   token=TOKEN, font_dir=tmp_path))
    base = f"/{prefix}/static/fonts/"
    assert client.get(base + "ok.woff2").status_code == 200
    assert client.get(base + "..%2Fsecret.txt").status_code == 404
    assert client.get(base + "..%2F..%2Fapp.py").status_code == 404
    assert client.get(base + "%2e%2e%2fok.woff2").status_code == 404
    assert client.get(base + "missing.woff2").status_code == 404
    assert client.get(base + "OK.woff2").status_code == 404


@pytest.mark.parametrize("prefix", ["wall", "floor", "room"])
@pytest.mark.parametrize("name", ["secret.txt", "ok.woff2.txt", "UP.WOFF2", "up.woff2.bak"])
def test_font_route_refuses_existing_files_that_fail_the_name_rule(prefix, name, tmp_path):
    # Every name here EXISTS in font_dir, so only the FONT_ASSET check can refuse it.
    (tmp_path / name).write_bytes(b"SECRET")
    (tmp_path / "ok.woff2").write_bytes(b"wOF2")
    client = TestClient(create_app(ExternalDisplay(None, default_layout()),
                                   token=TOKEN, font_dir=tmp_path))
    assert (tmp_path / name).is_file()
    assert client.get(f"/{prefix}/static/fonts/{name}").status_code == 404


def _demo_module():
    spec = importlib.util.spec_from_file_location(
        "build_floor_demo", REPO / "scripts" / "build-floor-demo.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_floor_demo_bundle_has_every_linked_stylesheet(tmp_path):
    mod = _demo_module()
    out = tmp_path / "demo"
    mod.write_demo(out)
    html = (out / "index.html").read_text(encoding="utf-8")
    hrefs = re.findall(r'<link[^>]*rel="stylesheet"[^>]*href="([^"]+)"', html)
    hrefs += re.findall(r'<link[^>]*href="([^"]+)"[^>]*rel="stylesheet"', html)
    assert hrefs
    for href in hrefs:
        assert not href.startswith("/"), href
        assert (out / href).is_file(), href
    assert (out / "tokens.css").is_file()


def test_floor_demo_copies_fonts_only_when_present(tmp_path):
    mod = _demo_module()
    fonts = tmp_path / "fonts-src"
    fonts.mkdir()
    (fonts / "fira-sans-400.woff2").write_bytes(b"wOF2")
    mod.FONTS = fonts
    out = tmp_path / "demo"
    mod.write_demo(out)
    assert (out / "fonts" / "fira-sans-400.woff2").is_file()
    assert not (out / "fonts" / "fira-mono-400.woff2").exists()
