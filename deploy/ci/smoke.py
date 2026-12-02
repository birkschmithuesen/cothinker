"""CI checks of the running compose stack, run on the CI runner, outside
the containers (.github/workflows/compose.yml). Stdlib only.

    python3 deploy/ci/smoke.py demo  --stage URL --docs URL --started-at EPOCH --budget 120
    python3 deploy/ci/smoke.py agent --stage URL --token T --fake-llm URL --budget 600

`demo`: the stage shows the invented meeting progressing -- its content
fingerprint (`/parts` `mark`) changes at least once after the first answer
and it carries a headline, a mirror line or a decision -- no later than
`--budget` seconds after `--started-at` (the moment `docker compose up`
began, image build included), and `--docs` answers 200 with the Swagger
page. Without `--token` the stage token is read from the stage's start
banner in `docker compose logs stage` (a clean checkout has no `.env`).

`agent`: the stage's mirror line is `AGENT_MARKER`, which only the fake
OpenAI-compatible server answers (tests/fake_openai.py) and the recorded
demo answers never contain, and that server counted at least one chat
completion -- so the proposal came through the Hermes agent.

No existing tool because: the check reads the stage's own poll endpoint
and its fingerprint rule; a curl/jq loop in YAML cannot be unit-tested.
"""
from __future__ import annotations

import argparse
import json
import re
import shlex
import subprocess
import sys
import time
import urllib.request
from typing import Callable

AGENT_MARKER = "Proposal through the agent API"
BANNER = re.compile(r"Open the stage: \S+?\?t=(\S+)")
CONTENT_KEYS = ("headline", "mirror", "decisions")


def token_from_logs(text: str) -> str | None:
    found = BANNER.findall(text)
    return found[-1] if found else None


def stage_updated(first: dict | None, now: dict) -> bool:
    return (first is not None and now.get("mark") != first.get("mark")
            and any(now.get(k) for k in CONTENT_KEYS))


def agent_proposal(parts: dict) -> bool:
    return parts.get("mirror") == AGENT_MARKER


def _get_json(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=5) as r:
        return json.loads(r.read())


def _get_text(url: str) -> tuple[int, str]:
    with urllib.request.urlopen(url, timeout=5) as r:
        return r.status, r.read().decode("utf-8", "replace")


def wait_for(probe: Callable[[], object], deadline: float, *,
             clock: Callable[[], float] = time.time, every: float = 1.0):
    """Calls `probe()` until it returns something truthy or `deadline`
    (an epoch second) passes; exceptions count as "not yet"."""
    while clock() <= deadline:
        try:
            result = probe()
        except (OSError, ValueError):
            result = None
        if result:
            return result
        time.sleep(every)
    return None


def _logs(command: str) -> str:
    out = subprocess.run(shlex.split(command), capture_output=True, text=True, check=False)
    return out.stdout + out.stderr


def run_demo(a, *, clock=time.time, logs=_logs, get_json=_get_json, get_text=_get_text) -> int:
    deadline = a.started_at + a.budget
    token = a.token or wait_for(lambda: token_from_logs(logs(a.logs_command)), deadline, clock=clock)
    if not token:
        print(f"FAIL demo: no stage banner in `{a.logs_command}` within {a.budget:.0f}s")
        return 1
    parts_url = f"{a.stage.rstrip('/')}/parts?t={token}"
    first: dict = {}

    def probe():
        now = get_json(parts_url)
        if not first:
            first.update(now)
            return None
        return now if stage_updated(first, now) else None

    if not wait_for(probe, deadline, clock=clock):
        print(f"FAIL demo: no stage update within {a.budget:.0f}s of `docker compose up`")
        return 1
    elapsed = clock() - a.started_at
    status, body = get_text(a.docs)
    if status != 200 or "swagger" not in body.lower():
        print(f"FAIL demo: {a.docs} answered {status} without the Swagger page")
        return 1
    print(f"PASS demo: stage update {elapsed:.0f}s after `docker compose up` "
          f"(budget {a.budget:.0f}s); {a.docs} 200")
    return 0


def run_agent(a, *, clock=time.time, get_json=_get_json) -> int:
    deadline = clock() + a.budget
    parts_url = f"{a.stage.rstrip('/')}/parts?t={a.token}"
    if not wait_for(lambda: agent_proposal(get_json(parts_url)), deadline, clock=clock):
        print(f"FAIL agent: the stage never showed {AGENT_MARKER!r} within {a.budget:.0f}s")
        return 1
    count = get_json(f"{a.fake_llm.rstrip('/')}/requests").get("chat_completions", 0)
    if count < 1:
        print("FAIL agent: the fake OpenAI-compatible server was never asked")
        return 1
    print(f"PASS agent: stage proposal through the Hermes agent ({count} chat completions)")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="deploy/ci/smoke.py")
    sub = ap.add_subparsers(dest="check", required=True)
    demo = sub.add_parser("demo")
    demo.add_argument("--stage", required=True)
    demo.add_argument("--docs", required=True)
    demo.add_argument("--started-at", type=float, required=True)
    demo.add_argument("--budget", type=float, default=120.0)
    demo.add_argument("--token", default="")
    demo.add_argument("--logs-command", default="docker compose logs --no-color stage")
    agent = sub.add_parser("agent")
    agent.add_argument("--stage", required=True)
    agent.add_argument("--token", required=True)
    agent.add_argument("--fake-llm", required=True)
    agent.add_argument("--budget", type=float, default=600.0)
    a = ap.parse_args(argv)
    return run_demo(a) if a.check == "demo" else run_agent(a)


if __name__ == "__main__":
    sys.exit(main())
