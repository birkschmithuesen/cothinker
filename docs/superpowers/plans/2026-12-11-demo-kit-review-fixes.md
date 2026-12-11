# Demo kit review fixes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix four independent defects in the public demo kit (`demo/`): the participant's stats wait that never reads the CDP socket, `demo.sh` literals that block a second instance, the fixture preflight probing a route the contract app lacks, and the e2e wake line's misheard greeting.

**Architecture:** Four self-contained tasks on disjoint files, one commit each, so each can become its own issue, branch and pull request. Design and the reasoning behind each choice: `docs/superpowers/specs/2026-12-11-demo-kit-review-fixes-design.md`.

**Tech Stack:** Python 3.11 + pytest, bash, FastAPI `TestClient`, `websocket-client`.

## Global Constraints

- English everywhere: code, comments, docs, commit messages (`AGENTS.md` rule 8).
- No deployment details anywhere: no host names, IPs, server names, tokens, internal task ids, host paths (`tools/publish_check.py`).
- Every commit: author, committer and `Signed-off-by:` exactly `Robo <8000653+birkschmithuesen@users.noreply.github.com>`, via
  `env -u GIT_AUTHOR_NAME -u GIT_AUTHOR_EMAIL -u GIT_COMMITTER_NAME -u GIT_COMMITTER_EMAIL git -c user.name=Robo -c user.email=8000653+birkschmithuesen@users.noreply.github.com commit -s ...`.
  No `Co-Authored-By:` trailer.
- Defaults stay identical to today: an existing install sees no behaviour change.
- Do not rename any file under `demo/systemd/`; do not touch `tests/test_demo_unit_flags.py`.
- Do not change ADR 0020 or any other ADR.
- Do not touch `stt/`.
- Targeted tests per task: `python3 -m pytest -q <test file>`.
- Code block convention: the first line `# <repo path> (<mode>)` names the file and the edit (new / append / replace lines a-b). It is a marker, not file content — do not copy it. Line numbers refer to the base commit `62af6e05`; when an earlier edit in the same file shifted them, find the block by the quoted old text.

---

### Task 1: `participant.py` — drain the socket while waiting for the iframe's stats context

**Files:**
- Modify: `demo/acceptance/participant.py:97-109` (`find_iframe_context`, add `pump`)
- Modify: `demo/acceptance/participant.py` after line 124 (new module functions)
- Modify: `demo/acceptance/participant.py:207-232` (`main()` stats block)
- Test: `tests/test_demo_acceptance.py` (append)

**Interfaces:**
- Produces: `Cdp.pump() -> None`; `Cdp.find_iframe_context(frame_id: str) -> int | None` (newest live default context); `PCS_READY_EXPR: str`; `jitsi_frame_id(cdp: Cdp) -> str | None`; `wait_stats_context(cdp: Cdp, timeout: float, *, sleep=time.sleep, clock=time.time) -> int | None`.
- Unchanged: CLI flags, `--stats-timeout` default 15, the message `FAIL: no RTCPeerConnection appeared for stats`, exit code 1, the join wait loop (lines 193-199).

- [ ] **Step 1: Write the tests**

