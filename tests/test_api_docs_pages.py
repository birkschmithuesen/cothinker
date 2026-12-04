# CoThinker — the API docs are published as static pages from the committed specs
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The Pages workflow renders the committed OpenAPI/AsyncAPI files with
pinned tool versions and deploys only from `main`; README and
`docs/surface-contract.md` link the result.

python3 -m pytest -q tests/test_api_docs_pages.py
"""
from __future__ import annotations

import re
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
WORKFLOW = REPO / ".github" / "workflows" / "api-docs-pages.yml"
SPECS = (
    "surfaces/contract/openapi.json",
    "surfaces/contract/asyncapi.yaml",
    "surfaces/operator/openapi.json",
    "surfaces/operator/asyncapi.yaml",
)
PAGES_URL = "https://birkschmithuesen.github.io/cothinker/"


def load() -> dict:
    return yaml.safe_load(WORKFLOW.read_text())


def test_workflow_exists_and_triggers_on_push_to_main():
    on = load()[True]  # YAML 1.1 parses the key `on` as True
    assert on["push"]["branches"] == ["main"]
    assert "pull_request" in on, "the page build must also run on pull requests"


def test_workflow_renders_every_committed_spec_file():
    text = WORKFLOW.read_text()
    for spec in SPECS:
        assert spec in text, f"{spec} is not rendered by the workflow"


def test_tools_are_pinned_to_exact_versions():
    text = WORKFLOW.read_text()
    script = (REPO / "scripts" / "build-api-docs.sh").read_text()
    assert "build-api-docs.sh" in text
    assert "@latest" not in text + script
    assert re.search(r'REDOCLY_CLI_VERSION="\d+\.\d+\.\d+"', script), "Redoc is not pinned"
    assert re.search(
        r'ASYNCAPI_REACT_COMPONENT_VERSION="\d+\.\d+\.\d+"', script
    ), "the AsyncAPI bundle is not pinned"
    assert "@redocly/cli@${REDOCLY_CLI_VERSION}" in script
    for line in re.findall(r"uses: (\S+)", text):
        assert re.fullmatch(r".+@[0-9a-f]{40}", line), f"action not pinned by commit: {line}"


def test_deploy_runs_only_on_main_pushes():
    jobs = load()["jobs"]
    assert "build" in jobs and "deploy" in jobs
    assert "refs/heads/main" in jobs["deploy"]["if"]
    assert "push" in jobs["deploy"]["if"]


def test_readme_and_surface_contract_doc_link_the_pages():
    for doc in ("README.md", "docs/surface-contract.md"):
        text = (REPO / doc).read_text()
        assert PAGES_URL in text, f"{doc} does not link the published API docs"
    assert "python -m surfaces.contract --fixtures meeting" in (REPO / "README.md").read_text()
