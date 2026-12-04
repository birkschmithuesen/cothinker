"""The CI checks of the compose stack (deploy/ci/smoke.py, deploy/ci/digests.py),
proved here against fakes; the real runs are the jobs of
.github/workflows/compose.yml."""
from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

import yaml

from deploy.ci import digests, smoke

REPO = Path(__file__).resolve().parents[1]
GOOD = "sha256:" + "b" * 64


def test_the_token_is_read_from_the_last_stage_banner():
    logs = ("stage-1  | CoThinker is running. Open the stage: http://localhost:8020/?t=old\n"
            "stage-1  | CoThinker is running. Open the stage: http://localhost:8020/?t=Ab-9_x\n")
    assert smoke.token_from_logs(logs) == "Ab-9_x"
    assert smoke.token_from_logs("nothing here") is None


def test_a_stage_update_needs_a_new_mark_and_content():
    first = {"mark": "a", "headline": ""}
    assert not smoke.stage_updated(None, {"mark": "b", "headline": "H"})
    assert not smoke.stage_updated(first, {"mark": "a", "headline": "H"})
    assert not smoke.stage_updated(first, {"mark": "b", "headline": "", "mirror": "", "decisions": []})
    assert smoke.stage_updated(first, {"mark": "b", "headline": "H"})


class _Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        self.t += 1.0
        return self.t


def _demo_args(**kw):
    base = dict(stage="http://s", docs="http://d/docs", started_at=1000.0, budget=120.0,
                token="", logs_command="docker compose logs --no-color stage")
    base.update(kw)
    return argparse.Namespace(**base)


def test_demo_passes_on_an_update_within_budget(capsys, monkeypatch):
    monkeypatch.setattr(smoke.time, "sleep", lambda s: None)
    marks = iter([{"mark": "a"}, {"mark": "a"}, {"mark": "b", "headline": "Reading weekend"}])
    code = smoke.run_demo(_demo_args(), clock=_Clock(),
                          logs=lambda cmd: "Open the stage: http://localhost:8020/?t=tok",
                          get_json=lambda url: next(marks),
                          get_text=lambda url: (200, "<title>Swagger UI</title>"))
    assert code == 0
    assert "PASS demo" in capsys.readouterr().out


def test_demo_fails_when_nothing_changes_before_the_budget(capsys, monkeypatch):
    monkeypatch.setattr(smoke.time, "sleep", lambda s: None)
    code = smoke.run_demo(_demo_args(token="tok", budget=5.0), clock=_Clock(),
                          get_json=lambda url: {"mark": "a", "headline": "H"},
                          get_text=lambda url: (200, "swagger"))
    assert code == 1
    assert "no stage update within 5s" in capsys.readouterr().out


def test_demo_fails_without_the_docs_page(capsys):
    marks = iter([{"mark": "a"}, {"mark": "b", "mirror": "M"}])
    code = smoke.run_demo(_demo_args(token="tok"), clock=_Clock(),
                          get_json=lambda url: next(marks),
                          get_text=lambda url: (404, "not found"))
    assert code == 1


def test_agent_needs_the_marker_on_stage_and_a_counted_completion(capsys, monkeypatch):
    monkeypatch.setattr(smoke.time, "sleep", lambda s: None)
    args = argparse.Namespace(stage="http://s", token="t", fake_llm="http://f", budget=10.0)

    def get(url):
        return {"chat_completions": 2} if url.endswith("/requests") else {"mirror": smoke.AGENT_MARKER}

    assert smoke.run_agent(args, clock=_Clock(), get_json=get) == 0

    def never_asked(url):
        return {"chat_completions": 0} if url.endswith("/requests") else {"mirror": smoke.AGENT_MARKER}

    assert smoke.run_agent(args, clock=_Clock(), get_json=never_asked) == 1


def test_the_smoke_check_looks_for_the_fake_models_marker():
    import sys
    sys.path.insert(0, str(REPO / "tests"))
    import fake_openai
    assert smoke.AGENT_MARKER == fake_openai.MARKER


def test_digests_pass_when_every_pin_matches_its_tag():
    assert digests.check([f"repo/x:1@{GOOD}"], lambda ref: GOOD) == []


def test_a_wrong_or_placeholder_digest_fails_with_the_real_one():
    placeholder = "sha256:" + "0" * 64
    [problem] = digests.check([f"ghcr.io/jitsi/web:stable-11509-1@{placeholder}"], lambda ref: GOOD)
    assert problem == (f"ghcr.io/jitsi/web:stable-11509-1: pinned {placeholder}, "
                       f"the tag resolves to {GOOD}")


def test_a_tag_that_cannot_be_inspected_fails():
    def broken(ref):
        raise subprocess.CalledProcessError(1, ["docker"])
    assert digests.check([f"repo/x:1@{GOOD}"], broken) == ["repo/x:1: cannot be inspected (CalledProcessError)"]


def test_digests_main_checks_every_pin_of_compose_and_dockerfile():
    seen = []
    digests.main(resolve=lambda ref: seen.append(ref) or GOOD)
    assert "python:3.11-slim" in seen and "nousresearch/hermes-agent:v0.23.6" in seen
    assert {"ghcr.io/jitsi/web:stable-11509-1", "ghcr.io/jitsi/jvb:stable-11509-1"} <= set(seen)


def test_the_workflow_runs_every_check_this_plan_relies_on():
    wf = yaml.safe_load((REPO / ".github" / "workflows" / "compose.yml").read_text(encoding="utf-8"))
    jobs = wf["jobs"]
    assert {"demo", "agent-fake-llm", "digests", "profiles", "stt-engines"} <= set(jobs)
    text = (REPO / ".github" / "workflows" / "compose.yml").read_text(encoding="utf-8")
    assert "deploy/ci/smoke.py demo" in text and "--budget 120" in text
    assert "deploy/ci/smoke.py agent" in text and "deploy/ci/compose.fake-llm.yml" in text
    assert "deploy/ci/digests.py" in text
    for job in jobs.values():
        for step in job["steps"]:
            uses = step.get("uses", "")
            assert not uses or "@" in uses and len(uses.split("@")[1].split()[0]) == 40, uses


def test_the_hermes_port_check_lists_host_bindings_of_the_container():
    """`compose port` prints ':0' for an exposed, unpublished port, so it can
    not prove the agent API is unpublished; `docker port` lists real bindings."""
    wf = yaml.safe_load((REPO / ".github" / "workflows" / "compose.yml").read_text(encoding="utf-8"))
    runs = [s["run"] for s in wf["jobs"]["agent-fake-llm"]["steps"] if "run" in s]
    check = [r for r in runs if "docker port" in r or " port hermes" in r]
    assert check, "the hermes port check is gone"
    for r in check:
        assert "docker port" in r and " port hermes" not in r
        assert "ps -q hermes" in r
        assert "test -n" in r, "an absent container must fail, not pass vacuously"
