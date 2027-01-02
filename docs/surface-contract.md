# The surface contract

A surface (the stage, the External Display, or a new one) is designed and
built against `surfaces/contract/` — never against a self-made simulation
(ADR 0019). This document assumes no prior familiarity with the repository.

## Read the API docs without starting anything

The committed `openapi.json` and `asyncapi.yaml` of both contracts are
rendered as static pages on every push to `main` (workflow
`.github/workflows/api-docs-pages.yml`):

- Surface contract (participant / room): [REST](https://birkschmithuesen.github.io/cothinker/contract/openapi.html) · [events](https://birkschmithuesen.github.io/cothinker/contract/asyncapi.html)
- Operator contract: [REST](https://birkschmithuesen.github.io/cothinker/operator/openapi.html) · [events](https://birkschmithuesen.github.io/cothinker/operator/asyncapi.html)

The overview page is <https://birkschmithuesen.github.io/cothinker/>. To
build the same pages locally run `scripts/build-api-docs.sh <out-dir>`
(needs Node and `pip install pyyaml`).

## Start fixture mode

```
pip install -r surfaces/contract/requirements.txt
python -m surfaces.contract --fixtures meeting
```

This starts the real server (the same FastAPI app, the same models a live
stage would use) and replays the invented "meeting" scenario from
`surfaces/contract/fixtures/meeting/` over it, in time-lapse: agenda items
advance, utterances carry a speaker, a decision and an open question land,
the speaker queue turns over, the meeting pauses and tasks are named at the
close — a few seconds apart, not real meeting time.

## Start live mode

```
pip install -r surfaces/contract/requirements.txt
python -m surfaces.contract --live <session dir>
```

Same URL paths as fixture mode (`/docs`, `/snapshot`, `/events`,
`/actions`), only the start flag differs. Instead of replaying a fixture
scenario, this reads the given session directory's `buehne.json` -- the
file `gateway.consumer.StageWriter` writes for a running meeting -- and
maps its content onto the same `StageStateSnapshot`/`ViewIntent` models
fixture mode already validates against. It is read-only: live mode never
writes `buehne.json`, the session host stays its single writer.

Live mode polls the file every 0.3 s (well under the 2 s acceptance
bound) and, on every content change, diffs the previous mapped snapshot
against the new one. A field with an obvious owning view-intent kind
(`queue`, `voice`, `share`, `session_graph`, `tasks`) is pushed as that
kind's intent (`queue:room`, `voice:room`, `share:room`, `graph:session`,
`tasks:live`); every other
changed field (headline, decisions, notices, the question slot, ...) is
folded into one `status` intent naming the changed fields, since most of
the snapshot has no view-intent kind of its own. A field the live core does
not fill yet stays empty, exactly as in fixture mode (`"x-status":
"planned"`).

`queue` and `voice` answer different questions and must not be read as
interchangeable: `queue` (the `speaker-queue` plugin) is who holds the
floor by TAPPING to join the queue -- it stays empty all meeting in an
online session where nobody uses that UI -- while `voice` (the
`voice-attribution` plugin) is who is actually talking right now, derived
from the audio track / STT speaker label, independent of anyone using the
queue at all. A room display meant to answer "who is speaking" should read
`voice.speaking`, not `queue.speaking`.

## Cross-origin access

Same-origin by default: a surface fetching `/snapshot` or `/events` from
another origin (e.g. a local dev server against
`?api=http://127.0.0.1:8000/`) is rejected by the browser unless you opt
in. Pass `--cors-origin <origin>` (repeatable) to either mode to allow it:

```
python -m surfaces.contract --fixtures meeting --cors-origin http://localhost:5173
```

No flag, no header -- the default behaviour is unchanged.

## Read `/docs`

Open `http://127.0.0.1:8000/docs` for the interactive OpenAPI documentation:
every field of the stage-state snapshot and every user action, each with a
description and an example. `GET /snapshot` returns the current snapshot;
`GET /events` is the server-sent-events push channel for view intents —
read `surfaces/contract/asyncapi.yaml` for its message shapes, since OpenAPI
only weakly describes a push channel.

A field marked `"x-status": "planned"` in the schema (e.g. the agenda's
`items`, or the `transcript:recent` view intent) is not wired up in the
live core yet; the extra also carries `"x-issue"`, the GitHub issue that
will fill it. The fixture still populates it, so you can design against its
shape today.

### `tasks`

The tasks the meeting named, from the `decisions-tasks-questions` plugin
(issue #129). Each task is `{text, person, due}`; `person` and `due` are
filled when the meeting named them and empty strings otherwise -- never
guessed. The snapshot's `tasks` list and the `tasks` view intent carry the
same whole list; the intent is pushed again on every new task. In
`buehne.json` the key is absent until the first task (read it as `[]`).
Filled when the core runs with `--policy` (the decider names a task, the
language agent formulates it), with or without `--lanes`.

```json
{"kind": "tasks", "id": "tasks:live",
 "tasks": [{"text": "Order the material.", "person": "Sam",
            "due": "Thursday"}]}
```

## Build

Build the surface against this server exactly as you would against the
live one: poll or cache `GET /snapshot`, subscribe to `GET /events` for
view intents, and — once your surface needs to answer back — `POST
/actions` with a user action from the contract (`choose`, `accept`,
`reject`, `edit`, `tap`, `voice`, `message`). A surface never invents its own field or
event; it renders what the schema says, or drops what it does not render
(ADR 0006) and logs the drop.

## Sending actions

`POST /actions` is the one write path every surface shares (issue #183):
the stage's own `/action` and this endpoint both end up appending to the
same session's action spool (`shared/actions_spool.py`), the file
`gateway/actions_reader.py` reads into the kernel.

In **fixture mode** the request is accepted but nothing is written:
`202 {"received": "<kind>", "mode": "fixture"}`.

In **live mode** the action is validated against an allowlist before it
is spooled -- a `queue:room` floor request or hand-off (`TapAction` with
`intent_id: "queue:room"` and `payload: {"op": "request" | "done"}`) or a
call-window tap (`intent_id: "listen:room"`, `payload: {"op": "open" |
"close" | "toggle"}`, ADR 0024), a meeting-chat message (`MessageAction`
with `intent_id: "chat:room"`) or a display name (`EditAction` with
`intent_id: "participant:name"`, see "Meeting chat" below); anything else answers `422`. `503` answers instead of acting
if no live session has resolved yet (the same condition `GET /snapshot`
reports). On success: `202 {"received": "<kind>", "mode": "live"}`.

The first request without a `cothinker_pid` cookie gets one assigned (an
HttpOnly, `SameSite=Strict` cookie, same pattern as the stage's own) --
this id is the spooled action's `person`, and it is always opaque; a
display name is set only through the existing `participant:name` edit
action, never read from this cookie. Repeated actions from the same person
are rate-limited (`429` on excess, same gap as the stage's `/action`).

## Run the conformance test

A surface is done when it passes the conformance check (ADR 0019 point 4).
Run it against a URL or a local `index.html` -- no knowledge of this
repository's code required:

```
pip install -r surfaces/contract/requirements.txt
playwright install chromium
python -m surfaces.contract.check --surface surfaces/contract/examples/minimal/index.html
```

It starts the contract server in fixture mode on a free port, opens the
surface headless (Playwright Chromium) with `?api=<that server>/`,
records every network request and plays the whole "meeting" scenario
(pass `--scenario` for another one). For every intent kind, it checks the
page either changed visibly or logged `dropped <kind>`; that the page
requested nothing outside the contract and its own static files; that a
second replay with every `x-status: planned` field stripped to its zero
value does not break the page; and that there were no console errors.
Each check prints as `PASS`/`FAIL` with a one-line reason; a JSON report
and a screenshot per intent (1920x1080) are written to `--out` (default
`conformance-out`). Exit code 0 only if every check passes.

Sample output, running the check against the reference surface above:

```
PASS: fetches /snapshot -- GET /snapshot was requested
PASS: subscribes to /events -- GET /events was requested
PASS: requests nothing outside the contract -- every request stayed within the contract paths and the surface's own static files
PASS: intent 'prompt' renders or is dropped -- DOM changed after the event
PASS: intent 'timer' renders or is dropped -- DOM changed after the event
PASS: intent 'transcript:recent' renders or is dropped -- DOM changed after the event
PASS: intent 'timer' renders or is dropped -- DOM changed after the event
PASS: intent 'transcript:recent' renders or is dropped -- DOM changed after the event
PASS: intent 'transcript:recent' renders or is dropped -- DOM changed after the event
PASS: intent 'status' renders or is dropped -- DOM changed after the event
PASS: intent 'tasks' renders or is dropped -- DOM changed after the event
PASS: no console errors -- no console errors were logged
PASS: planned fields sent empty do not break the page -- no console errors with planned fields stripped
PASS: planned fields sent empty do not blank the screen -- the page still rendered content with planned fields stripped

PASS: overall
```

`surfaces/contract/examples/minimal/index.html` is the reference surface
above: a tiny, dependency-free page using only `fetch('/snapshot')` and
`EventSource('/events')` that renders every intent kind the "meeting"
fixture sends, and logs the drop for any kind it does not render. Use it
as a starting point, or to see what a passing surface looks like.

## Call window

The wake word ("Hey Robo"), a tap, or the end phrase ("Robo, Ende") opens and closes a call window (issue #180,
ADR 0024): every sentence spoken while it is open belongs to the order, pauses included, until it closes by the
end phrase, a tap, a silence timeout, or its own maximum duration.

`StageStateSnapshot.listen` (`None` when the `call-window` plugin is absent from the session,
key-absent-means-hidden, same as `queue`/`voice`) and the `listen:room` view intent (kind `listen`) both carry the
same `ListenSnapshot` shape:

- `state`: `"idle"` or `"listening"`.
- `since`: epoch seconds the window opened; `None` while idle.
- `opened_by`: `"voice"` or `"tap"`; `None` while idle.
- `closes_in_s`: seconds of silence left before the window auto-closes; `None` while idle.
- `last_close`: `{"reason": "end"|"tap"|"silence"|"max"|"cancel", "at": <epoch seconds>}` for the most recent call,
  or `None` before the first one. `cancel` is a tap that closed an empty window -- nothing was said, nothing was
  sent.

A toggle button is the expected surface for this: a tap while idle opens the window (`POST /actions` with
`{"kind": "tap", "intent_id": "listen:room", "target": "listen-toggle", "payload": {"op": "toggle"}}`), a tap
while listening closes it (and sends, or cancels if nothing was said). Render it the same way the reference
deployment does: green with the words "Robo hört" while listening, red/neutral with just "Robo" while idle --
icon plus word, never colour alone. The "meeting" fixture scenario demonstrates one full listening phase (opened
by voice, closed with `reason: "end"`), so you can design the toggle's three states (idle, listening, just closed)
against real data without a live session.

## Meeting chat

Participants type a task for the agent and read its answer in the same chat (issue #208, ADR 0027). The chat works
without the voice path: no wake phrase, no speech recognition.

- **Send a message:** `POST /actions` with `{"kind": "message", "intent_id": "chat:room", "text": "..."}`. Text is
  1 to 1000 characters (`MESSAGE_MAX_CHARS`) after trimming; a blank text or another `intent_id` answers `422`, the
  per-person rate limit answers `429`. `person` is not sent: the server's `cothinker_pid` cookie is the person.
- **Set your display name:** `{"kind": "edit", "intent_id": "participant:name", "text": "<name>"}`, at most 40
  characters, one line -- the same spool line the stage's own `/join` writes.
- **Read the thread:** `StageStateSnapshot.chat` (`None` until the first message) and the `chat:room` view intent
  (kind `chat`) carry the same `ChatSnapshot`: `messages`, the last 50, oldest first. Each `ChatMessage` has `id`,
  `role` (`participant`|`agent`), `name` (empty for an unnamed participant and for the agent -- render your own
  label), `text`, `at`, `reply_to` (an agent message: the id it answers) and `status`. A participant message is
  `pending` while the agent works on it, then `answered`, `failed` or `unavailable` (this session has no agent that
  answers chat); render the status on the message itself.
- **Where the answer goes:** the agent answers through the call lane, the same lane a spoken wake order uses, so an
  answer that belongs on the stage still appears there; the chat gets the same text in addition.
- **Record:** every message and every answer is a line of the session's minutes raw transcript, marked `(Chat)`.

`surfaces/meeting_chat/` is the reference chat surface; the operator console embeds it with
`?chat=<same-origin URL of the chat page>`.

## Screens

Free agent output on one to four fullscreen browsers, only on an order (issue #314; the ADR is its own pull
request).

- **Register:** each screen sends `{"kind": "tap", "intent_id": "screens:register", "target": "<name>", "payload":
  {"op": "register", "name": "<name>", "width": 1920, "height": 1080, "orientation": "landscape"}}` when it opens,
  on resize and about every 15 s. `name` is `[a-z0-9][a-z0-9-]{0,31}` and not `all`; width and height are whole
  pixels (1 to 16384); `orientation` is `landscape` or `portrait`. Anything else answers `422`. A screen counts as
  connected while its last report is under 45 s old.
- **Read:** `StageStateSnapshot.screens` (`None` until an order played) and the `screen:<name>` view intent (kind
  `screen`) carry `name`, `revision` (counts up per order and screen), `label` and `start_at` (epoch seconds, the
  same on every screen of one order).
- **Content:** `GET /screens/<name>/content` (not in the OpenAPI document, it serves HTML) answers with a
  `Content-Security-Policy` without network access and its own `sandbox allow-scripts`. Load it only into an
  iframe with `sandbox="allow-scripts"` -- never `allow-same-origin`.

`surfaces/screens/` is the reference screens page.

## Pausing a session

A paused session records nothing. The in-process speech-to-text session
(`shared/stt_inprocess.py`) has `pause()` and `resume()`: while paused, every
audio frame sent to it is dropped, and the engine stream is closed once the
audio handed over before the pause has gone through, so no paid stream stays
open. `resume()` opens a new stream on the same session; nothing in the stack
restarts. The session `state` reads `paused` in between.

The `status:line` view intent carries the same state. The status-line plugin
reads a sticky `paused` component from the tick (`true` while paused, `false`
after resume); `paused` outranks every other state:

```json
{
  "id": "status:line",
  "block": "status-line",
  "kind": "status",
  "audience": "room",
  "payload": {"state": "paused", "detail": {"count": 0, "failed": false}}
}
```

## Missing data

If your surface needs a field the contract does not have, open an issue
against this repository first (ADR 0019 point 5) — do not invent the field.
The core adds it additively: schema, example, fixture. Only then does the
surface use it.

## Keeping the contract in sync

`surfaces/contract/openapi.json` and `surfaces/contract/asyncapi.yaml` are
generated from `surfaces/contract/models.py` by
`python3 -m surfaces.contract.generate_spec`. A CI test
(`tests/test_surface_contract_spec.py`) fails when a model changes and the
committed files are not regenerated; run the generator and commit the
result whenever you change a model.

## Operator console

A second contract audience next to the participant/room one above
(issue #159, ADR 0019's schema/fixture/conformance approach applied to a
second audience): one page for whoever runs a deployment, under its own
`/operator/` prefix and its own `OperatorBackend` protocol
(`surfaces/operator/backend.py`), served by the separate
`surfaces/operator/` package. It complements, and does not replace, the
operator desks planned for InScribe (issues #73, #77).

### Start fixture mode

```
pip install -r surfaces/operator/requirements.txt
echo my-operator-token > /tmp/operator.token
python -m surfaces.operator --fixtures --token-file /tmp/operator.token
```

Serves `GET /operator/status`, SSE `GET /operator/events` (event
`operator-status`, the full snapshot on change, at most once a second)
and the `start`/`stop`/`project` commands, backed by
`surfaces/operator/fixtures.py`'s `FixtureOperatorBackend`: a ~2-minute
scripted timeline (idle, start, participants join and speak, a call
attempt, an error, wind-down, stop) demonstrating every field, with
commands accepted and reflected on top of it.

### Start against the demo kit

```
python -m surfaces.operator --demo-kit demo/demo.sh \
  --projects-file /tmp/operator-projects.json --token-file /tmp/operator.token
```

`surfaces/operator/demo_backend.py`'s `DemoKitOperatorBackend` drives
`demo/demo.sh start|stop|status` as subprocess calls -- never any other
verb or flag -- and maps its unit lines onto the operator contract's
service names. `--projects-file` is a JSON list of `{"id", "label"}`
objects: the allowed working folders from deployment config, never a
free path.

### Auth

Every `/operator/` request needs `Authorization: Bearer <token>`; the
token is read once from the file named by `--token-file` or the
`OPERATOR_TOKEN_FILE` environment variable (`surfaces/operator/auth.py`),
compared in constant time, and never logged or echoed back. This token
is separate from the participant/room surface's; neither the app nor the
token is ever shared between the two.

### Commands

`POST /operator/start {project_id, title}` answers `202` with the
resulting status, or `400` if `project_id` is outside the allowlist
(nothing is started), or `409` if a meeting is already running.
`POST /operator/stop {confirm: true, force: false}` answers `202`, or
`409` naming the participant count when people are still in the meeting
(set `force: true` to stop anyway), or `409` if nothing is running.
`POST /operator/project {project_id}` answers `202` while stopped, or
`409` while running. Every response -- success or conflict -- carries
the resulting status under `"status"`.

### Run the conformance check

```
playwright install chromium
python -m surfaces.operator.check --surface surfaces/operator/examples/minimal/index.html
```

Same spirit as the participant contract's check above: starts the
operator fixture backend on a free port, opens the surface with
`?api=<that server>/operator/&token=<token>`, and checks it fetches
`/operator/status`, subscribes to `/operator/events`, sends the token as
a Bearer header (never a query parameter), requests nothing outside the
operator paths and its own static files, renders at least two
`operator-status` pushes, and logs no console errors.
`surfaces/operator/examples/minimal/index.html` is the reference surface;
note it reads the push channel with a manual `fetch` + line-reader
instead of `EventSource`, since `EventSource` cannot carry the
`Authorization` header this contract requires.

`surfaces/operator/openapi.json` and `asyncapi.yaml` are generated from
`surfaces/operator/models.py` by
`python3 -m surfaces.operator.generate_spec`, drift-checked by
`tests/test_operator_spec.py`, exactly like the participant contract's.

## Declared states and variants (ADR 0035)

Every surface has a manifest `surfaces/<surface>/surface.toml` (`schema = "cothinker-surface/1"`,
`name = "<surface>"`). It declares what the surface can look like and along which dimensions a
session can differ for it. The design gate's render list stays in the surface's `states.toml`.

- `[views.<view>]` is one view of the surface (`phone`, `wall`, `group`, ...), with `title`,
  `origin` (the build it was ported from), `port` (where it is served) and `states = [...]`. One
  state per visible state: `id` (`M-<view>-<name>`), `state` (in words), `when` (the facts that
  identify it), `trigger` (the condition in words), `evidence` and `pinned_by` (the tests that
  pin it).
- `[views.<view>.facts."<view>.<fact>"]` declares the facts the states are written in: `type`
  (`enum`, `bool`, `count`, `text`), `values` for enums, `says`, `evidence`.
- `[variants.<name>]` declares one dimension: `values` (slugs, the first is the default), `says`,
  and optionally `listed_only` (values that run only when a level-3 profile lists them).
  `[variants.<name>.on.<value>]` gives what that value does in a scenario: `set` (placeholder
  values other variants' steps use as `{name}`) and `steps` (scenario steps, each with `at`, the
  cue or phase it follows).

- `state_coverage = true` (top level) opts the surface in to the level-1 check: every state needs a
  test marked `@pytest.mark.reaches("<id>")` (`python3 -m tools.state_coverage <surface>`). A surface
  with no earlier build cites `port:<path>:<line>` as evidence instead of `original:...`, and gives
  `unpinned` instead of `pinned_by`.

`python3 -m tools.parity matrix-check` validates the states, `tests/test_parity_variants.py` the
variants. `docs/testing.md` describes how level 3 turns them into scenarios.
