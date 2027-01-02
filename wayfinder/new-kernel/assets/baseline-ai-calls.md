# Baseline: AI calls and tokens per segment

Asset of the ticket "Baseline: AI calls and tokens per segment today". Behaviour spec: `origin/main` at `f1f270cad3f82416e61594b08abe66788103f167`.

Tags: **measured** = counted in the offline replay below; **derived from code** = read from the code path; **estimated** = chars/4 or a guess with stated basis.

## How it was measured

- Offline replay of `tests/fixtures/reflect_meeting.jsonl` (40 German lines, 3 speakers, 415 s, mean 66 chars per line) through the real `gateway/consumer.py`, served as STT finals at real speed.
- Consumer flags: the demo service's (`--policy --lanes --max-batch 2000 --mode sitzung`), `--template reflect` or `meet-dev`, and one run with `--correct` added.
- Counting shim (`sitecustomize.py`): intercepts every non-loopback `urllib` request, logs model, prompt sizes and caller, and answers with a minimal schema-valid reply. All other outbound sockets are refused; none were attempted. Lane workers are replaced by a recording worker that logs each turn's prompt. No key, no paid call, no data out.
- Decider (`COTHINKER_DECIDER=jev`) answered by the shim. Two variants: **random** (hash-based answers, so topics change and orders fire) and **quiet** (every yes/no answer 0, so nothing fires). Real behaviour lies between them.
- Rig: [baseline-ai-calls-rig/](baseline-ai-calls-rig/) (`drive.py`, `sitecustomize.py`, `worker.py`, `analyze.py`).

**What the replay cannot show.**
- Output tokens: replies are fake.
- Hermes tool rounds inside one agent turn: each turn counted here is 1 prompt, but the live worker runs N model rounds and adds its own system prompt and tool schemas.
- Coach turns: the fake replies put no topic on the stage, so the coach never fired.
- Fixture segments are short (66 chars). A real meeting's median is about 1,161 chars per segment (segmenter docstring), so real meetings have fewer, larger segments.

## Per template

Per segment = per segmenter segment. In this fixture every final became its own segment (40 finals, 40 segments). Tokens are input tokens, chars/4.

| Template | Model requests / segment | Input tokens / segment | Requests / min | Input tokens / min | Tag |
|---|---|---|---|---|---|
| reflect (demo flags, random decider) | 2.7 (109 / 40) | 1,110 (44.6k / 40) | 15.8 | 6.5k | **measured** (fake replies) |
| reflect (demo flags, quiet decider) | 1.75 (70 / 40) | 700 (27.8k / 40) | 10.1 | 4.0k | **measured** |
| reflect + `--correct` (random) | 3.7 (149 / 40) | 1,470 (58.7k / 40) | 21.6 | 8.5k | **measured** |
| meet-dev | 0.025 (1 / 40, one wake-word call) | 10 | 0.1 | 58 | **measured** |
| quote-wall | 0 per segment; 1 quote-pick call per finished contribution | ~500–900 per contribution | — | — | **derived from code** |
| inscribe | 0 in live runs: no production host hands its blocks a model | 0 | — | — | **derived from code** |

Agent turns are multi-round. If an orders turn averages 3 Hermes rounds (estimated; one live call once took 11), reflect (random) becomes about 4.2 requests per segment. That is close to the earlier guess of 6–7 only with long turns or `--correct` on.

## reflect, per block and gateway part