```python
# tests/test_demo_acceptance.py (append)


# --------------------------------------------------------------------------
# participant.py: waiting for the Jitsi iframe's execution context
# --------------------------------------------------------------------------


def _created(ctx_id, frame_id, default=True):
    return {"method": "Runtime.executionContextCreated",
            "params": {"context": {"id": ctx_id, "auxData": {
                "frameId": frame_id, "isDefault": default}}}}


def _destroyed(ctx_id):
    return {"method": "Runtime.executionContextDestroyed",
            "params": {"executionContextId": ctx_id}}


_CLEARED = {"method": "Runtime.executionContextsCleared", "params": {}}


class _FakeCdpSocket:
    """A CDP websocket stand-in. Answers every request in order; holds
    `later` events back until `release_after` requests were sent, then
    queues them ahead of that request's reply -- the way Chrome interleaves
    events and replies on one socket. Contexts in `pcs` report a peer
    connection; contexts in `dead` answer like a torn-down frame."""

    def __init__(self, pending=(), later=(), release_after=0, pcs=(), dead=()):
        self.inbox = [json.dumps(e) for e in pending]
        self.later = list(later)
        self.release_after = release_after
        self.pcs, self.dead = set(pcs), set(dead)
        self.sent = []
        self.reads = 0

    def send(self, raw):
        msg = json.loads(raw)
        self.sent.append(msg)
        if self.later and len(self.sent) >= self.release_after:
            self.inbox += [json.dumps(e) for e in self.later]
            self.later = []
        self.inbox.append(json.dumps({"id": msg["id"], **self._answer(msg)}))

    def recv(self):
        self.reads += 1
        return self.inbox.pop(0)

    def _answer(self, msg):
        method, params = msg["method"], msg.get("params", {})
        if method == "Page.getFrameTree":
            return {"result": {"frameTree": {
                "frame": {"id": "TOP"},
                "childFrames": [{"frame": {"id": "JITSI"}}]}}}
        if method == "Runtime.evaluate" and "contextId" in params:
            ctx = params["contextId"]
            if ctx in self.dead:
                return {"error": {"code": -32000, "message":
                                  "Cannot find context with specified id"}}
            return {"result": {"result": {"type": "boolean",
                                          "value": ctx in self.pcs}}}
        if method == "Runtime.evaluate":
            return {"result": {"result": {"type": "number", "value": 1}}}
        return {"result": {}}


class _Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += s


def _cdp(monkeypatch, sock):
    p = _load("participant")
    monkeypatch.setattr(p.websocket, "create_connection",
                        lambda url, timeout=None: sock)
    return p, p.Cdp("ws://fake")


def test_find_iframe_context_alone_never_reads_the_socket(monkeypatch):
    """Characterization of the old wait loop: an event still waiting on
    the socket is invisible to find_iframe_context(), however often it is
    asked -- a loop of only that plus sleep() can never see it."""
    pytest.importorskip("websocket")
    sock = _FakeCdpSocket(pending=[_created(7, "JITSI")])
    _, cdp = _cdp(monkeypatch, sock)
    for _ in range(3):
        assert cdp.find_iframe_context("JITSI") is None
    assert sock.reads == 0


def test_pump_reads_pending_events(monkeypatch):
    pytest.importorskip("websocket")
    sock = _FakeCdpSocket(pending=[_created(7, "JITSI")])
    _, cdp = _cdp(monkeypatch, sock)
    cdp.pump()
    assert cdp.find_iframe_context("JITSI") == 7


def test_find_iframe_context_takes_the_newest_live_default_context(monkeypatch):
    pytest.importorskip("websocket")
    _, cdp = _cdp(monkeypatch, _FakeCdpSocket())
    cdp.events = [_created(7, "JITSI"), _created(9, "JITSI")]
    assert cdp.find_iframe_context("JITSI") == 9
    cdp.events = [_created(7, "JITSI"), _destroyed(7)]
    assert cdp.find_iframe_context("JITSI") is None
    cdp.events = [_created(7, "JITSI"), _CLEARED]
    assert cdp.find_iframe_context("JITSI") is None
    cdp.events = [_created(7, "JITSI"), _created(8, "JITSI", default=False)]
    assert cdp.find_iframe_context("JITSI") == 7
    cdp.events = [_created(7, "OTHER")]
    assert cdp.find_iframe_context("JITSI") is None


def test_wait_stats_context_pumps_until_the_iframe_context_arrives(monkeypatch):
    """The context event is not there when the wait starts; it arrives
    only after a few requests. The wait must keep reading the socket."""
    pytest.importorskip("websocket")
    sock = _FakeCdpSocket(later=[_created(7, "JITSI")], release_after=5,
                          pcs={7})
    p, cdp = _cdp(monkeypatch, sock)
    assert cdp.events == []
    clock = _Clock()
    assert p.wait_stats_context(cdp, 15, sleep=clock.sleep, clock=clock) == 7
    assert clock.t == 1.0  # two rounds without the event, found in the third


def test_wait_stats_context_follows_a_replaced_iframe(monkeypatch):
    """Jitsi replaces its iframe: the first context is gone by the time it
    is evaluated in (CDP error), a newer one arrives later. The error is
    'not ready yet', not a crash; the newer context wins."""
    pytest.importorskip("websocket")
    sock = _FakeCdpSocket(pending=[_created(7, "JITSI")],
                          later=[_created(9, "JITSI")], release_after=4,
                          pcs={9}, dead={7})
    p, cdp = _cdp(monkeypatch, sock)
    clock = _Clock()
    assert p.wait_stats_context(cdp, 15, sleep=clock.sleep, clock=clock) == 9


def test_wait_stats_context_gives_up_at_the_deadline(monkeypatch):
    pytest.importorskip("websocket")
    p, cdp = _cdp(monkeypatch, _FakeCdpSocket())
    clock = _Clock()
    assert p.wait_stats_context(cdp, 2, sleep=clock.sleep, clock=clock) is None
    assert 2.0 <= clock.t <= 2.5
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python3 -m pytest -q tests/test_demo_acceptance.py`
Expected: `test_find_iframe_context_alone_never_reads_the_socket` PASSES (characterization). `test_pump_reads_pending_events` fails with `AttributeError: 'Cdp' object has no attribute 'pump'`; the `wait_stats_context` tests fail with `AttributeError: module 'participant' has no attribute 'wait_stats_context'`; `test_find_iframe_context_takes_the_newest_live_default_context` fails on `assert 7 == 9`.

