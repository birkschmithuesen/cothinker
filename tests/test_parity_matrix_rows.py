"""Rows the issue names must exist, and each surface has its expected size (design section 4.3)."""
import pytest

from tools.parity import matrix

DOC = matrix.load()
IDS = {r["id"] for r in DOC["rows"]}
MINIMUM = {"phone": 45, "tdesk": 12, "odesk": 30}

NAMED = {
    "phone": ["M-phone-mic-resume-suspended", "M-phone-mic-resume-busy", "M-phone-mic-resume-blocked",
              "M-phone-login-mic-allowed", "M-phone-login-mic-blocked", "M-phone-login-mic-busy",
              "M-phone-turn-pass-on", "M-phone-turn-not-recognised", "M-phone-seat-taken-busy",
              "M-phone-seat-taken-reclaimed", "M-phone-seat-taken-released", "M-phone-panel-vorstellen"],
    "tdesk": ["M-tdesk-phase-bar", "M-tdesk-timer-over", "M-tdesk-stt-fallback"],
    "odesk": ["M-odesk-mic-gate-dash", "M-odesk-mic-gate-ok", "M-odesk-mic-gate-blocked",
              "M-odesk-mic-gate-override", "M-odesk-force-start", "M-odesk-alert-mic-missing-amber",
              "M-odesk-alert-mic-speaking-red", "M-odesk-alert-turn-stuck", "M-odesk-pass-due",
              "M-odesk-alert-seat-conflict", "M-odesk-vorstellen-skip"],
}


@pytest.mark.parametrize("surface, minimum", sorted(MINIMUM.items()))
def test_surface_has_rows(surface, minimum):
    assert sum(1 for r in DOC["rows"] if r["surface"] == surface) >= minimum


@pytest.mark.parametrize("surface", sorted(NAMED))
def test_named_rows_exist(surface):
    assert [i for i in NAMED[surface] if i not in IDS] == []


def test_matrix_still_valid():
    assert matrix.validate(DOC) == set()
