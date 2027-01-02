# Partial updates: research

For [Message envelope](https://github.com/rynzaro/cothinker-migration/issues/3), point "Partial updates". Date: 2026-12-19.
Tags: **verified** = code or page read; **inferred** = estimate or reasoning.

## Question

A plugin produces a result piece by piece (AI tokens, a speech line still being spoken, a summary being rewritten). Consumers and UIs should update in place. Where do the pieces go: stream, state, or something else?

## 1. Use cases

| # | Use case | Old repo today | Shape of a piece | Wants the pieces | Wants only the finished item |
|---|---|---|---|---|---|
| U1 | Speech line in progress | STT `TranscriptionEvent` `type: partial/final`, `turn_id`, `partial_seq`, `extending` (`stt/fundusapps/stt_server/events.py`). Gateway forwards partials only to the live-transcript block, then skips everything else (`gateway/consumer.py` ~4266). Block keeps ONE in-progress line per turn, replaces it on each partial, throttles to ≤4/s, clears it on the final (`blocks/live_transcript/transcript.py`). Contract calls it "transient by design", no snapshot (`surfaces/contract/asyncapi.yaml`, `TranscriptPartialIntent`). **verified** | Cumulative text per `turn_id`; can be **revised**, not only extended (`extending: false`) | Transcript strip; later maybe a voice-command plugin (sub-second feedback) | Every other plugin (glossary, topics, minutes, …) |
| U2 | Hermes reply streaming | `AgentPort` yields `text_delta`, `tool_started/finished`, `thinking`, `done`, `failed` (`shared/agent.py`). `run_turn` appends deltas and re-emits view intent `chat:<turn>` with the **whole text so far** + `done`; then one `agent_reply` output with the final text (`blocks/conversation_agent/turn.py`). **verified** | Delta in, cumulative snapshot out, keyed by turn | Chat / room display | Minutes, any plugin reacting to the answer |
| U3 | Pending decision (announce → settle) | Decider emits `pending:<n>`; settle re-emits the SAME intent id (`blocks/decisions_tasks_questions/__init__.py`). **verified** | Keyed provisional item → settled item | Stage (instant visible feedback) | Task/decision lists |
| U4 | Status / progress | `status_line` emits `status:line` only on change (`blocks/status_line`). **verified** | Latest value, no "final" | UIs | Nobody |
| U5 | Summary / scene rewrite | `condense` text per topic; `write_text` long: latest version becomes the scene text, announced as `status` intent. **verified** (README/docstring level) | Whole text per key, replaced | Room display | Minutes, export |
| U6 | Growing glossary / to-do list | `merge_terms` announces the merged list; decisions/tasks list. **verified** (README level) | A collection; items added, changed, removed | UIs (whole list) | Plugins reacting to "term added" |
| U7 | Generic LLM token streaming | Any AI plugin (e.g. scene writing) | Deltas, append-only | UI | Every plugin consumer |

Observations:
- The old system already splits the two: **in-progress values live in keyed view intents (latest value per id, an upsert board, `shared/surface.py` `IntentBoard`); finished results are CoreEvents.** That is approach (b) in all but name. **verified**
- The only plugin-side consumer of partials today is the live transcript. **verified**
- Deltas break under revision: the `extending` flag exists because a delta-computing consumer reposted cumulative text after an STT revision. Snapshots (whole value so far) are safer than deltas. **verified** (comment in `events.py`)
- U4 and U6 are not "partial" at all: they are plain state, plus stream outputs for the changes that count.

## 2. Prior art

| System | Partial | Final | Link between them | Source |
|---|---|---|---|---|
| Pipecat | `InterimTranscriptionFrame`; `LLMTextFrame` tokens | `TranscriptionFrame` (`finalized` flag); `LLMFullResponseStartFrame`/`EndFrame` bracket a reply | Final replaces interim; brackets group tokens | https://docs.pipecat.ai/server/frames/data-frames, https://docs.pipecat.ai/server/frames/overview |
| LiveKit Agents | Interim stream, `lk.transcription_final = false` | Final stream, `= true` | Same `lk.segment_id`; final replaces interim. Docs warn: logging every message creates duplicates | https://docs.livekit.io/agents/build/text/ |
| Anthropic Messages | `content_block_delta` (`text_delta`, `input_json_delta`, `thinking_delta`) | `content_block_stop`, `message_stop` | Block `index`; client reassembles | https://platform.claude.com/docs/en/build-with-claude/streaming |
| OpenAI Responses | `response.output_text.delta` | `response.output_text.done`, `response.completed` | Item/part ids; docs: keep text provisional until `completed` | https://developers.openai.com/api/docs/guides/streaming-responses |
| Vercel AI SDK | `text-start` / `text-delta` / `text-end` with `id`; data part re-sent with same id | Last write per id | "Same ID = update existing part"; `transient: true` parts are sent but **not added to history** | https://ai-sdk.dev/docs/ai-sdk-ui/stream-protocol, https://ai-sdk.dev/docs/ai-sdk-ui/streaming-data |
| Kafka compacted topic | Every record per key in the head | "latest value for each message key is always retained" | Key; tombstone = delete | https://docs.confluent.io/kafka/design/log_compaction.html |
| Phoenix LiveView | Server state (assigns) changes, pushed as diffs | — | State is the truth; stream items freed after render | https://phoenix-live-view.hexdocs.pm/Phoenix.LiveView.html |
| Elm architecture | Model updated per message | — | View is a function of state | https://guide.elm-lang.org/architecture/ |
| Yjs (CRDT) | Binary updates, "commutative, associative, idempotent" | Merged doc | State vectors; `mergeUpdates` | https://docs.yjs.dev/api/document-updates |
| ROS 2 QoS | `keep last` depth N, `volatile` durability, best effort | `transient local` for late joiners | Per-topic QoS chosen by publisher/subscriber | https://design.ros2.org/articles/qos.html |

dora-rs: not checked in depth; no partial-specific mechanism known.

Pattern across all: **partial and final share a key; the final replaces the partial; durable history keeps finals** (LiveKit warning, Vercel `transient`, OpenAI "provisional until completed", old CoThinker transient partial intent).

## 3. Approaches

| | Approach | Kernel sees |
|---|---|---|
| A | Each piece a stream output; content has `part_of`/`replaces: <id>` | Ordinary stream outputs |
| B | In-progress value in plugin **state**; finished item on the **stream** | State changes + stream outputs |
| C | start/delta/end frames on the stream (Anthropic, Vercel, Pipecat) | Ordinary outputs, or kernel reassembles |
| D | Ephemeral, unlogged port (Vercel `transient`, ROS `volatile`) | Outputs it delivers but never logs |
| E | Keyed upsert on the stream + compaction (Kafka, Vercel data parts, old `IntentBoard`) | Outputs with a key; log compacted per key |
| F | CRDT / patches (Yjs, JSON Patch) | Opaque updates, or merges them |

### Approach × criterion

`+` good, `o` workable, `-` poor. **inferred**

| Criterion | A pieces | B state | C frames | D ephemeral | E keyed upsert | F CRDT |
|---|---|---|---|---|---|---|
| Replay determinism (old vs new diff on the stream) | - partial timing varies per run; diff is noise unless filtered | + stream holds finals only | - same as A | + stream clean, but partials gone from replay | o clean after compaction, noisy before | o converges, order-free; heavy |
| Log volume | - every piece (cumulative = O(n²)) | + checkpoints only | o deltas O(n) | + zero | - raw / + compacted | o |
| Latency to UI | + | + (latest-value delivery skips stale values) | + | + | + | + |
| Consumer simplicity (finals only) | - must filter, know `replaces` | + wire the stream port | - must reassemble or filter | + | o must wait for final flag | - CRDT lib in every language |
| Lineage to finished items | o partials get ids nobody should cite | + only finished items have ids | o final has no single id unless end frame carries one | + | - one key, many versions: which one is cited? | - |
| Kernel cost | + nothing | o state wiring + log policy (state exists anyway) | + if agnostic / - if it reassembles | o new port mode | - keys + compaction | - |

Rough log volume, if partials were logged raw (**inferred**): STT at the old 4/s throttle, 2 h meeting, ~60 % speech → ~17k outputs, ~4 MB. One 300-token Hermes reply as cumulative snapshots ≈ 180 KB, as deltas ≈ 30 KB. Volume is affordable; the real costs are replay noise and consumer complexity.

### Use case × approach (overall fit)

| Use case | A | B | C | D | E | F | Note |
|---|---|---|---|---|---|---|---|
| U1 speech line | - | **+** | - (revisions break deltas) | o | o | - | Old system already does B (transient intent + final) |
| U2 Hermes reply | o | **+** | o | o | o | - | Tool started/finished are finished facts → stream |
| U3 pending decision | o | **+** | - | - (feedback must be replayable) | o | - | Announce = state; settle = stream output |
| U4 status | - | **+** | - | o | o | - | Pure state, no final |
| U5 summary rewrite | - | **+** | - | - | o | o | Each accepted version that counts = stream output |
| U6 glossary / to-dos | - | **+** | - | - | o | o (multi-writer case) | List = state; "term added" = stream. Two meetings writing one glossary may later want F |
| U7 LLM tokens | o | **+** | o | o | o | - | Plugin accumulates; state carries text so far |

## 4. Per-port choice

With B as default the author already chooses per port: **stream port or state port**. No `partial: true` flag is needed. What the kernel must provide so the choice works:

1. **State is wireable.** A state port can feed another plugin's input, not only UIs. Delivery is latest-value (conflating): a slow consumer gets the newest value, never a queue of stale ones. Replaces the old bus's "drop for slow consumers".
2. **Several state ports per plugin** (or one state per port, like streams). Today agreed: "latest state per plugin". With one state, every token resends Hermes' whole state. Needs a decision in the envelope ticket.
3. **State log policy per state port**: `checkpoint` (default: log the state in force before each stream output of that plugin, and at stop), `sampled` (≤ N/s, e.g. 4/s as the old throttle), `all` (debug). Undo needs only checkpoints, since it rolls state back by `time` and `from`.
4. **Snapshots, not deltas.** A plugin writes the whole value so far. The kernel may send diffs on the wire later; plugins never see them.
5. **Key convention, not kernel field.** The in-progress entry and the finished stream output share a content key (e.g. `turn_id`) so a UI swaps in place. Type convention; glossary term needed (e.g. "draft").
6. **Timing.** Kernel `time` on state changes, so time-to-first-visible is measurable against the 1 s budget.

Optional later: an `unlogged` state mode (D) for high-rate, worthless-after-the-fact values (audio levels). Not needed for the first slice.

Risks of letting authors choose:
- An author streams tokens on a stream port: log noise, replay diffs fail, every consumer must filter. Mitigation: kernel reports a stream port above N outputs/s on its `dropped`-style diagnostics port; review rule.
- `unlogged` or `sampled` hides what a UI showed: a replay cannot reproduce "what was on screen at 10:42". Mitigation: default `checkpoint`.
- Plugins invent different key names: each UI handles each plugin differently. Mitigation: one recommended key field and type pattern in the plugin guide.
- A plugin consumer reacts to state (partial) instead of the stream: its result depends on timing, so replay is non-deterministic. Mitigation: setup check warns when a state port feeds a plugin input; allow it only for latency-critical cases (voice commands).

## 5. Recommendation

Default: **work in progress lives in state, finished items go on the stream** (approach B). A plugin writes the whole value so far to a state port, keyed by a content field it shares with the finished output; when the item is done, it emits one stream output and clears the entry. The stream stays a log of facts: replay compares finals only, consumers that want results wire the stream and never filter, and only finished items get an `id` others can cite. This matches the old system (transient partial intents, keyed `chat:<turn>`, announce/settle under one id) and every prior art surveyed (final replaces interim; history keeps finals). The kernel must make state wireable with latest-value delivery, allow several state ports per plugin, and log state as checkpoints before each stream output. **Rule for deviating:** if a consumer that missed a piece would be *wrong*, the piece is a finished fact and goes on the stream as its own output (tool started, term added, scene version accepted); if it would only be *late*, it is state. Approach A, C, E or F only when a second ticket shows a concrete consumer that needs every piece in order and cannot work from snapshots; D (unlogged) only for values nobody will ever replay.

Main trade-off: B moves complexity into state (per-port states, conflating delivery, checkpoint logging) and gives up exact replay of partial timing; in return the stream, the log diff and every finals-only consumer stay simple.

Open points for the envelope ticket:
- One state per plugin vs one per port (item 2 above).
- May a plugin input read another plugin's state (needed for voice commands on speech partials)?
- Glossary: name for the in-progress entry ("draft"?) and the shared key.
