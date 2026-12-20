"""Surface API contract (ADR 0022 level 2): the surface conformance check of
ADR 0019 point 4 (issue #142); behaviour: docs/architecture/target.md §2.3 and
docs/surface-contract.md.

A subject is a surface, given as a path to its `index.html` (the same value
`python -m surfaces.contract.check --surface` takes). The tiny good reference
surface must pass every check, and a deliberately broken one must fail with
the right reason -- the mutation proof the acceptance criteria ask for.
Outside surfaces: `COTHINKER_CONTRACT_SURFACE=<path to index.html>`
(docs/contract-tests.md).
"""
from __future__ import annotations

from pathlib import Path

from surfaces.contract.check import run_check

CONTRACT_API = "surface"
REPO_ROOT = Path(__file__).resolve().parents[3]
MINIMAL_SURFACE = REPO_ROOT / "surfaces" / "contract" / "examples" / "minimal" / "index.html"
BROKEN_SURFACE = Path(__file__).resolve().parent / "broken_surface" / "index.html"
BUILTIN_SUBJECTS = {"minimal": MINIMAL_SURFACE}


def resolve_outside(value: str) -> str:
    return value


def test_the_surface_passes_every_check(subject, tmp_path):
    report = run_check(str(subject), scenario="meeting", out=tmp_path)

    failed = [check for check in report.checks if not check.passed]
    assert not failed, f"unexpected failures: {failed}"
    assert report.passed

    report_path = tmp_path / "report.json"
    assert report_path.exists()
    screenshots = list(tmp_path.glob("*.png"))
    assert screenshots, "expected at least one per-intent screenshot"


def test_broken_example_fails_with_the_extra_host_reason(tmp_path):
    report = run_check(str(BROKEN_SURFACE), scenario="meeting", out=tmp_path)

    assert not report.passed
    network_failures = [
        check for check in report.checks
        if not check.passed and "example.invalid" in check.reason
    ]
    assert network_failures, [c.to_dict() for c in report.checks]


def test_broken_example_fails_with_the_outside_contract_path_reason(tmp_path):
    report = run_check(str(BROKEN_SURFACE), scenario="meeting", out=tmp_path)

    assert not report.passed
    path_failures = [
        check for check in report.checks
        if not check.passed and "redoc" in check.reason
    ]
    assert path_failures, [c.to_dict() for c in report.checks]


def test_the_intent_wait_has_headroom_for_a_loaded_runner():
    """The wait is a bound on a condition (all intents arrived), not a pace.

    A short bound failed once on a loaded CI runner with "only 18 of 21
    intents arrived"; the loop exits as soon as every intent is in, so a
    generous bound costs nothing on a healthy run.
    """
    from surfaces.contract import check

    assert check.EVENT_TIMEOUT_S >= 45.0


def test_a_slow_browser_start_still_sees_every_intent(tmp_path):
    """The page's event stream connects 5 s after the fixture replay began;
    the early intents must still reach it."""
    report = run_check(str(MINIMAL_SURFACE), scenario="meeting", out=tmp_path, browser_start_delay_s=5.0)

    failed = [check for check in report.checks if not check.passed]
    assert not failed, f"unexpected failures: {failed}"


def test_dropping_one_intent_still_fails_the_check(tmp_path, monkeypatch):
    from surfaces.contract import check

    real_build = check._build_app_from_frames

    def build_dropping_one(frames):
        for frame in frames:
            if frame.view_intents:
                frame.view_intents = frame.view_intents[:-1]
                break
        return real_build(frames)

    monkeypatch.setattr(check, "_build_app_from_frames", build_dropping_one)
    monkeypatch.setattr(check, "EVENT_TIMEOUT_S", 3.0)

    report = run_check(str(MINIMAL_SURFACE), scenario="meeting", out=tmp_path)

    assert not report.passed
    assert any("intents arrived" in check_.reason for check_ in report.checks if not check_.passed), \
        [c.to_dict() for c in report.checks]
