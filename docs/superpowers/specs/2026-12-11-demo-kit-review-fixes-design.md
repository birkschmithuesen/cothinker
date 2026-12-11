# Demo kit: four fixes from a generic-instance review — design

Date: 2026-12-11. Base: `main` at `62af6e05`.

Four independent defects in the public demo kit (`demo/`), each found while
running a second, generic instance of the kit and each re-checked against the
code at the base commit. They touch disjoint files, so each lands as its own
commit (and its own issue and pull request); none depends on another.

Out of scope: the two unexplained `console errors` FAIL rows (404 resource
loads on monitor and stage) seen in the same review. Not reproduced, not
diagnosed here.

## 1. `participant.py`: the wait for the Jitsi iframe's context never reads the socket

**Root cause.** `Cdp.call()` is the only code that reads the websocket; it
stashes unsolicited events into `Cdp.events` while waiting for its own reply.
`find_iframe_context()` only scans that list. The stats wait in `main()`
(`while ctx_id is None: find_iframe_context(); sleep(0.5)`) makes no CDP call,
so a `Runtime.executionContextCreated` event that had not arrived before the
loop started is never read; the loop runs into `--stats-timeout`. Second shape
of the same cause: `frame_id` is read once from `Page.getFrameTree`, and
`find_iframe_context()` returns the *first* context it ever saw for that frame;
when Jitsi navigates its iframe (lobby page, then the conference) that context
is gone, and the next `Runtime.evaluate(contextId=...)` fails with
`Cannot find context with specified id`.

**Design.**

- `Cdp.pump()`: one cheap throwaway call (`Runtime.evaluate` of `1` in the top
  page). Its reply wait drains every event that arrived before it into
  `self.events`. This is the class's existing read path; no reader thread.
- `Cdp.find_iframe_context(frame_id)` returns the frame's *newest live* default
  context: it walks the events in order, remembers the latest
  `executionContextCreated` for the frame whose `auxData.isDefault` is not
  false, forgets it on a matching `executionContextDestroyed`, and forgets
  everything on `executionContextsCleared`. Still a pure scan, no socket I/O.
- New module function `wait_stats_context(cdp, timeout, *, sleep, clock)`: one
  bounded loop that, every round, pumps, re-reads `Page.getFrameTree` (first
  child frame, as today), looks up the frame's context and asks that context
  whether `window.__pcs` holds a connection. A `RuntimeError` from that
  evaluate (context torn down between lookup and evaluate) means "not yet",
  not a crash; the next round resolves again. Returns the context id, or
  `None` at the deadline. `sleep`/`clock` are injectable for the unit test.
- `main()` replaces its two stats wait loops with one call. Unchanged external
  contract: same `--stats-timeout` (one deadline for both phases, as today),
  same `FAIL: no RTCPeerConnection appeared for stats` message and exit 1. The
  join wait (`#jitsi iframe` poll) is untouched — it already drains via `eval`.

**Tests** (`tests/test_demo_acceptance.py`, fake websocket that answers each
request and releases scripted events only after N calls):

- characterization: with the event still pending on the socket,
  `find_iframe_context()` returns `None` and reads nothing — a loop made only of
  it can never see the event;
- `wait_stats_context()` returns the context once the event arrives after a few
  rounds;
- a replaced iframe (created, destroyed, created again) resolves to the newer
  context; a `RuntimeError` from a stale context is retried, not raised;
- the deadline returns `None` without sleeping past it.

## 2. `demo.sh`: unit prefix, run dir and ports are literals

**Root cause.** `unit()` hard-codes `cothinker-demo-`, `RUN_DIR` hard-codes the
`cothinker-demo` segment, `PORT_RE` is a fixed port list, and the health checks
`stt_up`/`cdp_up` hard-code `5051` and `9223`. A second instance on the same
host therefore needs a patched copy of the script.

**Design.** Same `${VAR:-default}` pattern the script already uses for
`DEMO_UNITS`, defaults identical to today so existing installs see no change:

| Variable | Default | Used for |
|---|---|---|
| `DEMO_UNIT_PREFIX` | `cothinker-demo` | `unit()` → `${DEMO_UNIT_PREFIX}-<name>.service`; `RUN_DIR` → `$XDG_RUNTIME_DIR/${DEMO_UNIT_PREFIX}` |
| `DEMO_PORTS` | `5051 5053 8020 8091 8092 9223` | `PORT_RE=":(a\|b\|…)\b"`, built at run time |
| `DEMO_STT_PORT` | `5051` | `stt_up` |
| `DEMO_CDP_PORT` | `9223` | `cdp_up` |

`DEMO_STT_PORT`/`DEMO_CDP_PORT` go beyond the three variables first named for
this fix: without them a second instance with its own ports would still fail
`start`'s STT and CDP waits, so "no patched kit file" would not hold. The
`contract-fixtures` (8093) comment stays next to the `DEMO_PORTS` default.
`CONF_DIR` is already overridable (`DEMO_CONF_DIR`/`DEMO_ENV`) and stays as is.
No file under `demo/systemd/` is renamed; the shipped units keep their
`cothinker-demo-*` names and `%t/cothinker-demo` paths (they are the defaults'
counterpart; an instance with another prefix installs its own unit files).

