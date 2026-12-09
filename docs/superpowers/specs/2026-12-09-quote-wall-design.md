# Quote wall (issue #380): design

State 2026-12-09, base `main` at `583c079a`. Task description: GitHub issue #380,
and nothing else. Evidence: `2026-12-09-quote-wall-measurements.md` (cited as
`M:P<n>` for a premise row, `M:§<n>` for a section). Plan:
`docs/superpowers/plans/2026-12-09-quote-wall.md`.

## 1. Goal

A kiosk station where one small group after another picks one of three
questions, types a crew name on an on-screen keyboard, speaks for about three
minutes, and gets one verbatim quote of one or two sentences as a poster. The
poster appears at once on a wall display and in a public JSON feed for a
website. Staff can deactivate or re-activate any single quote afterwards
(post-moderation). This repository ships the generic building blocks, the
contract that an external designer's own pages talk to, and generic reference
pages that take their look from design tokens. The concrete installation
(questions, texts, look, origins, dates, budget) lives in a private instance
repository.

## 2. Scope

In scope: the seven building blocks of the issue, plus what the acceptance
needs to run them together (a host process, a station flow block, a station
reference page).

Out of scope (from the issue): name recognition by speech, "question
answered / then / now" checklists, the website rendering.

Not built, follow-up (D1: the issue wins over anything that shows more):

- a pre-approval queue, editing a quote's text, deleting single items by staff
  (staff deactivate; deletion is the `delete_after` job);
- a curation view for transcripts (they are stored, not shown);
- several stations per instance (one station, one microphone; §4.9 keeps the
  ids open for more);
- pacing late audio faster than realtime (see §9, R2);
- moving the in-process STT seam to the open engine registry of ADR 0028.

## 3. Design decisions and their reasons

Each line settles a question the issue leaves open. "ADR" names the accepted
ADR the choice stays inside.