- [ ] **Step 3: Replace `find_iframe_context` and add `pump`**

```python
# demo/acceptance/participant.py (replace lines 97-109)
    def pump(self) -> None:
        """Read every event that has arrived so far into `self.events`.

        CDP has no "read pending events" request and this class has no
        reader thread: the socket is only read while call() waits for its
        reply. A cheap throwaway call (evaluate `1` in the top page) makes
        that wait run; every event queued ahead of its reply is stashed."""
        self.call("Runtime.evaluate", expression="1", returnByValue=True)

    def find_iframe_context(self, frame_id: str) -> int | None:
        """The id of the given frame's newest live default-world execution
        context, from the events seen so far (Runtime.enable() must have
        run). A page's own window and its iframe's window are separate
        contexts -- RTCPeerConnection.getStats() must run in the iframe's,
        since that is where Jitsi actually creates the connection.

        A pure lookup with no socket I/O: pump() first to see events that
        arrived since the last call(). Newest, not first: Jitsi navigates
        its iframe (lobby page, then the conference), and each navigation
        destroys the frame's context and creates a new one."""
        found = None
        for ev in self.events:
            method = ev.get("method")
            params = ev.get("params", {})
            if method == "Runtime.executionContextCreated":
                ctx = params["context"]
                aux = ctx.get("auxData", {})
                if aux.get("frameId") == frame_id and aux.get("isDefault", True):
                    found = ctx["id"]
            elif method == "Runtime.executionContextDestroyed":
                if params.get("executionContextId") == found:
                    found = None
            elif method == "Runtime.executionContextsCleared":
                found = None
        return found
```

- [ ] **Step 4: Add the wait function after `wait_cdp()`**

Insert after the `wait_cdp()` function (after the line `    raise SystemExit("Chrome CDP did not come up")`), keeping two blank lines on each side:

```python
# demo/acceptance/participant.py (new, after wait_cdp(), base line 124)
PCS_READY_EXPR = "(window.__pcs || []).length > 0"


def jitsi_frame_id(cdp: Cdp) -> str | None:
    """The page's first child frame -- #jitsi holds exactly one, the Jitsi
    iframe. Read fresh every time: a replaced iframe can come back under a
    new frame id."""
    tree = cdp.call("Page.getFrameTree")
    children = tree.get("frameTree", {}).get("childFrames", [])
    return children[0]["frame"]["id"] if children else None


def wait_stats_context(cdp: Cdp, timeout: float, *, sleep=time.sleep,
                       clock=time.time) -> int | None:
    """The execution context id of the Jitsi iframe once its window holds
    at least one RTCPeerConnection, or None after `timeout` seconds.

    Every round reads the socket (pump), re-reads the frame tree and
    resolves the frame's newest context again, so a context event that
    arrives after the wait started is seen, and an iframe Jitsi replaced
    mid-wait is followed instead of evaluated in after it is gone."""
    end = clock() + timeout
    while True:
        cdp.pump()
        frame_id = jitsi_frame_id(cdp)
        ctx_id = cdp.find_iframe_context(frame_id) if frame_id else None
        if ctx_id is not None:
            try:
                if cdp.eval(PCS_READY_EXPR, context_id=ctx_id):
                    return ctx_id
            except RuntimeError:
                # The context went away between lookup and evaluate (the
                # iframe was replaced): not ready yet, resolve it again.
                pass
        if clock() >= end:
            return None
        sleep(0.5)
```

