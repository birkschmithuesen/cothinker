# CoThinker — the built API pages must not load anything from a foreign host
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The static API pages work offline and leak nothing to third parties:
every script, stylesheet, image or frame they load is served from the same
site. `scripts/check_static_pages.py` is the check; the workflow runs it on
the real build output, these tests pin its behaviour and the build script.

python3 -m pytest -q tests/test_api_docs_offline.py
"""
from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CHECKER = REPO / "scripts" / "check_static_pages.py"


def load_checker():
    spec = importlib.util.spec_from_file_location("check_static_pages", CHECKER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_checker_flags_foreign_script_and_font_stylesheet(tmp_path):
    page = tmp_path / "openapi.html"
    page.write_text(
        '<link href="https://fonts.googleapis.com/css?family=Roboto" rel="stylesheet">'
        '<script src="https://cdn.redocly.com/redoc/v2.5.0/bundles/redoc.standalone.js">'
        "</script>"
    )
    found = load_checker().foreign_references(tmp_path)
    assert len(found) == 2
    assert {host for _, _, host in found} == {"fonts.googleapis.com", "cdn.redocly.com"}


def test_checker_accepts_relative_assets_and_plain_navigation_links(tmp_path):
    (tmp_path / "openapi.html").write_text(
        '<script src="../assets/redoc/redoc.standalone.js"></script>'
        '<link rel="stylesheet" href="../assets/asyncapi/default.min.css">'
        '<a href="https://redocly.com/redoc/">API docs by Redocly</a>'
        '<svg xmlns="http://www.w3.org/2000/svg"></svg>'
    )
    assert load_checker().foreign_references(tmp_path) == []


def test_checker_exit_code_reports_failure(tmp_path):
    (tmp_path / "x.html").write_text('<img src="https://example.com/a.png">')
    run = subprocess.run(
        [sys.executable, str(CHECKER), str(tmp_path)], capture_output=True, text=True
    )
    assert run.returncode == 1 and "example.com" in run.stdout


LOGO = "https://cdn.redoc.ly/redoc/logo-mini.svg"
LOCALIZE = REPO / "scripts" / "localize_redoc_bundle.sh"


def test_checker_flags_image_url_inside_a_shipped_script(tmp_path):
    asset = tmp_path / "assets" / "redoc"
    asset.mkdir(parents=True)
    (asset / "redoc.standalone.js").write_text(
        f'x=createElement("img",{{alt:"logo",src:"{LOGO}"}});'
        'y=createElement("a",{href:"https://redocly.com/redoc/"});'
    )
    found = load_checker().foreign_references(tmp_path)
    assert [(p.name, host) for p, _, host in found] == [("redoc.standalone.js", "cdn.redoc.ly")]


def test_localize_removes_the_logo_request_from_a_bundle(tmp_path):
    bundle = tmp_path / "redoc.standalone.js"
    bundle.write_text(f'a;createElement("img",{{onError:()=>t(!1),src:"{LOGO}"}});b')
    run = subprocess.run(["bash", str(LOCALIZE), "bundle", str(bundle)], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
    text = bundle.read_text()
    assert "cdn.redoc.ly" not in text and 'src:"data:,"' in text
    assert load_checker().foreign_references(tmp_path) == []


def test_localize_fails_loudly_when_the_url_is_gone(tmp_path):
    bundle = tmp_path / "redoc.standalone.js"
    bundle.write_text("nothing to rewrite here")
    run = subprocess.run(["bash", str(LOCALIZE), "bundle", str(bundle)], capture_output=True, text=True)
    assert run.returncode != 0 and "logo" in run.stderr


def test_localize_points_the_page_at_the_local_bundle(tmp_path):
    cdn = "https://cdn.redocly.com/redoc/v2.5.0/bundles/redoc.standalone.js"
    page = tmp_path / "openapi.html"
    page.write_text(f'<script src="{cdn}"></script>')
    ok = subprocess.run(["bash", str(LOCALIZE), "page", str(page), "2.5.0"], capture_output=True, text=True)
    assert ok.returncode == 0, ok.stderr
    assert page.read_text() == '<script src="../assets/redoc/redoc.standalone.js"></script>'
    again = subprocess.run(["bash", str(LOCALIZE), "page", str(page), "2.5.0"], capture_output=True, text=True)
    assert again.returncode != 0  # URL gone: a CLI bump must fail the build


def test_build_script_ships_redoc_bundle_and_disables_google_font():
    script = (REPO / "scripts" / "build-api-docs.sh").read_text()
    assert re.search(r'REDOC_VERSION="\d+\.\d+\.\d+"', script), "redoc bundle is not pinned"
    assert "--disableGoogleFont" in script
    assert "redoc.standalone.js" in script
    assert "localize_redoc_bundle.sh" in script  # the logo rewrite runs in the build
    assert "no CDN at read time" not in script  # overclaim; the check is measured


def test_workflow_checks_the_built_pages():
    workflow = (REPO / ".github" / "workflows" / "api-docs-pages.yml").read_text()
    assert "scripts/check_static_pages.py _site" in workflow