| # | question | decision | reason |
|---|---|---|---|
| Q1 | Where does the verbatim check come from? | `quote_pick` calls `shared.text_match.is_verbatim` directly. | It already is the one shared place; `condense.verbatim_quotes` is a thin wrapper, and a block may not import another block (M:P1). No second copy, nothing to extract. |
| Q2 | What is "a quote" exactly? | One quote per contribution: one sentence, or two adjacent sentences, of the transcript, together 5 to 25 words (inclusive), counted with `str.split()`. | The issue says "1–2 verbatim sentences for a poster" and "Output: quote + source span + question id" (singular). Two adjacent sentences keep it one contiguous span. |
| Q3 | How is "whole sentence" checked? | The transcript is split into sentences (`(?<=[.!?…])\s+`); candidate units are single sentences and adjacent pairs. A model candidate is accepted only if its normalised text (`shared.text_match.normalise`) equals the normalised text of one unit. A candidate that is verbatim but not equal to a unit is dropped with reason `not_whole_sentence`; one that is not verbatim at all is dropped with `not_verbatim`. | Two separate rules, two separate reasons, so a test can kill each mutant on its own (verbatim bypassed changes the reason of a paraphrase from `not_verbatim` to `not_whole_sentence`). |
| Q4 | How is it ranked? | The model gives each candidate a `relevance` 1–5 for the chosen question under the configured criteria. Valid candidates are sorted by (`-relevance`, `-words`, position in the transcript); the first wins. | "ranks by relevance to the chosen question and length": relevance first, length as the tie-break, transcript order as the final deterministic tie-break. |
| Q5 | Fallback without a model (or when the model fails, or no candidate survives)? | The longest unit within the word bounds; ties go to the earlier unit. No unit in bounds -> `quote_none` (no poster). | Issue: "longest one or two whole sentences within limits". Deterministic. |
| Q6 | Where do the selection criteria live? | `criteria = [...]` (list of plain-language strings) on the template's `[[blocks]] id = "quote-pick"` entry; the instance overrides the whole list in `[blocks.quote-pick]` (`shared/templates.py:136-143`, shallow merge). | Criteria are agreed after the first recordings, so they are config, never code. Existing mechanism, no new loader. |
| Q7 | Which model, which provider? | The existing EU text client: `gateway/block_host_wiring.InfomaniakLlm`, handed to the `quote-pick` package only when `INFOMANIAK_API_KEY` is set; base URL `COTHINKER_INFOMANIAK_BASE`, model `COTHINKER_QUOTE_PICK_MODEL` (default `CONDENSE_MODEL`). No key -> `ctx.llm is None` -> fallback. | Reuses the one model path (M:P14). Base URL and model are deployment variables, so the instance chooses an EU/adequacy endpoint without code. Tests never set a key. |
| Q8 | Where does the process live that runs it all? | A new host, `gateway/quote_wall_host.py`, builds one `SessionRuntime` for the station (`shared/session_runtime.py:8-24`: "other templates build it directly"), owns the audio socket, the STT sessions, the store and the quota, and mounts the routers that the chains ship. | Surfaces may not import `gateway` (where the EU model client lives) and blocks may not serve HTTP (ADR 0017: network seams on FastAPI, blocks in-process). The host is the composition root, like the meeting's consumer. |
| Q9 | How does the station flow work? | A new block `quote-station` (`blocks/quote_station/`) owns the per-group flow as a state machine, driven by user actions (ADR 0006). The template's phases `choose -> name -> speak -> poster -> done` mirror it; the host advances the phase when the block outputs `advance`. | ADR 0008 (behaviour is a block) and ADR 0009 (phases in the template). The block is testable at level 1 with a fake context. |
| Q10 | How does a page drive the station? | Only through the documented contract: `GET /snapshot` and `GET /events` (the existing contract app, `surfaces/contract/app.py:112`, fed by a host player), `POST /station/actions` (the contract's `UserAction` model), `WS /station/audio`, and the upload endpoints. All payloads are Pydantic models under `surfaces/contract/` (ADR 0019). | The external designer wires their own pages to the contract; the reference pages use exactly the same calls. |
| Q11 | How does the wall get its data? | `StageStateSnapshot` gains one optional field `quote_wall: QuoteWallSnapshot` and the view-intent union gains `QuoteWallIntent` (kind `quote_wall`), both additive (ADR 0019 point 5). The host pushes a full `QuoteWallIntent` on every change. | The room display already loads `/snapshot` and listens to `/events` (M:P3); one additive field and one kind keep it generic. Full state per push: no client-side merge, and nothing is lost if a push is dropped. |
| Q12 | What is a room-display "layout"? | A URL parameter `layout` (`meeting` default, `quote-wall`) chooses which top-level region of `index.html` is shown and which renderer runs; the meeting views and switcher are untouched. | `room_display` has no layout concept yet (M:P3); the issue and ADR 0012 ask for a layout, not a new surface. |
| Q13 | How is `release` generalised? | `blocks/release/logic.py` gains the general shape "published item" `{id, kind, active, published_at, changed_at, payload}` with `build_item` / `with_active` / `state_of` accepting both shapes. A new block config `mode = "items"` makes the block publish every `quote_picked` output at once (post-moderation), persist it in the results store, and toggle `active` on `release:item` actions. Default `mode = "tables"` keeps today's behaviour and golden files byte-identical. | The issue asks to generalise, not replace (D2); InScribe and the guest view keep working unchanged. Recorded in ADR 0034 (§7). |
| Q14 | Store technology and shape? | One SQLite file per instance data dir (`results.sqlite3`), stdlib `sqlite3`, WAL mode, one connection per call. Tables `items` and `contributions` (§4.4). | The issue names SQLite; stdlib, no maintained tool needed beyond it (D13). One connection per call keeps it thread-safe without a pool. |
| Q15 | Feed mechanism and freshness? | `GET /feed/v1/quotes`, read from the store on every request, `Cache-Control: public, max-age=2`; served by a mounted sub-app with its own `CORSMiddleware` (`allow_origins` from config, `allow_methods=["GET"]`, no credentials). | A sub-app keeps the CORS allow-list on the feed only; curation and station stay same-origin. Two seconds of cache keep "gone within 5 s" true. **R2 (review round 1):** "same-origin" is not a safe premise, because a page author may serve their own pages from another origin; the host therefore has a second, separate allow-list `api_cors_origins` for `/snapshot`, `/events`, `/station/*`, `/curation/api/*` and the audio WebSocket (§4.11). Empty keeps the same-origin behaviour; the feed's list is unchanged. |
| Q16 | How does deactivation reach the wall within 5 s? | Push: the curation call becomes a `release:item` action; the release block updates the store and emits its item intent; the host turns every `release` intent into a fresh `QuoteWallIntent` on `/events` within the same request. The room display also re-reads `/snapshot` on every intent (`app.js:107-140`). Bound tested end-to-end at 5 s. | No poll interval to tune; SSE is already there. |
| Q17 | Curation auth? | `Authorization: Bearer <password>` on `/curation/api/*`, compared with `surfaces/operator/auth.check_token` (constant time). The password is the value of the environment variable named by `[secrets] curation_password` in `instance.toml`. Unset or empty -> every API call 503 (fail closed). The page asks for the password and keeps it in `sessionStorage`. | Same mechanism as the operator console (M:P11); secrets as names (`instances/README.md`). |
| Q18 | How is audio numbered and sent? | One chunk = 1.0 s = 32 000 bytes of s16le mono 16 kHz (last chunk shorter, even length, > 0); `seq` counts from 0 per contribution. Live: a WebSocket binary message is a 4-byte big-endian `seq` followed by the PCM; the server answers `{"type":"ack","seq":n}`. | Numbered chunks are what the issue asks for; 1 s granularity keeps IndexedDB writes and upload requests few. The capture worklet is reused unchanged (M:P4). |
| Q19 | What happens on a network drop mid-recording? | The browser module keeps unacknowledged chunks; on socket close or the window `offline` event it closes the socket, stores every unacknowledged and every further chunk of that contribution in IndexedDB, and shows `offline`. On reconnect it uploads the stored chunks (`PUT .../chunks/{seq}`, idempotent), then `POST .../complete {count}`; after `202` it deletes the contribution's records. A contribution that went offline never returns to the live socket. | TCP keeps WebSocket order, so the chunks the server got live are a prefix `0..k-1`; the late chunks are `k..n-1`. Late text therefore appends to live text without reordering. |
| Q20 | How is late audio transcribed? | Through the same seam: a fresh `open_stt` session per late contribution, chunks fed in `seq` order, paced at `late_pace` x realtime (default 1.0), then `flush`. Never another engine. | The in-process seam has no batch call (M:P6); a realtime engine is only known to accept realtime pacing. ADR 0028: one configured engine, no fallback. |
| Q21 | When is a contribution finished? | Always by `POST /station/contributions/{cid}/complete {count}` from the page, online or offline. The host answers `409 {"missing": [...]}` until every `seq < count` is present, then runs late transcription (if any) and the pick. | One end signal for both paths; the stop action only moves the UI. |
| Q22 | Quota: what counts, where? | Every newly received chunk (live or uploaded) adds `len(pcm) / 32000` s to a counter in `shared/speaking_quota.py`, persisted after each add (`quota.json`, atomic replace). At >= 80 % of the budget it calls `on_warn` once in the file's lifetime (flag persisted); the host writes trace `quota_warning` (`duration_s` = used, `count` = budget s) and puts an operator `StatusIntent` (severity `warning`). At >= 100 % new recordings are refused (`409`, station `paused`, reason `quota`); a recording already running may finish. | "Count actual streamed audio seconds" (D8); the log path is `ctx.trace` -> `EventLog` with allow-listed fields (M:P7); no notify hook exists. |
| Q23 | Retention? | `[quote_wall] delete_after` (TOML date). A host lifespan task checks every 600 s whether the instance-local date is on or after it; then it deletes everything inside the data dir (store, quota, events, station state) and closes the host: station `paused` reason `closed`, feed empty, every write `409`. | "A scheduled job deletes all instance data at that date". An asyncio lifespan task is the existing periodic mechanism (M:P9); no scheduler dependency. `[instance] expires` is not reused: it is read nowhere today and its meaning was never defined, while the issue names `delete_after`. |
| Q24 | Crew name? | Free text from the on-screen keyboard, trimmed, 1 to `crew_max_chars` (default 24) characters, one line, no control characters; checked in the `quote-station` block. | D6. |
| Q25 | The 3-minute sample? | `de-parl-01.opus` (166.51 s) followed by the first 13.49 s of `de-parl-02.opus`, decoded with `ffmpeg` into the test's temporary directory, streamed as 180 chunks. The fixture engine emits the clips' `ref.txt` sentences in proportion to the audio seconds received. Nothing new is committed. | No clip is 3 minutes (M:P12); the clips are CC0. The fixture engine is needed because no in-process engine yields text without a key (M:P13). |
| Q26 | Fixture engine? | `gateway/quote_wall_fixture_engine.py`: an engine object with the surface the engine seam of `open_stt` (`shared/stt.py:263`) expects, chosen only by the explicit host flag `--fixture-engine <ref.txt ...>`. Without the flag and without the STT key the host exits with code 2 naming the missing variable. | The designer gets a zero-key fixture server; ADR 0028's "never by fallback" holds. |

## 4. Interfaces fixed before any chain starts (D4)

Every chain implements exactly these names and shapes. A chain that needs a
change stops with a `FRAGE` in its PR and does not change the interface alone.

### 4.1 Block ids, packages, events

| block id | package | owner |
|---|---|---|
| `quote-pick` | `blocks/quote_pick/` | A |
| `release` (existing, gains `mode = "items"`) | `blocks/release/` | C |
| `quote-station` | `blocks/quote_station/` | H |

All three talk only through `block_output` events (`shared/blocks.py:28`) and
user `action` events. Payload keys below are exact.

**Host -> `quote-pick`** (dispatched by the host, kind `block_output`):

```json
{"from": "quote-wall-host",
 "contribution_ready": {
   "contribution_id": "c-1765280000000-1",
   "question_id": "q1",
   "question": "What should this place keep?",
   "crew": "Blue Herons",
   "language": "en",
   "transcript": "We met here every summer as children. The lake should stay open for everyone.",
   "late": false}}
```

**`quote-pick` -> others** (returned from `on_event`):

```json
{"from": "quote-pick",
 "quote_picked": {
   "contribution_id": "c-1765280000000-1",
   "question_id": "q1",
   "question": "What should this place keep?",
   "crew": "Blue Herons",
   "quote": "The lake should stay open for everyone.",
   "span": {"start": 38, "end": 77},
   "sentences": [1, 1],
   "words": 7,
   "source": "model"}}
```

`span` are character offsets into `transcript` (`transcript[start:end]` is the
unit text exactly); `sentences` is the inclusive index range of the unit;
`source` is `"model"` or `"fallback"`. If nothing fits:

```json
{"from": "quote-pick",
 "quote_none": {"contribution_id": "c-1765280000000-1", "question_id": "q1",
                "reason": "empty_transcript"}}
```

`reason` is `empty_transcript` or `no_unit_in_bounds`.

**Host -> `quote-station`** (kind `block_output`, `from` `"quote-wall-host"`):

| key | value | when |
|---|---|---|
| `quota` | `{"state": "open"\|"warned"\|"paused", "used_s": float, "budget_s": float}` | at start and on every state change |
| `contribution_closed` | `{"contribution_id": str}` | when `complete` was accepted |
| `closed` | `{"reason": "closed"}` | after the retention purge |

**`quote-station` -> host** (returned from `on_event`, `from` `"quote-station"`):

| key | value | host does |
|---|---|---|
| `advance` | `"choose"\|"name"\|"speak"\|"poster"\|"done"` | `runtime.advance(<value>, "quote-station")` |
| `recording` | `{"op": "start", "contribution_id", "question_id", "question", "crew"}` | opens the contribution (STT session, ledger) |
| `recording` | `{"op": "stop", "contribution_id"}` | nothing beyond UI; the end signal is `complete` (Q21) |

**`release` (mode items)** consumes `quote_picked` (from the block named by
config `publish_from`, default `"quote-pick"`) and the action below; emits
`ViewIntent(id=f"release:item:{item_id}", block="release", kind="artefact",
audience="room", payload={"item": <published item>})`, and returns
`{"from": "release", "published": <item>}` or `{"from": "release",
"active_changed": <item>}`.

### 4.2 User actions (ADR 0006; `shared/surface.py:65-75`)

| `intent_id` | `kind` | `payload` | block |
|---|---|---|---|
| `station:question` | `choose` | `{"option": "<question id>"}` | quote-station |
| `station:crew` | `edit` | `{"text": "<crew name>"}` | quote-station |
| `station:record` | `tap` | `{"op": "start"}` or `{"op": "stop"}` | quote-station |
| `station:next` | `tap` | `{}` | quote-station (poster -> done -> choose) |
| `release:item` | `accept` / `reject` | `{"item": "<item id>"}` | release (re-activate / deactivate) |

Contract side: the station page posts the contract's `UserAction` models to
`POST /station/actions`: `ChooseAction{intent_id, option}`, `EditAction{intent_id,
text}`, `TapAction{intent_id, target, payload}`. The host maps them to
`shared.surface.UserAction(intent_id, kind, person="station", payload, at)`;
anything else is `422`. A `station:record` `start` while the quota is paused
or the host is closed is `409 {"detail": "paused"}` and never reaches the block.

### 4.3 Published item (store row, release payload)

```json
{"id": "quote-c-1765280000000-1",
 "kind": "quote",
 "active": true,
 "published_at": 1765280190000,
 "changed_at": 1765280190000,
 "payload": {"quote": "...", "question_id": "q1", "question": "...",
             "crew": "Blue Herons", "contribution_id": "c-1765280000000-1",
             "span": {"start": 38, "end": 77}, "language": "en"}}
```

Times are integer epoch milliseconds. `id` = `"quote-" + contribution_id`.

`blocks/release/logic.py` (C):

```python
def build_item(*, item_id: str, kind: str, payload: Mapping, at_ms: int) -> dict
def with_active(item: Mapping, active: bool, at_ms: int) -> dict
def state_of(record: Optional[Mapping]) -> str   # "none" | "released" | "withdrawn"; an item: by `active`
```

### 4.4 Results store (B): `shared/results_store.py`

```python
SCHEMA_VERSION = 1   # PRAGMA user_version

class ResultsStore:
    def __init__(self, path: Path) -> None            # creates file + schema if missing
    def add_contribution(self, *, contribution_id: str, question_id: str, crew: str,
                         transcript: str, late: bool, at_ms: int) -> None
    def publish(self, item: Mapping) -> dict          # insert or replace by item["id"]; returns the stored item
    def set_active(self, item_id: str, active: bool, at_ms: int) -> Optional[dict]   # None if unknown
    def get(self, item_id: str) -> Optional[dict]
    def items(self, *, kind: Optional[str] = None, active_only: bool = False) -> list[dict]
        # newest published_at first, then id descending
```

SQL: `items(id TEXT PRIMARY KEY, kind TEXT NOT NULL, active INTEGER NOT NULL,
published_at INTEGER NOT NULL, changed_at INTEGER NOT NULL, payload TEXT NOT
NULL)`, `contributions(contribution_id TEXT PRIMARY KEY, question_id TEXT NOT
NULL, crew TEXT NOT NULL, transcript TEXT NOT NULL, late INTEGER NOT NULL,
at_ms INTEGER NOT NULL)`. `PRAGMA journal_mode=WAL`.

### 4.5 Retention (B): `shared/retention.py`

```python
def is_due(delete_after: Optional[date], today: date) -> bool       # today >= delete_after; None -> False
def purge(data_dir: Path) -> int                                    # deletes every entry inside data_dir; returns count
async def retention_loop(data_dir: Path, delete_after: Optional[date], *,
                         today: Callable[[], date], on_purged: Callable[[], None],
                         interval_s: float = 600.0,
                         sleep: Callable[[float], Awaitable[None]] = asyncio.sleep) -> None
    # checks at once, then every interval_s; purges once, calls on_purged, returns
```

### 4.6 Public feed (B)

`surfaces/quote_wall/feed.py`:

```python
FEED_SCHEMA_VERSION = 1
def create_feed_router(store: ResultsStore, *, clock: Callable[[], float] = time.time) -> APIRouter
def create_feed_app(store: ResultsStore, cors_origins: Sequence[str], *,
                    clock: Callable[[], float] = time.time) -> FastAPI
```

The router serves `GET /v1/quotes`; the host mounts the app at `/feed`, so the
public URL is `GET /feed/v1/quotes`. Models in `surfaces/contract/quote_feed.py`:

```json
{"schema_version": 1,
 "generated_at": "2026-12-09T10:00:00Z",
 "quotes": [{"id": "quote-c-1765280000000-1", "quote": "...",
             "question_id": "q1", "question": "...", "crew": "Blue Herons",
             "published_at": "2026-12-09T09:56:30Z"}]}
```

Only `kind == "quote"` and `active` items, newest first. Header
`Cache-Control: public, max-age=2`. A later incompatible change raises
`schema_version`; additive fields do not.

### 4.7 Curation (C)

`surfaces/quote_wall/curation.py`:

```python
def create_curation_router(*, list_items: Callable[[], list[dict]],
                           set_active: Callable[[str, bool], Optional[dict]],
                           password: Optional[str]) -> APIRouter
```

| route | auth | answer |
|---|---|---|
| `GET /curation/` and `GET /curation/{asset}` (`curation.js`, `curation.css`, `curation-texts.js`, `tokens.css`) | none | the static page |
| `GET /curation/api/items` | Bearer | `CurationList{items: [CurationItem]}`, all quotes, newest first |
| `POST /curation/api/items/{item_id}/active` body `ActiveChange{active: bool}` | Bearer | `CurationItem`; `404` unknown id |

`401` for a missing or wrong password, `503` when `password` is `None` or
empty. Models in `surfaces/contract/quote_curation.py`: `CurationItem{id,
quote, crew, question_id, question, published_at, changed_at, active}`
(times ISO-8601 UTC), `CurationList{items}`, `ActiveChange{active}`.

### 4.8 Audio upload and late transcription (D)

`surfaces/quote_wall/chunks.py`:

```python
CHUNK_BYTES = 32000            # 1.0 s of s16le mono 16 kHz
MAX_CHUNKS = 600               # 10 min per contribution
def seconds_of(pcm: bytes) -> float      # len / 32000
def parse_frame(message: bytes) -> tuple[int, bytes]   # 4-byte BE seq + PCM; ValueError if malformed
class ChunkLedger:
    def add(self, seq: int, pcm: bytes, *, keep: bool) -> bool   # True if new; keep=False records the seq only
    def has(self, seq: int) -> bool
    def contiguous(self) -> int              # k such that 0..k-1 are present
    def missing(self, count: int) -> list[int]
    def kept_in_order(self) -> list[bytes]   # kept PCM sorted by seq
    def forget_audio(self) -> None           # frees every kept PCM buffer
```

`surfaces/quote_wall/late.py`:

```python
def transcribe_late(chunks: Sequence[bytes], open_session: Callable[[], SttAudioSession], *,
                    pace: float = 1.0, sleep: Callable[[float], None] = time.sleep,
                    flush_timeout_s: float = 10.0) -> list[str]
    # final texts in order; sends chunks in the given order, sleeping seconds_of(chunk) * pace between
```

`surfaces/quote_wall/upload.py`:

```python
class ContributionClosed(Exception): ...
class UploadSink(Protocol):
    def known(self, cid: str) -> bool
    def put_chunk(self, cid: str, seq: int, pcm: bytes) -> bool     # True if new; may raise ContributionClosed
    def complete(self, cid: str, count: int) -> list[int]          # missing seqs; [] = accepted
def create_upload_router(sink: UploadSink) -> APIRouter
class MemoryUploadSink:        # reference sink over ChunkLedger, used by D's tests and by the host
    def __init__(self, *, on_chunk: Callable[[str, int, bytes], None],
                 on_complete: Callable[[str, int, list[bytes]], None]) -> None
    def open(self, cid: str) -> None
    def live(self, cid: str, seq: int, pcm: bytes) -> bool          # a live chunk: recorded, not kept
    # on_chunk(cid, seq, pcm) for every NEW chunk (live or uploaded) -> quota, STT
    # on_complete(cid, count, late_chunks_in_seq_order) once, when complete is accepted
```

Routes (prefix `/station`):

| route | body | answer |
|---|---|---|
| `GET /station/health` | - | `204` (reachability probe for the module) |
| `PUT /station/contributions/{cid}/chunks/{seq}` | `application/octet-stream`, 1..32000 bytes, even | `200 ChunkAck{contribution_id, seq, duplicate}`; `404` unknown cid; `409` already complete; `413` too large; `422` odd/empty/seq out of range |
| `POST /station/contributions/{cid}/complete` | `CompleteRequest{count}` (0..600) | `202 CompleteResult{contribution_id, count}`; `409 MissingChunks{missing}`; `404` unknown cid; `409` already complete |

Models in `surfaces/contract/station_upload.py`. No route writes a file.

Browser module `surfaces/quote_wall/static/offline-buffer.js` (ES module, no
dependency):

```js
export const CHUNK_BYTES = 32000;
export const DB_NAME = "cothinker-offline-audio";
export function createStationAudio({ baseUrl, contributionId, onState,
                                     live = true, count = null,
                                     WebSocketImpl = WebSocket, fetchImpl = fetch,
                                     indexedDBImpl = indexedDB, windowImpl = window }) -> {
  pushPcm(arrayBuffer),   // s16le 16 kHz frames of any length; chunked to 1 s inside
  stop(),                 // end of recording: flushes the last partial chunk, completes; returns `done`
  done: Promise<void>,    // resolves after 202 on complete and after the IndexedDB records are deleted
  state(),                // "live" | "offline" | "uploading" | "sent" | "failed"
  pendingAcks(),          // number of live chunks sent but not yet acknowledged
}
// live = false: upload-only (no socket), for buffered contributions after a reload; `count` = final count
export async function countRecords(indexedDBImpl = indexedDB) -> number      // records in both stores
export async function resumePending({ baseUrl, onState, fetchImpl, indexedDBImpl }) -> void  // after a reload
```

IndexedDB `cothinker-offline-audio` version 1: store `chunks` (keyPath
`["contribution_id", "seq"]`, value `{contribution_id, seq, pcm: ArrayBuffer}`)
and store `contributions` (keyPath `contribution_id`, value `{contribution_id,
count: number|null}`). Live socket URL: `<baseUrl as ws/wss>station/audio?contribution=<cid>`.
Offline triggers: socket `close`/`error`, or window `offline`. Reconnect probe:
window `online`, and `GET <baseUrl>station/health` every 3 s while offline.

### 4.9 Station flow block (H): `blocks/quote_station/`

Config (template default, instance override): `questions = [{id, text}, ...]`
(exactly 3 in the template, at least 1 accepted), `crew_max_chars = 24`,
`speak_s = 180`, `poster_s = 20`, `done_s = 8`, `station = "station"`.
Contribution id: `f"c-{int(clock()*1000)}-{n}"`, `n` a counter in block state.
Emits `ViewIntent(id="station:state", block="quote-station", kind="status",
audience="room", payload=<StationState as dict>)` after every change.

### 4.10 Contract models (H): `surfaces/contract/quote_wall.py`

```python
class StationQuestion(BaseModel): id: str; text: str
class StationPoster(BaseModel): quote: str; crew: str; question: str
class StationState(BaseModel):
    phase: Literal["choose", "name", "speak", "poster", "done"]
    questions: list[StationQuestion]
    question_id: str | None = None
    crew: str = ""
    crew_max_chars: int = 24
    contribution_id: str | None = None
    recording: bool = False
    speak_s: int = 180
    started_at: float | None = None
    paused: bool = False
    paused_reason: Literal["quota", "closed"] | None = None
    poster_state: Literal["none", "pending", "ready", "no_quote"] = "none"
    poster: StationPoster | None = None
class TickerLine(BaseModel): text: str; at: str
class QuotePoster(BaseModel): id: str; quote: str; crew: str; question_id: str; question: str; published_at: str
class QuoteWallSnapshot(BaseModel):
    station: StationState | None = None
    ticker: list[TickerLine] = []        # finals of the current contribution, oldest first, at most 6
    posters: list[QuotePoster] = []      # active quotes, newest first, at most 50
class QuoteWallIntent(QuoteWallSnapshot):
    kind: Literal["quote_wall"] = "quote_wall"
    id: str = "quote_wall:room"
```

`surfaces/contract/models.py` (H only): `StageStateSnapshot.quote_wall:
QuoteWallSnapshot | None = None`, and `QuoteWallIntent` joins the `ViewIntent`
union. Fixture scenario `quote_wall` in `surfaces/contract/fixtures/quote_wall/`.

### 4.11 Host (F): `gateway/quote_wall_host.py`

```
python3 -m gateway.quote_wall_host serve --instance DIR --data-dir DIR [--host 127.0.0.1] [--port 8090]
                                         [--fixture-engine REF.txt ...] [--words-per-s 2.5]
python3 -m gateway.quote_wall_host check DIR      # exit 0 "ok", 1 with one error per line
```

```python
def create_host_app(cfg: QuoteWallConfig, *, data_dir: Path,
                    stt_engine: Callable | None,          # open_stt's engine seam; None -> real engine
                    llm_for: Callable[[str], object | None],
                    clock: Callable[[], float] = time.time,
                    today: Callable[[], date] | None = None) -> FastAPI
```

| path | from |
|---|---|
| `GET /snapshot`, `GET /events` | `surfaces.contract.app.create_app(player=QuoteWallPlayer(...))` |
| `POST /station/actions` | host (F) |
| `WS /station/audio?contribution=<cid>` | host (F), frames per Q18 |
| `/station/health`, `/station/contributions/...` | `create_upload_router(MemoryUploadSink(...))` (D) |
| `/curation/...` | `create_curation_router(...)` (C) |
| `/feed/v1/quotes` | `create_feed_app(...)` mounted at `/feed` (B) |
| `/pages/station/` (station page; `?api=/`) | `StaticFiles` over `surfaces/quote_wall/static/` (S) |
| `/pages/capture/{audio-worklet.js,pcm.js,vad.js,gain-calibration.js}` | four explicit read-only routes over `surfaces/inscribe_workshop/static/` (reuse, M:P4) |
| `/pages/room/` (wall: `index.html?api=/&layout=quote-wall`) | `StaticFiles` over `surfaces/room_display/` (W) |

Static pages sit under `/pages/` so that no `StaticFiles` mount shadows an API
route under `/station/` or `/curation/`.

**R2 (review round 1): pages on another origin.** The host adds one
`CORSMiddleware` with `allow_origins = api_cors_origins` (exactly the
configured list, never `*`), `allow_methods = ["GET", "POST", "PUT"]`,
`allow_headers = ["Content-Type", "Authorization"]`, no credentials. It covers
`/snapshot`, `/events`, `/station/*` and `/curation/api/*`; the `/feed` sub-app
keeps its own middleware over `feed_cors_origins` and is not affected. The
WebSocket `/station/audio` checks the `Origin` header before it accepts: no
`Origin`, the host's own origin (same scheme-less host as the `Host` header),
or an origin in `api_cors_origins` is allowed; any other origin is closed with
code `1008` and no audio is read. An empty list is today's behaviour:
same-origin pages only.

### 4.12 Configuration keys (single source: `gateway/quote_wall_config.py`, F)

`instance.toml`:

```toml
[secrets]
curation_password = "EXAMPLE_CURATION_PASSWORD"   # env variable NAME  # pragma: allowlist secret

[quote_wall]
delete_after = 2030-06-30          # TOML date, required
quota_hours = 20.0                 # > 0, required
feed_cors_origins = ["https://www.example.org"]   # list of origins, may be empty
api_cors_origins = []              # R2 (review round 1): origins of pages served elsewhere; empty = same-origin only
late_pace = 1.0                    # optional, >= 0
wall_posters_max = 50              # optional, >= 1

[blocks.quote-station]
questions = [{ id = "q1", text = "..." }, { id = "q2", text = "..." }, { id = "q3", text = "..." }]

[blocks.quote-pick]
criteria = ["...", "..."]
```

Deployment variables (never in the instance repo): `COTHINKER_INSTANCE_DIR`,
the data dir (`--data-dir`), the STT key the in-process engine needs,
`INFOMANIAK_API_KEY`, `COTHINKER_INFOMANIAK_BASE`, `COTHINKER_QUOTE_PICK_MODEL`,
and the curation password variable named above.

## 5. Data and privacy

| rule (issue) | mechanism | test |
|---|---|---|
| audio never stored server-side | PCM lives only in memory (`ChunkLedger`, STT session); live chunks are recorded by seq only; kept late chunks are freed after transcription (`forget_audio`); no route or block writes bytes to disk | e2e walks the data dir after the run: every file must be on the allow-list (`results.sqlite3`, `results.sqlite3-wal`, `results.sqlite3-shm`, `quota.json`, `events.jsonl`, and under `station/` only files ending in `.json`, `.jsonl` or `.lock`), and no file may start with an audio magic (`RIFF`, `OggS`, `fLaC`, `ID3`, `\x1aE\xdf\xa3`) |
| on-device copy only until upload succeeds | IndexedDB records deleted after `202` on `complete` | Chromium test counts records in both stores = 0 |
| stored: transcript, crew, quotes, timestamps | `contributions` and `items` tables | store tests |
| EU/EEA or adequacy processors | engine and model endpoints are deployment variables; the operator documentation names them; nothing in code picks a non-configured service | host `check` and exit-2 test |
| `delete_after` | §4.5, Q23 | fake-date tests (early: untouched; on the date: empty) |
| crew name is a pseudonym | free text, length limit, no speech recognition | block test |

## 6. Single source of truth per concern

| concern | single source |
|---|---|
| look | `surfaces/design/tokens.yaml` (ADR 0023) -> generated `tokens.css` per surface; instance overrides tokens |
| words of the station page | `surfaces/quote_wall/static/station-texts.js` (S) |
| words of the curation page | `surfaces/quote_wall/static/curation-texts.js` (C) |
| words of the wall layout | `surfaces/room_display/texts.js` (W) |
| questions | `quote-station` block config (template default, instance override) |
| selection criteria | `quote-pick` block config (template default, instance override) |
| wire shapes | Pydantic models under `surfaces/contract/` -> generated `openapi.json`, `asyncapi.yaml`, `quote-wall.openapi.json` |
| block event payloads | §4.1-4.3 of this spec, repeated in each block README |
| verbatim rule | `shared/text_match.is_verbatim` |
| published items | `results.sqlite3` via `shared/results_store.py` |
| quota counter | `quota.json` via `shared/speaking_quota.py` |
| host config keys | `gateway/quote_wall_config.py` |

Standard tools: stdlib `sqlite3`, `json`, `asyncio`; FastAPI + its
`CORSMiddleware` and `StaticFiles` (ADR 0017); Pydantic (ADR 0019); browser
IndexedDB, WebSocket, `fetch` (no library); pytest; Playwright with
`context.set_offline`; `ffmpeg` for decoding the CC0 clips in tests.
Custom infrastructure, with the reason no maintained tool fits: the chunk
ledger and upload protocol (resumable upload libraries such as tus need a
server-side file store, which the privacy rule forbids); the quota counter
(one float and two flags, a library would add a dependency for 30 lines).

## 7. Chains, ownership, ADR

Chains (detail and the file ownership table in the plan):

| chain | content | depends on |
|---|---|---|
| ADR | ADR 0034 "Published items with an active flag in a per-instance store (post-moderation)"; PR opens on day 1, status `proposed` | - (nothing waits for its merge) |
| A | `quote_pick` block | - |
| B | results store, public feed, retention | - |
| C | curation router + page, `release` generalisation | B (last task only) |
| D | offline buffer module, chunk ledger, upload router, late transcription | - |
| E | speaking-time quota | - |
| H | `quote-station` block, contract models, fixture scenario | - |
| W | `room_display` layout `quote-wall` | H |
| S | station reference page | D, H |
| F | host, template `quote-wall`, `templates/README.md`, model wiring, contract doc, acceptance | A, B, C, D, E, H, W, S |
| G | private instance repository (described generically) | F |

Changes against D3, with reasons:

- **H is added.** The station flow block and the contract models are needed by
  W, S and F and belong to none of A-G; putting them into F would block W and
  S until the very end.
- **W and S are split out of F.** The wall layout needs only H's models and
  fixtures, the station page only D's module and H's models. As parts of F
  they would wait for all of A-E; split, F shrinks to the host and the
  acceptance, and the critical path is about one week of parallel work plus
  about one week for F.

**ADR chain.** The generalised release data model and the per-instance
store exclude alternatives (per-table in-memory records; JSON state files) and
no accepted ADR covers them (AGENTS.md rule 3). ADR 0034 records Q13, Q14,
Q15 and the post-moderation rule. No code chain imports or links anything
that only exists in the ADR PR. **R3 (review round 1):** the ADR PR opens on
day 1 with status `proposed`; B and C name "ADR 0034 (proposed, PR #<n>)" in
their PR body and do not wait for its merge (AGENTS.md rule 3 asks for the ADR
in its own PR when the decision is made, not for it to be merged before the
code; rule 4 makes its merge a maintainer go, which stays off the critical
path). The ADR keeps status `proposed` until the maintainer accepts it.

Hotspots (files two chains touch) and their order:

| file | chains, in merge order | rule |
|---|---|---|
| `surfaces/contract/models.py` | H only | additive |
| `surfaces/contract/openapi.json`, `asyncapi.yaml` | H, then F | regenerated with `python3 -m surfaces.contract.generate_spec`, never hand-edited; rebase onto newest `origin/main` and regenerate before review |
| `surfaces/quote_wall/__init__.py` | whichever of B, C, D, S lands first | byte-identical content given in the plan, so a second add is a clean merge |
| `surfaces/quote_wall/static/tokens.css` | C and S | generated by `python -m surfaces.design.build --out-dir surfaces/quote_wall/static`, byte-identical |
| `docs/adr/README.md` | ADR only | additive row |

Everything else has exactly one owner.

## 8. Testing

Levels per ADR 0022: L1 next to the code (`<component>/tests/`; `shared/` and
`gateway/` modules in `tests/`), L2 under `tests/contract/` (surface API: the
feed, upload and curation routes against their models), L3 the template run
(`tests/test_quote_wall_template.py`, templates hold no Python), acceptance
in `tests/test_quote_wall_e2e.py` and two Chromium tests. One rule per test;
the plan lists for every task the single-rule mutants its tests kill.

Acceptance mapping:

| issue acceptance | test (chain) |
|---|---|
| L1/L2 per block; verbatim mutant | `blocks/quote_pick/tests/test_quote_pick.py::test_paraphrase_is_dropped_as_not_verbatim` (A) and the plan's per-task tests |
| 3-minute sample -> transcript -> wall -> feed -> curation -> gone in 5 s | `tests/test_quote_wall_e2e.py::test_sample_to_wall_feed_and_back` (F) |
| offline with `context.set_offline`, poster, IndexedDB empty | `tests/test_quote_wall_offline_chromium.py` (F); module-level `surfaces/quote_wall/tests/test_offline_buffer_chromium.py` (D) |
| 60 s budget: 80 % once, refused at 100 % | `tests/test_speaking_quota.py` (E) and `tests/test_quote_wall_quota.py` (F) |
| no audio file after a run | `tests/test_quote_wall_e2e.py::test_no_audio_file_in_data_dir` (F) |
| full suite green | `python3 -m pytest -q` per chain |

## 9. Risks and assumptions (ANNAHME), each with the task that checks it

- **R1** `context.set_offline(True)` may not close an already open WebSocket in
  Chromium. The module therefore also listens to the window `offline` event
  and closes the socket itself. D Task 0 measures it in the pinned Playwright.
- **R2** Late audio is paced at realtime (`late_pace = 1.0`), so a 3-minute
  offline contribution takes about 3 minutes after reconnect before its poster
  appears. Whether the vendor's realtime API accepts faster audio is not
  decided by code (M:P6); the knob exists, the default stays safe.
- **R3** The CI runner may lack `ffmpeg`. F Task 0 checks; if missing, F adds
  an install step to `.github/workflows/tests.yml`. The e2e skips with an
  explicit reason only when run locally without `ffmpeg`.
- **R4** `open_stt` accepts only its one in-process engine name (M:P6); the
  host passes that default engine name with the injected fixture engine in
  fixture mode, and logs "fixture engine" at start so the operator never
  mistakes it.