`demo/README.md` lists the four variables in the `demo.env` section next to
`DEMO_UNITS`, and the `run.env` paragraph says its directory follows
`DEMO_UNIT_PREFIX`. The script's header comment lists them too.

**Tests** (`tests/test_demo_sh.py`):

- `test_port_re_matches_contract_but_not_contract_fixtures`: same intent (8092
  matches, 8093 does not), now built by running the `DEMO_PORTS` + `PORT_RE`
  lines of `demo.sh` in `bash`, not by reading a literal.
- New: `demo.sh status` run against a temp `demo.env` with
  `DEMO_UNIT_PREFIX=cothinker-generic`, its own `DEMO_PORTS`/`DEMO_STT_PORT`,
  and fake `systemctl`/`curl`/`ss` on `PATH` — the units asked for are
  `cothinker-generic-*.service`, the STT probe hits the configured port, and
  only listeners on the configured ports are listed.
- New: the `RUN_DIR` line follows `DEMO_UNIT_PREFIX` and defaults to
  `cothinker-demo`.

## 3. Preflight expects a route at `/api-fixtures/` that the contract app does not have

**Root cause.** `e2e.DEFAULT_ROUTES["fixtures"]` is `/api-fixtures/`. The
contract app (`surfaces/contract/app.py`) serves `/snapshot`, `/actions`,
`/events`, `/screens/{name}/content` and `/docs` — nothing at `/` — so a
correctly token-gated request still gets FastAPI's 404 and the preflight row
fails on every deployment.

**Options.** (a) add a `/` route to the contract app aliasing `/snapshot`;
(b) point the preflight at `/api-fixtures/snapshot`.

**Decision: (b).**

- ADR 0020's path table uses `/api/` and `/api-fixtures/` as API *bases*: the
  `/api/` row itself lists `/api/snapshot`, `/api/events`, `/api/docs` as the
  endpoints under it, and the `/api-fixtures/` row describes the same contract
  in fixture mode. The page rows (`/meeting/`, `/stage/`, …) are bare because
  they are pages; the API rows are not pages. The ADR row needs no change.
- The live row already checks `/api/snapshot`; (b) makes the fixture row
  symmetric with it.
- (a) changes the contract's API shape (a new route in every mode, also under
  `/api/`, plus `surfaces/contract/openapi.json` and the spec tests that pin
  it) only to satisfy a probe — an API-shape choice that `AGENTS.md` rule 3
  would want an ADR for. (b) touches the acceptance tool and one doc line.
- Checked for conflicting assumptions: `tests/test_surface_contract_fixture_mode.py`
  already exercises `/snapshot` on the fixture app; `preflight.py`'s
  `contract_fields` check takes a full `--snapshot-url` and never assumes a bare
  root; `surfaces/meet_dev/screenshots.py` only names `/api-fixtures/` as the
  mode's base in a docstring.

**Change.** `DEFAULT_ROUTES["fixtures"] = "/api-fixtures/snapshot"`;
`docs/acceptance.md` check 1 lists `/api-fixtures/snapshot`.

**Tests** (`tests/test_demo_acceptance_e2e.py`): the fixture row names
`/api-fixtures/snapshot`; and both contract rows, with their mount prefix
(`/api`, `/api-fixtures`) stripped the way the front proxy does, answer 200 on
the real fixture-mode app (`surfaces.contract.__main__.build_app("meeting")`
under `TestClient`) — so the probe can never again name a route the app lacks.

## 4. `e2e.py`'s spoken wake line opens with "Hey", which the recogniser hears as "High"

**Root cause.** `WAKE_LINE = "Hey Robo, fass bitte kurz zusammen."` is rendered
by Piper/espeak and recognised live; the TTS "Hey" comes back as "High", which
the wake phrase does not match. The same mishearing was fixed earlier for the
offline scenario audio by saying "Hallo" instead. `shared/wake_word.py`
already accepts `hallo` as a greeting for the default phrase (`_GREETING_ALT`),
so no pattern changes.

**Change.** `WAKE_LINE = "Hallo Robo, fass bitte kurz zusammen."`, plus
`docs/acceptance.md` check 2, which quotes the line verbatim.

**Not changed, deliberately.** The same sentence also appears in
`demo/acceptance/scenarios/d.yaml`, `h.yaml`, `j.yaml` and other scenario
files, and "Hey Robo" is the documented default wake phrase throughout the docs
and code. Those are a different tool's (`scenarios.py`) source texts with their
own oracle rules (`must_not_contain: ["Hey Robo", …]`) and replay tests; changing
them is a separate decision. Named here as an open item, not done.

**Tests** (`tests/test_demo_acceptance_e2e.py`): `WAKE_LINE` starts with
"Hallo", and `shared.wake_word`'s default pattern
(`wake_phrase_pattern(["hey", "robo"], …)`) matches it — the line the tool
speaks must be one the pipeline accepts. The existing "exactly twice" test
keeps passing unchanged.

## Delivery

One issue per finding (labelled `agent-ready`, provenance stated: found by an
agent in a review of a generic deployment of the kit, kit-level only, no
deployment details), one branch and one pull request per finding, each closing
its issue. This run commits the four fixes as four self-contained commits on
one working branch; splitting them into per-issue branches, filing the issues
and opening the pull requests happen outside this run.