- [ ] **Step 5: Use it in `main()`**

```python
# demo/acceptance/participant.py (replace base lines 207-232, from "if a.stats_out:" after the screenshot block through the second wait loop)
            if a.stats_out:
                # The RTCPeerConnection override lives in the iframe's own
                # window (that is where Jitsi actually runs), not the top
                # page's -- window.__pcs must be read from that frame's
                # execution context (wait_stats_context).
                ctx_id = wait_stats_context(cdp, a.stats_timeout)
                if ctx_id is None:
                    print("FAIL: no RTCPeerConnection appeared for stats",
                          file=sys.stderr)
                    return 1
```

The lines after it (`raw = cdp.eval(GATHER_STATS_SCRIPT, ...)` through the `print("stats written ...")`) stay as they are.

- [ ] **Step 6: Run the tests**

Run: `python3 -m pytest -q tests/test_demo_acceptance.py`
Expected: all pass.

Run: `python3 -m pytest -q tests/test_demo_acceptance_e2e.py`
Expected: all pass (e2e invokes participant.py as a subprocess; nothing there should change).

- [ ] **Step 7: Commit**

```bash
git add demo/acceptance/participant.py tests/test_demo_acceptance.py
env -u GIT_AUTHOR_NAME -u GIT_AUTHOR_EMAIL -u GIT_COMMITTER_NAME -u GIT_COMMITTER_EMAIL git -c user.name=Robo -c user.email=8000653+birkschmithuesen@users.noreply.github.com commit -s -m "fix(acceptance): keep reading CDP events while waiting for the stats context" -m "participant.py's stats wait only scanned the events already read; nothing read the socket while it slept, so a context event that arrived later was never seen, and a context Jitsi had replaced was still used. The wait now pumps the socket, re-reads the frame tree and takes the frame's newest live context every round, within the same --stats-timeout."
```

---

### Task 2: `demo.sh` — unit prefix, run dir and ports from `demo.env`

**Files:**
- Modify: `demo/demo.sh:9` (header comment), `demo/demo.sh:48-58`, `demo/demo.sh:74-75`
- Modify: `demo/README.md:40`, `demo/README.md:98-104`
- Test: `tests/test_demo_sh.py:83-89` (rewrite), append two tests

**Interfaces:**
- Produces (shell variables, all overridable from `demo.env` or the environment): `DEMO_UNIT_PREFIX` (default `cothinker-demo`), `DEMO_PORTS` (default `5051 5053 8020 8091 8092 9223`), `DEMO_STT_PORT` (default `5051`), `DEMO_CDP_PORT` (default `9223`); shell function `port_re "<ports>"` printing `:(p1|p2|…)\b`.

- [ ] **Step 1: Write the tests**

Add `import os` to the imports at the top of `tests/test_demo_sh.py`:

```python
# tests/test_demo_sh.py (replace lines 1-3)
import os
import re
import subprocess
from pathlib import Path
```

