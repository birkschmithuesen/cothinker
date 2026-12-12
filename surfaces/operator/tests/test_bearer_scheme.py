"""The operator API reads the Bearer scheme case-insensitively (RFC 9110
section 11.1) while the token itself stays an exact match."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from surfaces.operator.app import create_app
from surfaces.operator.fixtures import FixtureOperatorBackend, OperatorFrame
from surfaces.operator_console.tests.helpers import TOKEN, empty_status


@pytest.fixture
def client():
    backend = FixtureOperatorBackend(frames=[OperatorFrame(delay_s=0.0, status=empty_status())])
    return TestClient(create_app(backend, TOKEN))


def _status(client, header):
    return client.get("/operator/status", headers={"Authorization": header}).status_code


@pytest.mark.parametrize("scheme", ["Bearer", "bearer", "BEARER"])
def test_the_scheme_is_case_insensitive(client, scheme):
    assert _status(client, f"{scheme} {TOKEN}") == 200


def test_the_token_itself_stays_case_sensitive(client):
    assert TOKEN != TOKEN.upper()
    assert _status(client, f"bearer {TOKEN.upper()}") == 401


def test_a_missing_or_foreign_scheme_is_refused(client):
    assert client.get("/operator/status").status_code == 401
    assert _status(client, f"Basic {TOKEN}") == 401