| Part | Trigger | Calls (40 segments) | Per segment | Avg input tok | Output tok | Model / provider | Tag |
|---|---|---|---|---|---|---|---|
| Decider, per-segment question set | every segment | 40 | 1.0 | 547 (max 582; code's own estimate at chars/3: 694) | numbers only, ~100–200 | `typesafe/jev-1.13` / OpenRouter | **measured** / output **estimated** |
| Decider, level-2 follow-up (policy) | while a stage ask is open or the meeting mode is undecided | 30 (quiet: 29) | 0.75 | 226 | ~50–100 | same | **measured** (rate depends on answers) |
| Orders turn (main lane, serial worker) | level 2 queues an order | 30 (quiet: 0) | 0–0.75 | 352 (first turn 2.7k with the full agent prompt; others 160–780) | JSON reply ~300–800 | `claude-opus-5` / `custom:anthropic_plan` via Hermes | count **measured**, rounds and output **estimated** |
| Call lane | wake word or typed chat message | 1 | 0.025 | 402 (window of up to 40 utterances, grows to ~2.5k) | short answer | same, `--no-history` | **measured** |
| condense | topic closes | 8 (4 topics × 2; the retry fired because the fake reply had no topic) (quiet: 0) | 0.1–0.2 | 612 (system 244 + topic segments) | ≤ 2048 cap, ~150–400 | `google/gemma-4-31B-it` / Infomaniak | count **measured**; real retry rate unknown |
| Correction (`--correct`, off in the demo) | every STT final | 40 | 1.0 per final | 352 (system 208 + glossary + previous line + line) | ≤ 1024 cap, ~ line length | gemma-4-31B, falls back to Ministral-14B, up to 3 tries | **measured** |
| mirroring-coach | ≤ 1 per confirmed topic, 45 s after confirmation | 0 (fake replies set no topic) | ≤ 1 per topic | ~1.5–2.5k + Hermes overhead | one line, ~50–150 | Anthropic plan via its own lane | **derived from code** |
| topics (titles) | per confirmed topic | 0 (`titles = false`) | 0 | ≤ 600 | ≤ 15 | claude-haiku-4-5 via local proxy | **derived from code** |
| capture-bullets, topics (detection), minutes-document, knowledge-link, timer, speaker-queue, speaking-share, status-line, graph, voice-attribution, call-window, live-transcript, meeting-chat | — | 0 | 0 | — | — | — | **measured** (no request seen) and **derived from code** |

Growth with meeting length (**derived from code**):
- decider: capped at a 3,000-token target, hard cap 32,000;
- call and coach windows: roll at 40 utterances;
- correction: grows with the glossary;
- serial path without `--lanes`: Hermes history is re-sent every turn, so input grows roughly quadratically over a meeting.

## meet-dev, quote-wall, inscribe

- **meet-dev**: no block calls a model. Cost per ordinary segment is 0. One call-lane agent turn per wake word or chat message (~400 tok in, growing with the window). **measured** + **derived from code**.
- **quote-wall**: `quote-pick`, 1 call per finished contribution (one speaker turn, ≤ 180 s). Prompt: system ~200 tok, criteria ~40, question and transcript ~400–600. Cap 2048 out, ~50–150 expected. Same Infomaniak model unless `COTHINKER_QUOTE_PICK_MODEL` is set. No retry; it falls back to the longest unit. **derived from code**.
- **inscribe**: model calls exist only on paths no live host wires at this commit:
  - interview-questions: per utterance, ≤ 1 per 3 s while a round is open;
  - setting-round: a check every 60 s, plus one answer call per question;
  - conversation-agent: 1 turn per ≥ 1,200 chars of buffered speech at ≥ 90 s spacing;
  - condense sweeps every 30 s;
  - write-text, research, dramaturgy judge, translation, piece-model: on a tool call or button.

  The workshop table runtime passes no `llm_for` or `agent_for`, and no production `SessionHost` builder does either. **derived from code**.

## Not per segment

- Timers and ticks: the coach's 45 s delay after a topic; condense sweeps every 30 s (inscribe); setting-round check every 60 s (inscribe).
- Thought-end (`--thought-end combo`, off by default): local ONNX or CPU model, no API call.
- Batching: on the serial path, queued segments merge into one turn up to `--max-batch` chars (2,000 in the demo); wake-word segments are never merged.
- Speaker embedding (`--speakers`): a self-hosted service, per utterance of 4 s or longer.

## Checklist for a real-model measurement (human)

Needed for output tokens, Hermes rounds per turn, coach turns and real order rates. It sends meeting text to OpenRouter (US), Infomaniak and the Anthropic plan, so use invented speech only.

1. **Feed.** `python3 deploy/replay_stt.py` serving `tests/fixtures/reflect_meeting.jsonl` (invented). Better: a longer invented meeting with realistic segment length (≥ 30 min, ~1,000 chars per segment).
2. **Env.**
   - `INFOMANIAK_API_KEY`, `OPENROUTER_API_KEY` and `COTHINKER_DECIDER=jev`;
   - the Hermes worker Python and profiles as in `demo/systemd/cothinker-demo-consumer.service` (`LANE_MODEL`, `LANE_PROVIDER`, `HERMES_PYTHONPATH`, the profile dirs for main, call and coach).
3. **Command.** The demo service's `ExecStart` with `--stt http://127.0.0.1:<replay port>`, once with `--template reflect` and once with `--template meet-dev`. Optionally a third reflect run with `--correct`.
4. **Log.**
   - **Decider:** the session's `decisions-<date>.jsonl` already has `tokens_in`, `tokens_out` and `cost_usd` per call.
   - **Agent:** worker.py returns `result["usage"]` per turn, but the consumer drops it. Wrap `WorkerClient.run` (`gateway/worker.py`) in a scratch copy to log usage and the number of rounds per turn.
   - **Infomaniak:** log `ChatReply.usage` in `gateway/infomaniak_chat.Client.chat`.
   - **Alternative:** run the rig's `sitecustomize.py` changed to pass through (log the request and the response `usage` instead of faking). Hermes uses its own HTTP client, so the worker needs the usage log anyway.
5. **Report.** `analyze.py <run dir>` for counts and input sizes. Add output tokens and rounds from the logs above.

## Impacts on the Model gateway

- **Volume.** The per-segment classifier, not the agent, dominates call count: 1–1.75 decider calls per segment. The agent dominates tokens and latency. The gateway must carry many small structured calls next to a few long multi-round agent turns.
- **Providers.** Four routes today, with separate keys and no shared accounting: OpenRouter (decider, US), Infomaniak (condense, correction, quote-pick, embeddings; EU), Anthropic plan through Hermes (lanes, coach), and a local proxy (titles, prologue). The gateway needs one usage record per call (caller plugin, model, tokens in and out, latency, cost). Today only the decider logs usage, and the agent's usage is computed and then dropped.
- **Priority.** Wake-word calls must overtake orders turns and condense calls. The old code does this with separate lanes, and the gateway needs a priority lane.
- **Budgets.** Prompts are bounded by plugin-side trimming (decider 3k target, 40-utterance windows). The gateway should enforce a per-plugin cap rather than trust each plugin.
- **Data rule.** The decider sends meeting text to a US provider. A gateway-level region policy per plugin makes that explicit.