Replace the PORT_RE test (same two assertions, built by running the script's own lines):

```python
# tests/test_demo_sh.py (replace base lines 83-89)
def _demo_sh_snippet(*patterns):
    """The lines of demo.sh matching each multiline regex, joined."""
    text = (ROOT / "demo" / "demo.sh").read_text()
    out = []
    for pat in patterns:
        m = re.search(pat, text, re.M | re.S)
        assert m, "not found in demo.sh: " + pat
        out.append(m.group(0))
    return "\n".join(out) + "\n"


def _bash(script, **env):
    r = subprocess.run(["bash", "-c", script],
                       env={"PATH": os.environ["PATH"], **env},
                       capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return r.stdout


def test_port_re_matches_contract_but_not_contract_fixtures():
    script = _demo_sh_snippet(r"^DEMO_PORTS=.*?$", r"^port_re\(\) \{.*?^\}$")
    port_re = _bash(script + 'port_re "$DEMO_PORTS"\n')
    assert re.search(port_re, ":8092")
    assert not re.search(port_re, ":8093")


def test_run_dir_follows_the_unit_prefix():
    script = _demo_sh_snippet(r"^DEMO_UNIT_PREFIX=.*?$", r"^RUN_DIR=.*?$")
    script += 'echo "$RUN_DIR"\n'
    assert _bash(script, XDG_RUNTIME_DIR="/rt").strip() == "/rt/cothinker-demo"
    assert _bash(script, XDG_RUNTIME_DIR="/rt",
                 DEMO_UNIT_PREFIX="cothinker-generic").strip() == "/rt/cothinker-generic"
```

Append the end-to-end `status` test:

```python
# tests/test_demo_sh.py (append)


def _fake_command(bin_dir, name, body):
    p = bin_dir / name
    p.write_text("#!/bin/sh\n" + body)
    p.chmod(0o755)


def test_status_follows_unit_prefix_and_ports_from_demo_env(tmp_path):
    """A second instance needs only its own demo.env: units, the STT probe
    and the listener list follow it, with no patched copy of demo.sh."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "calls.log"
    _fake_command(bin_dir, "systemctl",
                  'echo "systemctl $*" >>"%s"\necho inactive\nexit 3\n' % log)
    _fake_command(bin_dir, "curl", 'echo "curl $*" >>"%s"\nexit 7\n' % log)
    _fake_command(bin_dir, "ss",
                  "printf 'LISTEN 0 128 127.0.0.1:7051 0.0.0.0:*\\n"
                  "LISTEN 0 128 127.0.0.1:8092 0.0.0.0:*\\n'\n")
    demo_env = tmp_path / "demo.env"
    env_text = (
        "DEMO_HOME=%s\nJITSI_DIR=%s\nDEMO_UNITS=\"stt contract\"\n"
        "DEMO_UNIT_PREFIX=cothinker-generic\nDEMO_PORTS=\"7051 7092\"\n"  # pragma: allowlist secret
        "DEMO_STT_PORT=7051\n" % (tmp_path, tmp_path))
    demo_env.write_text(env_text)
    r = subprocess.run(
        ["bash", SH, "status"], capture_output=True, text=True, timeout=30,
        env={"PATH": "%s:%s" % (bin_dir, os.environ["PATH"]),
             "HOME": str(tmp_path), "DEMO_ENV": str(demo_env),
             "XDG_RUNTIME_DIR": str(tmp_path / "run")})
    assert r.returncode == 0, r.stderr
    calls = log.read_text()
    assert "is-active cothinker-generic-stt.service" in calls
    assert "is-active cothinker-generic-contract.service" in calls
    assert "cothinker-demo-" not in calls
    assert "http://127.0.0.1:7051/status" in calls
    listening = r.stdout.split("listening:", 1)[1]
    assert "127.0.0.1:7051" in listening
    assert "8092" not in listening
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python3 -m pytest -q tests/test_demo_sh.py`
Expected: `test_port_re_matches_contract_but_not_contract_fixtures` and `test_run_dir_follows_the_unit_prefix` fail with `not found in demo.sh: ^DEMO_PORTS=...` / `^DEMO_UNIT_PREFIX=...`; `test_status_follows_unit_prefix_and_ports_from_demo_env` fails on `is-active cothinker-generic-stt.service`. All other tests in the file pass.

- [ ] **Step 3: Header comment**

```bash
# demo/demo.sh (replace line 9)
# (KEY=value lines): DEMO_HOME, JITSI_DIR, optional DEMO_REPO, DEMO_UNITS,
# DEMO_UNIT_PREFIX, DEMO_PORTS, DEMO_STT_PORT, DEMO_CDP_PORT (demo/README.md).
```

- [ ] **Step 4: Variables, `port_re`, `unit()`**

```bash
# demo/demo.sh (replace base lines 48-58, from DEMO_UNITS= through unit())
DEMO_UNITS=${DEMO_UNITS:-"session stage stt chrome tap consumer contract"}
# Unit-name prefix and run-dir name: a second instance on the same host sets
# its own (and installs its own unit files) instead of patching this script.
DEMO_UNIT_PREFIX=${DEMO_UNIT_PREFIX:-cothinker-demo}
JITSI_WEB=${JITSI_WEB:-http://127.0.0.1:8000/}
RUN_DIR=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/${DEMO_UNIT_PREFIX}
LOG_DIR=$DEMO_HOME/logs
# The ports `status` lists and `stop` checks for leftovers.
# 8092 is the contract unit (DEMO_UNITS, stopped with the rest); 8093 is
# contract-fixtures, which runs always and is never started/stopped here --
# it must stay out of DEMO_PORTS or `stop` would wrongly flag it as leaking.
DEMO_PORTS=${DEMO_PORTS:-"5051 5053 8020 8091 8092 9223"}
DEMO_STT_PORT=${DEMO_STT_PORT:-5051}
DEMO_CDP_PORT=${DEMO_CDP_PORT:-9223}
port_re() { # "5051 5053" -> ':(5051|5053)\b' (extra spaces are harmless)
  local p re=""
  for p in $1; do re="${re:+$re|}$p"; done
  printf ':(%s)\\b' "$re"
}
PORT_RE=$(port_re "$DEMO_PORTS")

fail=0
unit() { echo "${DEMO_UNIT_PREFIX}-$1.service"; }
```

- [ ] **Step 5: Health checks**

```bash
# demo/demo.sh (replace base lines 74-75)
stt_up() { curl -sf -o /dev/null "http://127.0.0.1:$DEMO_STT_PORT/status"; }
cdp_up() { curl -sf -o /dev/null "http://127.0.0.1:$DEMO_CDP_PORT/json/version"; }
```

- [ ] **Step 6: Run the tests**

Run: `python3 -m pytest -q tests/test_demo_sh.py tests/test_demo_unit_flags.py`
Expected: all pass (including `test_syntax`, `test_start_keeps_run_env_while_stt_runs`, `test_consumer_service_points_at_the_same_pointer_file_contract_env_names`, `test_start_writes_the_acceptance_start_marker`, all unchanged).

- [ ] **Step 7: README**

```markdown
# demo/README.md (replace lines 40-41)
`start` writes `$XDG_RUNTIME_DIR/cothinker-demo/run.env` (the directory is
named after `DEMO_UNIT_PREFIX`; one run timestamp shared by STT and tap,
because the per-track sidecar path embeds it),
```

```markdown
# demo/README.md (replace base lines 98-104)
`~/.config/cothinker-demo/demo.env` (not secret, `KEY=value` lines only;
read by `demo.sh` and the units): `DEMO_HOME`, `JITSI_DIR`, `DEMO_DOMAIN`,
`DEMO_ROOM`, `DEMO_PUBLIC_URL` (https origin of the link), `HERMES_PYTHONPATH`;
optional: `DEMO_REPO`, `DEMO_UNITS`, `DEMO_UNIT_PREFIX` (default
`cothinker-demo`: `demo.sh` drives the units `<prefix>-<name>.service` and
keeps its run files in `$XDG_RUNTIME_DIR/<prefix>`), `DEMO_PORTS` (default
`5051 5053 8020 8091 8092 9223`: the ports `status` lists and `stop` checks
for leftovers; never 8093, contract-fixtures runs always), `DEMO_STT_PORT`
(default `5051`) and `DEMO_CDP_PORT` (default `9223`) for `start`'s checks --
a second instance on the same host sets these four instead of patching
`demo.sh` --, `JWT_ISS`, `ROBO_TTL_H`,
`CHROME_EXTRA_ARGS` (e.g. `--ignore-certificate-errors` while the
certificate is self-signed), `HERMES_PROFILE_DIR`, `LANE_MODEL`,
`LANE_PROVIDER`.
```

- [ ] **Step 8: Commit**

```bash
git add demo/demo.sh demo/README.md tests/test_demo_sh.py
env -u GIT_AUTHOR_NAME -u GIT_AUTHOR_EMAIL -u GIT_COMMITTER_NAME -u GIT_COMMITTER_EMAIL git -c user.name=Robo -c user.email=8000653+birkschmithuesen@users.noreply.github.com commit -s -m "feat(demo): unit prefix, run dir and ports of demo.sh come from demo.env" -m "demo.sh hard-coded the cothinker-demo unit prefix, its run directory, the port list it checks and the STT/CDP probe ports, so a second instance on the same host needed a patched copy. DEMO_UNIT_PREFIX, DEMO_PORTS, DEMO_STT_PORT and DEMO_CDP_PORT now set them, with today's values as defaults."
```

---

### Task 3: e2e preflight probes `/api-fixtures/snapshot`

Decision (spec, Finding 3): option (b). ADR 0020 treats `/api/` and `/api-fixtures/` as API bases (the `/api/` row lists `/api/snapshot`, `/api/events`, `/api/docs`); the live row already probes `/api/snapshot`. Adding a `/` route would change the contract's API shape and `openapi.json` only to satisfy a probe. ADR 0020 is not changed.

**Files:**
- Modify: `demo/acceptance/e2e.py:63`
- Modify: `docs/acceptance.md:67`
- Test: `tests/test_demo_acceptance_e2e.py` (append)

**Interfaces:**
- Produces: `e2e.DEFAULT_ROUTES["fixtures"] == "/api-fixtures/snapshot"`; preflight check name `preflight fixtures` unchanged.

- [ ] **Step 1: Write the tests**

```python
# tests/test_demo_acceptance_e2e.py (append)


# --------------------------------------------------------------------------
# Preflight rows of the surface contract name routes the app really serves
# --------------------------------------------------------------------------


def test_fixture_preflight_row_probes_the_snapshot_endpoint():
    assert e2e.DEFAULT_ROUTES["fixtures"] == "/api-fixtures/snapshot"


@pytest.mark.parametrize("name,mount", [("contract snapshot", "/api"),
                                        ("fixtures", "/api-fixtures")])
def test_contract_preflight_rows_hit_a_route_of_the_contract_app(name, mount):
    """The front proxy strips the mount (`/api`, `/api-fixtures`) and passes
    the rest to the contract app; that rest must be a route the app serves,
    or the row fails on every deployment regardless of the token gate."""
    from fastapi.testclient import TestClient

    from surfaces.contract.__main__ import build_app

    path = e2e.DEFAULT_ROUTES[name]
    assert path.startswith(mount + "/")
    with TestClient(build_app("meeting")) as client:
        assert client.get(path[len(mount):] + "?t=token").status_code == 200
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python3 -m pytest -q tests/test_demo_acceptance_e2e.py`
Expected: `test_fixture_preflight_row_probes_the_snapshot_endpoint` and `test_contract_preflight_rows_hit_a_route_of_the_contract_app[fixtures-/api-fixtures]` FAIL (`'/api-fixtures/'` != …; `404 == 200`); the `contract snapshot` case passes.

- [ ] **Step 3: Change the route**

```python
# demo/acceptance/e2e.py (replace line 63)
    "fixtures": "/api-fixtures/snapshot",
```

- [ ] **Step 4: Update the doc**

```markdown
# docs/acceptance.md (replace line 67)
   `/api-fixtures/snapshot`) answers 200 with the token and 404 without it; the TLS
```

- [ ] **Step 5: Run the tests**

Run: `python3 -m pytest -q tests/test_demo_acceptance_e2e.py tests/test_surface_contract_fixture_mode.py`
Expected: all pass.

- [ ] **Step 6: Commit**

```bash
git add demo/acceptance/e2e.py docs/acceptance.md tests/test_demo_acceptance_e2e.py
env -u GIT_AUTHOR_NAME -u GIT_AUTHOR_EMAIL -u GIT_COMMITTER_NAME -u GIT_COMMITTER_EMAIL git -c user.name=Robo -c user.email=8000653+birkschmithuesen@users.noreply.github.com commit -s -m "fix(acceptance): preflight the fixture contract at /api-fixtures/snapshot" -m "The contract app has no route at its bare root, so the preflight row for /api-fixtures/ got the app's own 404 on every deployment, token or not. It now probes the snapshot endpoint, the same way the live row probes /api/snapshot; ADR 0020 names /api-fixtures/ as the API base, which stays as it is."
```

---

### Task 4: e2e wake line greets with "Hallo"

**Files:**
- Modify: `demo/acceptance/e2e.py:110`
- Modify: `docs/acceptance.md:74-75`
- Test: `tests/test_demo_acceptance_e2e.py` (append)

**Interfaces:**
- Produces: `e2e.WAKE_LINE == "Hallo Robo, fass bitte kurz zusammen."`. Uses `shared.wake_word.WAKE_PHRASE_RE` (the default "hey robo" pattern, which already accepts `hallo`).

- [ ] **Step 1: Write the tests**

```python
# tests/test_demo_acceptance_e2e.py (append)


# --------------------------------------------------------------------------
# The spoken wake line
# --------------------------------------------------------------------------


def test_wake_line_greets_with_hallo_not_hey():
    """A synthesised "Hey" comes back from the recogniser as "High", which
    is no wake phrase; "Hallo" is heard as itself."""
    assert e2e.WAKE_LINE == "Hallo Robo, fass bitte kurz zusammen."


def test_wake_line_is_a_wake_phrase_the_pipeline_accepts():
    from shared.wake_word import WAKE_PHRASE_RE, strip_wake

    assert WAKE_PHRASE_RE.search(e2e.WAKE_LINE)
    assert strip_wake(e2e.WAKE_LINE).startswith("fass bitte kurz zusammen")
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python3 -m pytest -q tests/test_demo_acceptance_e2e.py`
Expected: `test_wake_line_greets_with_hallo_not_hey` FAILS; `test_wake_line_is_a_wake_phrase_the_pipeline_accepts` passes already ("Hey" matches too) and must keep passing.

- [ ] **Step 3: Change the line**

```python
# demo/acceptance/e2e.py (replace line 110)
# "Hallo", not "Hey": the recogniser hears a synthesised "Hey" as "High",
# which is no wake phrase. shared/wake_word.py accepts both greetings.
WAKE_LINE = "Hallo Robo, fass bitte kurz zusammen."
```

- [ ] **Step 4: Update the doc**

```markdown
# docs/acceptance.md (replace base lines 74-75)
   later), the isolated line "Hallo Robo, fass bitte kurz zusammen." spoken
   twice ("Hallo", not "Hey": the recogniser hears a synthesised "Hey" as
   "High"), one agenda-like line, one decision-like line. With `--tts piper`
```

- [ ] **Step 5: Check for stale copies of the line**

Run: `git grep -n "Hey Robo, fass bitte kurz zusammen."`
Expected: only `demo/acceptance/scenarios/d.yaml`, `demo/acceptance/scenarios/h.yaml` (and `j.yaml` with "… Robo, Ende.") — the scenario tool's own source texts, deliberately unchanged (spec, Finding 4, "Not changed, deliberately"). Nothing under `demo/acceptance/e2e.py` or `docs/acceptance.md` check 2.

- [ ] **Step 6: Run the tests**

Run: `python3 -m pytest -q tests/test_demo_acceptance_e2e.py tests/test_wake_phrase.py`
Expected: all pass, including `test_build_timeline_contains_the_wake_line_exactly_twice` unchanged.

- [ ] **Step 7: Commit**

```bash
git add demo/acceptance/e2e.py docs/acceptance.md tests/test_demo_acceptance_e2e.py
env -u GIT_AUTHOR_NAME -u GIT_AUTHOR_EMAIL -u GIT_COMMITTER_NAME -u GIT_COMMITTER_EMAIL git -c user.name=Robo -c user.email=8000653+birkschmithuesen@users.noreply.github.com commit -s -m "fix(acceptance): the e2e wake line greets with Hallo, not Hey" -m "The recogniser hears a synthesised Hey as High, so the e2e run's spoken wake line never woke the agent. Hallo is heard as itself and is already an accepted greeting of the default wake phrase; the scenario audio had the same fix earlier."
```

---

## After the tasks

- [ ] `python3 tools/publish_check.py` — clean.
- [ ] Root suite once: `python3 -m pytest -q` (the run harness does this after the run).
- [ ] Open items, not part of this plan: the unexplained `console errors` FAIL rows (monitor, stage) from the same review; the scenario YAMLs' own "Hey Robo" lines (`scenarios.py`).

## Delivery (outside this run)

One GitHub issue per task, in English, labelled `agent-ready`, body stating the provenance: "agent-identified from a live deployment review, kit-level only, no deployment specifics". One branch per issue (`<issue-n>-<slug>`) from `origin/main`, holding that task's commit (the four commits touch disjoint files except Tasks 3 and 4, which both edit `demo/acceptance/e2e.py`, `docs/acceptance.md` and `tests/test_demo_acceptance_e2e.py` at different lines, so either cherry-picks cleanly onto `main`). One draft pull request per branch, body in plain language ending `Closes #<n>`.
