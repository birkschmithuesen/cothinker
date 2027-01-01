# Building blocks — inventory of what the code does today

Every Python source module of this repository maps to **exactly one**
target: a building block, a part of the STT module, a surface, the core
runtime behind the five APIs (see [target.md](target.md)), or `retire`.
The machine-checked mapping is the fenced `inventory` block at the end of
this file: `inventory_check.py` verifies that every source file has exactly
one known target. The tables below are maintained by hand; nothing
regenerates them, so their line counts are approximate and can lag the tree
(`--table` prints current per-target counts).

**Used by:** `core` = part of the single code base this repository holds
today. `Reflect` = a block that `templates/reflect/template.toml` lists (16
blocks today, all built here; see the Reflect check below). `InScribe`,
`one-day format` and `inscribe` = blocks the InScribe template or the
one-day format uses. Templates live in `templates/` (`reflect`, `inscribe`,
`meet-dev`, `quote-wall`). **Built** = how many separate source
files implement the target in this repository (always `1×` here — this
inventory counts one code base, not several).

## How to check it

From the repository root:

```bash
python3 docs/architecture/inventory_check.py
```

Expected output (these two lines, with the real counts; exit code 0; `<N>`
stands for the current file count, the same number twice):

```
cothinker@HEAD: <N> source files, <N> mapped, 0 unmapped, 0 stale, 0 unknown targets
OK
```

"Source file" = every `*.py` in the scoped trees (`gateway stage shared stt
graph modules blocks templates surfaces`) that is not under a `tests/`
directory and is not `conftest.py`. `plugins/` (41 block folders),
`templates/` (4 templates, mostly data files) and `surfaces/` (the surface
packages) are all part of that scope. When
code moves, the count changes; a new
module without a row prints `unmapped: <path>` and `FAIL` — this is what
`tests/test_architecture_inventory.py` enforces in the test suite.

`--table` prints the per-target file lists with line counts, for updating
the tables below by hand.

## Blocks

| Block | Group | Source files (lines) | Used by | Built |
|---|---|---|---|---|
| segment (utterance batching) | Capture | `gateway/segmenter.py` 356, `shared/wake_word.py` 67 — 423 | core | 1× |
| topic change | Capture | `plugins/topics/detect.py` 571, `hysteresis.py` 95, `laya_worker.py` 138, `title.py` 202 — 1006 | Reflect | 1× |
| decisions / tasks / open questions | Capture | `plugins/decisions_tasks_questions/{decide,decider,openrouter_jev,policy,policy_runner,questions}.py` — 2688 (`gateway/proposals.py` 68 stays in the session host) | Reflect | 1× |
| capture bullets | Condense + write | `plugins/capture_bullets/__init__.py` 204, `parse.py` 111, `live_notes.py` 228, `mishear.py` 43, `pairing.py` 61, `echo.py` 138 | Reflect | 2× (InScribe Workshop) |
| minutes document | Condense + write | `shared/minutes_format.py` 630, `plugins/minutes_document/__init__.py` 143, `plugins/minutes_document/minutes.py` 235 (the session host's `gateway/raw_transcript.py` writes the file) | Reflect | 1× |
| write text | Condense + write | `plugins/write_text/__init__.py` 248, `plugins/write_text/long/*.py` 2030 (the long format: scene text and stage script from the confirmed cards, revision, shortening, acceptance per language, script notes, stage card, work lines, the length frame and its quarter-factor plan, the post pass and language pass, the frame phase's short-story draft), `plugins/write_text/tools.py` 103 (the two read-only editor tools `pick_questions` and `collect_answers`; the latter replaces the old profile-skill script `collect_answers.py`), `plugins/write_text/prologue/*.py` 5846 (the one-day prologue incl. the editor round, `prologue_editor.py`; the form check `prologue_check.py` it depends on is carried here until the dramaturgy-checks block takes it over) | core | 1× |
| mirroring / coach question | Agent behaviour | `plugins/mirroring_coach/context.py` 130, `coach.py` 588 (the call lane in `gateway/call_lane.py` and scheduling in `lanes.py`/`agent_lane.py` belong to the Agent API) — 718 | Reflect | 1× |
| knowledge link (vault) | Agent behaviour | `plugins/knowledge_link/__init__.py` 123, `plugins/knowledge_link/wiki.py` 408, `shared/wiki_names.py` 49 (`graph/*.py`, the vault-note library, is a core library: `core:session`) | Reflect | 1× |
| status line | Show + share | `plugins/status_line/__init__.py` 147, `group.py` 57, `line.py` 24 — 228 | Reflect | 1× |
| graph (session / results / terms) | Show + share | `plugins/graph/__init__.py` 196, `session_graph.py` 386, `results.py` 70 — 652 | Reflect | 1× |
| speaking share (talk share + room talk time) | Show + share | `plugins/speaking_share/__init__.py` 86, `talk_share.py` 148, `room_talk_time.py` 108 — 342 | Reflect | 1× |
| timer (planned items, drift, projected end) | Time | `plugins/timer/clock.py` 59, `plugins/timer/__init__.py` 164 — 223 | Reflect | 1× |
| speaker queue | Show + share | `plugins/speaker_queue/__init__.py` 149, `queue.py` 82, `round.py` 56 — 287 | Reflect | 1× |
| voice attribution (who is talking right now, by track/STT speaker label) | Show + share | `plugins/voice_attribution/__init__.py` 104, `voice.py` 73 — 177 | Reflect | 1× |
| call window (listen:room open/close by voice, tap, or timeout) | Capture | `plugins/call_window/__init__.py` 108 | Reflect | 1× |
| live transcript (side panel: last 10 finished lines + the in-progress partial) | Show + share | `plugins/live_transcript/__init__.py` 114, `transcript.py` 86 — 200 | Reflect | 1× |
| conversation agent | Agent behaviour | `plugins/conversation_agent/__init__.py`, `grounding.py`, `threshold.py`, `turn.py` | InScribe | 1× |
| merge terms | Capture | `plugins/merge_terms/__init__.py` 120, `term_merge.py` 271 — 391 | core | 1× |
| image generation | Agent behaviour | `plugins/image_generation/__init__.py` 97 | core | 1× |
| scene / operator-view translation | Localization | `plugins/translation/__init__.py` 106, `scene.py` 98, `ui.py` 36 — 240 | — | 1× |
| forms & styles (theatre/music form catalogue, scene forms, writing styles) | Agent behaviour | `plugins/forms_styles/__init__.py` 169, `catalogue.py` 175 — 344 | core | 1× |
| choice list (generic tap list) | Show + share | `plugins/choice_list/__init__.py`, `views.py` | core | 1× |
| setting round (block round, model answer, setting check, hint) | Agent behaviour | `plugins/setting_round/round.py`, `answer.py`, `check.py`, `__init__.py` | InScribe Workshop | 1× |
| feedback round (one-day format's Feedback cue) | Capture | `plugins/feedback_round/__init__.py` 188 | InScribe | 1× |
| poster | Show + share | `plugins/poster/__init__.py`, `agent.py`, `poster.py` | core | 1× |
| interview round (seats mode, recording) | Show + share | `plugins/interview_round/__init__.py` 228, `flow.py` 607, `seats.py` 144, `turns.py` 564, `recording.py` 95 — 1638 | one-day format | 1× |
| intro round (mic check, role finding, introductions) | Workshop flow | `plugins/intro_round/__init__.py` 269, `intro.py` 177, `mic_check.py` 64, `roles.py` 89 — 599 | inscribe | 1× |
| export (script, needs list, interview transcripts) | Show + share | `plugins/export/__init__.py`, `script.py`, `needs.py`, `cues.py`, `transcripts.py`, `pdf.py` | core | 1× |

**Reflect check:** all 12 of the blocks Birk confirmed for Reflect now have
code in this repository — topic change, capture bullets, condense,
decisions / tasks / open questions, minutes document, mirroring / coach
question, knowledge link, status line, session graph, speaking share, timer,
speaker queue. Voice attribution (issue #164) is a 13th block and live
transcript (issue #181) a 14th, both built by their package's `make_block()` (`shared/block_registry.py`);
voice attribution was
deliberately left out of `templates/reflect/template.toml` at first, since
ADR 0010 fixes Reflect at exactly 12 blocks and wiring a 13th into the live
template was a template/ADR decision for the maintainer, not one this
inventory entry could make on its own. Issue #178 (opened by the maintainer,
naming `voice`'s missing live fill as part of its own acceptance criterion)
made that decision: `template.toml` listed `voice-attribution` too, 13
blocks against ADR 0010's fixed 12. Issue #181 (the stage's live transcript
side panel) widens the same, already-named conflict to 14 by adding
`live-transcript` the same way -- not silently papered over either time;
the ADR's own text is unchanged (it is only ever superseded or amended,
never rewritten), and a status-line amendment is the maintainer's call, not
this pull request's. Issue #208 (the meeting chat) adds `meeting-chat` as
the 16th, decided in its own ADR 0027.

## Block → plugin slots

One row per folder under `plugins/`: the event kinds it consumes, what it
produces, whether it calls an AI model, its side effects, and the slot it
takes in the target picture (`capture_terms` and `merge_terms` share the
`glossary` slot). Moving blocks onto declared inputs and outputs starts from
this list. `python3 docs/architecture/inventory_check.py --plugins` checks it
against the code: one row per folder, the consumed kinds equal the `ev.kind`
literals in the folder, and the `ai` flag equals whether the folder uses
`ctx.llm`, `ctx.agent` or another model call.

Expected output (exit code 0):

```
plugins: 41 rows, 41 folders, 0 mismatches
OK
```

```plugins
# folder | consumed kinds | outputs | ai | side effects | slot
call_window | action,block_output | view listen:room; block_output | no | none | capture
capture_bullets | agent_reply,block_output,phase,segment,utterance | bullets (course, decisions, tasks, questions) | no | state file per group | capture
capture_terms | block_output,segment,utterance | view terms:board; block_output term list | yes | state file per group; model call | glossary
characters | block_output | block_output character sheets | no | state file per piece | content-model
choice_list | action,block_output | block_output chosen items | no | state file per list | stage-view
condense | action,block_output,phase,segment,tick | views condense:*, desk:evaluate; block_output text | yes | model call | condense
contrast_pairs | block_output,phase | view sort:pairs; wall themes | yes | state file; agent call | condense
conversation_agent | action,failed,phase,text_delta,utterance | agent turns; text deltas | yes | one agent session per group | agent
decisions_tasks_questions | block_output,segment | view tasks:room; block_output decisions | yes | model call | capture
dramaturgy_checks | block_output | view checks:prologue (findings only) | yes | model call | check
export | action,block_output | view export:needs; artefacts (script, needs, transcripts, pdf) | no | writes artefacts | artefact
feedback_round | action,phase,utterance | feedback entry per utterance | no | state file per seat | workflow
forms_styles | - | form and style catalogue for the agent | no | state file per scene | content-model
graph | block_output | views graph:session, graph:results | no | state file; stage push on change | stage-view
image_generation | block_output | image artefact | no | calls the image provider; writes artefact | artefact
interview_questions | action,block_output,phase,utterance | per-seat question; artefact | yes | model call; state file | agent
interview_round | action,block_output,phase,utterance | views interview:recording, questions:round, seat:presence, turn:control | no | recordings; state file | workflow
intro_round | action,phase,utterance | views intro:desk, vorstellen:room, desk:vorstellen_skip | yes | agent call | workflow
knowledge_link | block_output | block_output matching notes | no | reads the project notes | agent
live_transcript | partial,utterance | views transcript:recent, transcript:partial | no | none | stage-view
meeting_chat | action,block_output | view chat:room; agent answer in thread | no | state file per thread | agent
merge_terms | block_output | block_output merged term list | yes | embedding model call | glossary
minutes_document | block_output | minutes sections; artefact | no | writes artefact | artefact
mirroring_coach | - | mirror, structure or question intent for the room | yes | agent call; state file | agent
piece_model | action,block_output | view phase:offer; versioned piece document | yes | state file with history | content-model
poster | block_output,phase | poster artefact (title, motif, image, quotes) | no | writes artefact; image provider | artefact
quote_anchoring | block_output | quotes anchored to scenes | yes | model call; state file | check
quote_pick | block_output | one verbatim quote per contribution | yes | model call | condense
quote_station | action,block_output,tick | views station:* | no | none | workflow
release | action,block_output | views release:control, release:item | no | none | share
research | - | research questions with verified claims | yes | web search; model call | agent
screens | action,block_output | view screens:register; room screen HTML | no | state file per screen | stage-view
setting_round | action,block_output,phase,tick,utterance | views setting:* | yes | agent call | workflow
speaker_queue | action | views queue:room, participant:name; holder block_output | no | state file for round mode | stage-view
speaking_share | block_output,phase,tick,utterance | views share:room, talk:feedback | no | none | stage-view
status_line | block_output,phase,tick | views status:line, status:group, status:operator | no | none | stage-view
timer | action,block_output,phase | views timer:current, queue:room | no | state file | time
topics | block_output | block_output topic changes with titles | no | none | capture
translation | - | scene version in another language | yes | model call; state file | localization
voice_attribution | tick,utterance | view voice:room | no | none | stage-view
write_text | action,agent_reply,block_output,failed,phase | scene text; editor round; stage script | yes | agent call; files in the session directory | agent
```

## STT module, surfaces, core (not blocks)

| Target | Lines | Files | Used by |
|---|---|---|---|
| STT — server, wire, registry | 1580 | `stt/fundusapps/__init__.py`, `common/__init__.py`, `common/turnid.py`, `stt_server/__init__.py`, `__main__.py`, `app.py`, `args.py`, `backends/__init__.py`, `backends/base.py`, `botland_callbacks.py`, `events.py`, `instance_vocab.py`, `settings.py` | core |
| STT — audio stage | 2148 | `stt/fundusapps/bbb_tap/__init__.py`, `feed_wav.py`, `pcm.py`; `stt_server/audio_clock.py`, `interview_signal.py`, `pcm_source.py`, `sr.py`, `vad.py`, `vad_detectors.py` | core |
| STT — engine Speechmatics EU | 775 | `shared/speechmatics.py` 323, `shared/utterance.py` 175, `stt_server/backends/speechmatics_rt_backend.py` 277 | core |
| STT — engine local Whisper | 178 | `stt_server/backends/whisper_backend.py` 178 | core |
| STT — thought end | 1594 | `stt/fundusapps/stt_server/thought_end.py` 514; `gateway/thought_end.py` 260, `thought_end_live.py` 402, `thought_end_laya_worker.py` 148, `smart_turn_worker.py` 270 | core |
| STT — speaker labels | 1566 | `stt/pipeline/speaker_labels/enroll.py` 606, `split.py` 423, `label.py` 278, `label_llm.py` 259 | core |
| STT — correction | 858 | `gateway/correction.py` 733, `correction_prefilter.py` 125 | core |
| core — session runtime | 5888 | `gateway/consumer.py` 4653, `shared/events.py` 179, `gateway/raw_transcript.py` 172, `sync_safe.py` 204, `timing.py` 207, `conflict_triage.py` 186, `block_host_wiring.py` 197; `shared/phases.py` 82, `shared/__init__.py` 1, `plugins/__init__.py` 9 | core |
| core — Agent API | 1660 | `shared/agent.py` 387, `gateway/worker.py` 576, `lanes.py` 447, `agent_lane.py` 250 | core |
| core — model clients | 614 | `gateway/infomaniak_chat.py` 178, `infomaniak_embed.py` 124, `infomaniak_limiter.py` 312 | core |
| core — Instance API | 211 | `shared/instance.py` 128, `shared/profiles.py` 83 | core |
| core — Module API | 213 | `shared/modules.py` 169, `modules/example_echo/module.py` 44 | core |
| surface — stage | 5197 | `stage/stage.py` 2953, `gateway/stage_state.py` 1618, `gateway/stage_surface.py` 311, `shared/text.py` 54, `stage_image.py` 107, `gateway/stage_texts.py` 154 | core |
| surface — guest view | 85 | `surfaces/guest_view/__init__.py` 13, `app.py` 72 | core |
| retire | 1924 | STT engines the target drops (decision 25) but that are still tracked and still reachable from the engine registry `stt_server/backends/__init__.py` (`get_backend_class`, `BACKENDS`): `stt_server/backends/infomaniak_whisper_backend.py` 475, `vosk_backend.py` 78, `whisper_streaming_backend.py` 303, `_vendored_whisper_streaming/` 980, `test_vosk.py` 88 | — |

## Targets

Every target id used by the file mapping below. `block:*` are building
blocks, `stt:*` parts of the STT module, `surface:*` surfaces, `core:*` the
core runtime behind the five APIs, and `retire` code the target drops.

```targets
stt:server                  STT module — server process, wire API (SSE /events), CLI, settings, engine registry
stt:api-client               STT API (ADR 0002/0003/0004): client side of the /events wire — event type, SSE transport
stt:audio                   STT module — audio stage: sources, audio clock, VAD, mic gate, PCM recording
stt:engine-speechmatics     STT module — engine adapter Speechmatics EU (realtime, diarization)
stt:engine-whisper-local    STT module — engine adapter local Whisper (optional, offline)
stt:thought-end              STT module — text/audio stage: thought end (smart-turn, Laya)
stt:speaker-labels           STT module — text stage: speaker labels, enrollment, name matching, who-read-what
stt:correction               STT module — text stage: correction (display only, never fed back)
core:session                 core session runtime: session host, state store, event bus, traces, sync safety
core:agent                   core Agent API (AgentPort and its adapters)
core:llm                     core model clients (chat, embeddings, rate limit, reply-language guard)
core:instance                core Instance API (instance.toml, content, profiles, languages)
core:module                  core Module API (module/block loader, example module)
core:surface-api              core Surface API (view intents out, user actions in; in-memory intent board)
surface:stage                surface — meeting web view (stage)
surface:guest-view           surface — guest view (read-only released results)
surface:feedback-recorder    surface — feedback recorder (the page a seat phone links to, records a spoken note)
surface:inscribe-workshop    surface — InScribe Workshop (phones, per-seat links, room and tables)
surface:inscribe-production  surface — InScribe Production group page (chat, phase bar, stream, per-group session host)
surface:external-display    surface — External Display (wall, floor and room projection)
surface:screens             surface — screens (fullscreen browsers the agent fills with sandboxed HTML on order)
block:segment                block — utterance batching / turn boundaries
block:topics                 block — topic change
block:decisions-tasks-questions  block — decisions / tasks / open questions
block:condense               block — condense (per-topic text, verbatim quotes)
block:capture-bullets        block — capture bullets (main-turn reply parser)
block:minutes-document       block — minutes document
block:mirroring-coach        block — mirroring / coach question
block:knowledge-link         block — knowledge link (vault notes)
block:conversation-agent     block — conversation agent (group turn over the Agent API)
block:status-line            block — status line
block:release                block — release (publish a session's results to guests)
block:graph                  block — graph (session / results / term graph)
block:image-generation       block — image generation (image request -> artefact, through a configured provider)
block:choice-list            block — choice list (generic tap list: accept/reject/edit)
block:poster                 block — poster (motif, text strip, layout -> one table's announcement poster)
block:write-text             block — write text (prologue, scene, script)
block:quote-anchoring         block — quote anchoring (material index, search, passage selection, verbatim quotes)
block:research                block — research (research questions, bounded web search, verbatim-checked material)
block:speaking-share         block — speaking share (talk share + room talk time)
block:timer                  block — timer (planned items, drift, projected end)
block:speaker-queue          block — speaker queue (tap to request/leave the floor)
block:voice-attribution      block — voice attribution (who is talking right now, by track/STT speaker label)
block:call-window            block — call window (listen:room open/close by voice, tap, or timeout)
block:live-transcript        block — live transcript (side panel: last 10 finished lines + the in-progress partial)
block:forms-styles           block — forms & styles catalogue (theatre/music forms, scene forms, writing styles)
block:meeting-chat           block — meeting chat (typed tasks for the agent, the agent's answers, chat:room)
block:screens                block — screens (free agent output on 2-4 fullscreen browsers, only on order)
block:piece-model            block — piece model (one JSON piece per group, history, undo, read tools)
block:translation            block — scene translation and the operator-view translation cache
block:merge-terms            block — merge terms
block:contrast-pairs         block — contrast pairs (sort step pairs, wall themes, dossier)
block:characters             block — character sheets, speaking style, source, speaker detection
block:interview-questions    block — interview questions (own-question card + long format)
block:setting-round          block — setting round (block round, model answer, setting check, hint)
block:feedback-round         block — feedback round (one-day format's Feedback cue)
block:interview-round        block — interview round, seats mode (turns, seat ring, question deck, start lock)
block:capture-terms          block — capture terms (table mode: words, history, confirmations; board mode: long-format term board)
block:dramaturgy-checks      block — dramaturgy checks: deterministic (mechanics, card fidelity, quote evidence), judge-model, whole-piece
block:intro-round            block — intro round (mic check, role finding, introductions)
block:export                 block — export (stage script, needs list, interview transcripts)
block:quote-pick             block — quote pick (spoken statement -> one verbatim quote from the speaker's own words)
block:quote-station          block — quote station (station recording flow: upload, speaking quota, pick, result)
surface:quote-wall           surface — quote wall (station page, curation page, feed, uploads, gateway host)
retire                       dropped by the target (decision 25 engines)
```

## File mapping — cothinker (this repository)

Scope: `gateway/ stage/ shared/ stt/ graph/ modules/ plugins/ templates/
surfaces/`, every `*.py` outside a `tests/` directory, at `HEAD`.

```inventory cothinker
plugins/__init__.py                                                                core:session
plugins/condense/__init__.py                                                       block:condense
plugins/condense/coverage.py                                                       block:condense
plugins/condense/quotes.py                                                         block:condense
plugins/capture_bullets/__init__.py                                                block:capture-bullets
plugins/capture_bullets/parse.py                                                   block:capture-bullets
plugins/capture_bullets/live_notes.py                                              block:capture-bullets
plugins/capture_bullets/mishear.py                                                 block:capture-bullets
plugins/capture_bullets/pairing.py                                                 block:capture-bullets
plugins/capture_bullets/echo.py                                                    block:capture-bullets
plugins/minutes_document/__init__.py                                               block:minutes-document
plugins/minutes_document/minutes.py                                                block:minutes-document
plugins/speaking_share/__init__.py                                                 block:speaking-share
plugins/speaking_share/room_talk_time.py                                           block:speaking-share
plugins/speaking_share/talk_share.py                                               block:speaking-share
plugins/status_line/__init__.py                                                   block:status-line
plugins/status_line/group.py                                                      block:status-line
plugins/status_line/line.py                                                       block:status-line
plugins/timer/__init__.py                                                         block:timer
plugins/timer/clock.py                                                            block:timer
plugins/decisions_tasks_questions/__init__.py                                      block:decisions-tasks-questions
plugins/speaker_queue/__init__.py                                                  block:speaker-queue
plugins/speaker_queue/queue.py                                                     block:speaker-queue
plugins/speaker_queue/round.py                                                     block:speaker-queue
plugins/voice_attribution/__init__.py                                              block:voice-attribution
plugins/voice_attribution/voice.py                                                 block:voice-attribution
plugins/call_window/__init__.py                                                    block:call-window
plugins/live_transcript/__init__.py                                                block:live-transcript
plugins/live_transcript/transcript.py                                              block:live-transcript
plugins/meeting_chat/__init__.py                                                   block:meeting-chat
plugins/screens/__init__.py                                                        block:screens
plugins/capture_terms/__init__.py                                                  block:capture-terms
plugins/capture_terms/board.py                                                     block:capture-terms
plugins/capture_terms/table.py                                                     block:capture-terms
plugins/topics/__init__.py                                                         block:topics
plugins/topics/detect.py                                                           block:topics
plugins/topics/hysteresis.py                                                       block:topics
plugins/topics/laya_worker.py                                                      block:topics
plugins/topics/title.py                                                            block:topics
gateway/actions_reader.py                                                         core:session
plugins/graph/__init__.py                                                          block:graph
plugins/graph/session_graph.py                                                     block:graph
plugins/graph/results.py                                                           block:graph
plugins/release/__init__.py                                                       block:release
plugins/release/logic.py                                                          block:release
plugins/release/public_graph.py                                                   block:release
plugins/quote_pick/__init__.py                                                    block:quote-pick
plugins/quote_pick/pick.py                                                        block:quote-pick
plugins/quote_pick/reply.py                                                       block:quote-pick
plugins/quote_station/__init__.py                                                 block:quote-station
plugins/quote_station/flow.py                                                     block:quote-station
gateway/quote_wall_config.py                                                     surface:quote-wall
gateway/quote_wall_fixture_engine.py                                             surface:quote-wall
gateway/quote_wall_host.py                                                       surface:quote-wall
shared/results_store.py                                                          core:session
shared/retention.py                                                              core:session
shared/manifest.py                                                               core:session
shared/speaking_quota.py                                                         block:quote-station
plugins/piece_model/__init__.py                                                   block:piece-model
plugins/piece_model/cards.py                                                      block:piece-model
plugins/piece_model/events.py                                                     block:piece-model
plugins/piece_model/follow.py                                                     block:piece-model
plugins/piece_model/gaps.py                                                       block:piece-model
plugins/piece_model/store.py                                                      block:piece-model
plugins/piece_model/texts.py                                                      block:piece-model
plugins/piece_model/tools_read.py                                                 block:piece-model
plugins/piece_model/tools_structure.py                                            block:piece-model
plugins/piece_model/structure.py                                                   block:piece-model
plugins/piece_model/views.py                                                       block:piece-model
plugins/characters/__init__.py                                                    block:characters
plugins/characters/figures.py                                                     block:characters
plugins/characters/manner.py                                                      block:characters
plugins/characters/profile.py                                                     block:characters
plugins/characters/speakers.py                                                    block:characters
plugins/characters/store.py                                                       block:characters
plugins/piece_model/decisions.py                                                   block:piece-model
plugins/piece_model/pending.py                                                     block:piece-model
plugins/piece_model/questions.py                                                   block:piece-model
plugins/piece_model/tools_final.py                                                block:piece-model
plugins/piece_model/tools_decisions.py                                            block:piece-model
plugins/piece_model/tools_pending.py                                              block:piece-model
plugins/piece_model/tools_questions.py                                            block:piece-model
plugins/dramaturgy_checks/__init__.py                                             block:dramaturgy-checks
plugins/dramaturgy_checks/mechanics.py                                           block:dramaturgy-checks
plugins/dramaturgy_checks/card_fidelity.py                                       block:dramaturgy-checks
plugins/dramaturgy_checks/evidence.py                                            block:dramaturgy-checks
plugins/dramaturgy_checks/judge.py                                               block:dramaturgy-checks
plugins/dramaturgy_checks/piece_check.py                                         block:dramaturgy-checks
plugins/dramaturgy_checks/prologue.py                                            block:dramaturgy-checks
plugins/piece_model/readiness.py                                                  block:piece-model
plugins/quote_anchoring/__init__.py                                               block:quote-anchoring
plugins/quote_anchoring/core_quotes.py                                            block:quote-anchoring
plugins/quote_anchoring/index.py                                                  block:quote-anchoring
plugins/quote_anchoring/passages.py                                               block:quote-anchoring
plugins/research/__init__.py                                                      block:research
plugins/research/broker.py                                                        block:research
plugins/research/collect.py                                                       block:research
plugins/research/core_claims.py                                                   block:research
plugins/research/index.py                                                         block:research
plugins/research/questions.py                                                     block:research
plugins/mirroring_coach/__init__.py                                                block:mirroring-coach
plugins/mirroring_coach/coach.py                                                   block:mirroring-coach
plugins/mirroring_coach/context.py                                                 block:mirroring-coach
plugins/image_generation/__init__.py                                              block:image-generation
plugins/translation/__init__.py                                                    block:translation
plugins/translation/scene.py                                                      block:translation
plugins/translation/ui.py                                                         block:translation
plugins/merge_terms/__init__.py                                                    block:merge-terms
plugins/merge_terms/term_merge.py                                                  block:merge-terms
plugins/choice_list/__init__.py                                                    block:choice-list
plugins/choice_list/views.py                                                       block:choice-list
plugins/write_text/__init__.py                                                     block:write-text
plugins/write_text/long/__init__.py                                               block:write-text
plugins/write_text/long/revise.py                                                 block:write-text
plugins/write_text/long/scene.py                                                  block:write-text
plugins/write_text/long/finalize.py                                               block:write-text
plugins/write_text/long/script.py                                                 block:write-text
plugins/write_text/long/stage_card.py                                             block:write-text
plugins/write_text/long/work_lines.py                                             block:write-text
plugins/write_text/tools.py                                                        block:write-text
plugins/write_text/long/lengths.py                                                 block:write-text
plugins/write_text/long/passes.py                                                  block:write-text
plugins/write_text/long/short_story.py                                             block:write-text
plugins/write_text/prologue/__init__.py                                            block:write-text
plugins/write_text/prologue/chat.py                                                block:write-text
plugins/write_text/prologue/label_filter.py                                        block:write-text
plugins/write_text/prologue/language_guard.py                                      block:write-text
plugins/write_text/prologue/languages.py                                           block:write-text
plugins/write_text/prologue/prologue_check.py                                      block:write-text
plugins/write_text/prologue/prologue_editor.py                                     block:write-text
plugins/write_text/prologue/prologue_fast.py                                       block:write-text
plugins/write_text/prologue/prologue_input.py                                      block:write-text
plugins/write_text/prologue/prologue_orchestrator.py                               block:write-text
plugins/write_text/prologue/prologue_premise.py                                    block:write-text
plugins/write_text/prologue/prologue_run.py                                        block:write-text
plugins/write_text/prologue/prologue_run_profiles.py                               block:write-text
plugins/write_text/prologue/prologue_seam.py                                       block:write-text
plugins/write_text/prologue/prologue_time.py                                       block:write-text
plugins/write_text/prologue/scene.py                                               block:write-text
plugins/write_text/prologue/table_files.py                                         block:write-text
plugins/write_text/prologue/textfiles.py                                           block:write-text
plugins/write_text/prologue/themes_file.py                                         block:write-text
plugins/setting_round/__init__.py                                                 block:setting-round
plugins/setting_round/answer.py                                                   block:setting-round
plugins/setting_round/check.py                                                    block:setting-round
plugins/setting_round/round.py                                                    block:setting-round
plugins/condense/discussion.py                                                     block:condense
plugins/condense/feedback.py                                                       block:condense
plugins/feedback_round/__init__.py                                                 block:feedback-round
plugins/poster/__init__.py                                                         block:poster
plugins/poster/agent.py                                                            block:poster
plugins/poster/poster.py                                                           block:poster
plugins/interview_round/__init__.py                                                block:interview-round
plugins/interview_round/flow.py                                                    block:interview-round
plugins/interview_round/seats.py                                                   block:interview-round
plugins/interview_round/turns.py                                                   block:interview-round
plugins/condense/interview.py                                                      block:condense
plugins/condense/phase_summary.py                                                  block:condense
plugins/interview_round/recording.py                                               block:interview-round
plugins/intro_round/__init__.py                                                    block:intro-round
plugins/intro_round/intro.py                                                       block:intro-round
plugins/intro_round/mic_check.py                                                   block:intro-round
plugins/intro_round/roles.py                                                       block:intro-round
plugins/export/__init__.py                                                         block:export
plugins/export/script.py                                                          block:export
plugins/export/needs.py                                                           block:export
plugins/export/cues.py                                                            block:export
plugins/export/transcripts.py                                                     block:export
plugins/export/pdf.py                                                             block:export
gateway/agent_lane.py                                                             core:agent
gateway/api_worker.py                                                             core:agent
gateway/block_host_wiring.py                                                      core:session
gateway/conflict_triage.py                                                        core:session
gateway/consumer.py                                                               core:session
gateway/correction.py                                                             stt:correction
gateway/correction_prefilter.py                                                   stt:correction
plugins/decisions_tasks_questions/decide.py                                        block:decisions-tasks-questions
plugins/decisions_tasks_questions/decider.py                                       block:decisions-tasks-questions
shared/events.py                                                                  core:session
gateway/infomaniak_chat.py                                                        core:llm
gateway/infomaniak_embed.py                                                       core:llm
gateway/infomaniak_limiter.py                                                     core:llm
gateway/call_lane.py                                                              core:agent
gateway/lanes.py                                                                  core:agent
plugins/decisions_tasks_questions/openrouter_jev.py                                block:decisions-tasks-questions
plugins/decisions_tasks_questions/policy.py                                        block:decisions-tasks-questions
plugins/decisions_tasks_questions/policy_runner.py                                 block:decisions-tasks-questions
gateway/proposals.py                                                              core:session
gateway/raw_transcript.py                                                         core:session
shared/minutes_format.py                                                          block:minutes-document
plugins/decisions_tasks_questions/questions.py                                     block:decisions-tasks-questions
gateway/segmenter.py                                                              block:segment
gateway/smart_turn_worker.py                                                      stt:thought-end
gateway/stage_image.py                                                            surface:stage
gateway/screen_marker.py                                                          block:screens
gateway/stage_state.py                                                            surface:stage
gateway/stage_surface.py                                                          surface:stage
gateway/stage_texts.py                                                            surface:stage
gateway/sync_safe.py                                                              core:session
gateway/thought_end.py                                                            stt:thought-end
gateway/thought_end_laya_worker.py                                                stt:thought-end
gateway/thought_end_live.py                                                       stt:thought-end
gateway/timing.py                                                                 core:session
plugins/knowledge_link/__init__.py                                                 block:knowledge-link
plugins/knowledge_link/wiki.py                                                     block:knowledge-link
plugins/forms_styles/__init__.py                                                   block:forms-styles
plugins/forms_styles/catalogue.py                                                  block:forms-styles
plugins/conversation_agent/__init__.py                                             block:conversation-agent
plugins/conversation_agent/grounding.py                                            block:conversation-agent
plugins/conversation_agent/threshold.py                                            block:conversation-agent
plugins/conversation_agent/turn.py                                                 block:conversation-agent
gateway/worker.py                                                                 core:agent
graph/__init__.py                                                                 core:session
graph/graph_build.py                                                              core:session
graph/neighbours.py                                                               core:session
graph/ring_select.py                                                              core:session
graph/seed_note.py                                                                core:session
graph/vault_notes.py                                                              core:session
modules/example_echo/module.py                                                   core:module
shared/__init__.py                                                               core:session
shared/actions_spool.py                                                           core:surface-api
shared/agent.py                                                                   core:agent
shared/block_registry.py                                                          core:session
shared/blocks.py                                                                  core:session
shared/instance.py                                                                core:instance
shared/kernel.py                                                                  core:session
shared/lane_port.py                                                               core:agent
shared/plugin_registry.py                                                         core:session
shared/language_guard.py                                                          core:llm   
shared/llm.py                                                                     core:llm   
shared/mcp_stdio.py                                                               core:session
shared/modules.py                                                                 core:module
shared/phases.py                                                                  core:session
shared/session_runtime.py                                                         core:session
shared/profiles.py                                                                core:instance
shared/templates.py                                                               core:instance
shared/stack_config.py                                                            core:instance
shared/speechmatics.py                                                            stt:engine-speechmatics
shared/surface.py                                                                  core:surface-api
shared/text.py                                                                    surface:stage
shared/stt.py                                                                     stt:api-client
shared/stt_inprocess.py                                                           stt:engine-speechmatics
shared/text_match.py                                                              block:condense
shared/tool_api.py                                                                core:session
shared/utterance.py                                                              stt:engine-speechmatics
shared/wake_word.py                                                               block:segment
shared/wiki_names.py                                                              block:knowledge-link
stage/stage.py                                                                   surface:stage
surfaces/__init__.py                                                             core:surface-api
surfaces/contract/__init__.py                                                    core:surface-api
surfaces/contract/__main__.py                                                    core:surface-api
surfaces/contract/app.py                                                         core:surface-api
surfaces/contract/check.py                                                       core:surface-api
surfaces/contract/fixtures/__init__.py                                           core:surface-api
surfaces/contract/fixtures/meeting/__init__.py                                   core:surface-api
surfaces/contract/fixtures/quote_wall/__init__.py                                surface:quote-wall
surfaces/contract/quote_curation.py                                              surface:quote-wall
surfaces/contract/quote_feed.py                                                  surface:quote-wall
surfaces/contract/quote_wall.py                                                  surface:quote-wall
surfaces/contract/station_upload.py                                              surface:quote-wall
surfaces/quote_wall/__init__.py                                                  surface:quote-wall
surfaces/quote_wall/chunks.py                                                    surface:quote-wall
surfaces/quote_wall/curation.py                                                  surface:quote-wall
surfaces/quote_wall/feed.py                                                      surface:quote-wall
surfaces/quote_wall/late.py                                                      surface:quote-wall
surfaces/quote_wall/upload.py                                                    surface:quote-wall
surfaces/contract/generate_spec.py                                               core:surface-api
surfaces/contract/live_player.py                                                 core:surface-api
surfaces/contract/models.py                                                      core:surface-api
surfaces/contract/player.py                                                      core:surface-api
surfaces/design/__init__.py                                                      core:surface-api
surfaces/design/build.py                                                         core:surface-api
surfaces/meet_dev/sample_states.py                                               core:surface-api
surfaces/meet_dev/screenshots.py                                                 core:surface-api
surfaces/operator/__init__.py                                                    core:surface-api
surfaces/operator/__main__.py                                                    core:surface-api
surfaces/operator/app.py                                                         core:surface-api
surfaces/operator/auth.py                                                        core:surface-api
surfaces/operator/backend.py                                                     core:surface-api
surfaces/operator/check.py                                                       core:surface-api
surfaces/operator/config_backend.py                                               core:surface-api
surfaces/operator/demo_backend.py                                                core:surface-api
surfaces/operator/fixtures.py                                                    core:surface-api
surfaces/operator/generate_spec.py                                               core:surface-api
surfaces/operator/models.py                                                      core:surface-api
surfaces/screens/__init__.py                                                      surface:screens
surfaces/screens/sandbox.py                                                       surface:screens
surfaces/guest_view/__init__.py                                                  surface:guest-view
surfaces/guest_view/app.py                                                       surface:guest-view
surfaces/guest_view/__main__.py                                                  surface:guest-view
surfaces/guest_view/build_states.py                                              surface:guest-view
surfaces/guest_view/entries.py                                                   surface:guest-view
surfaces/guest_view/fixture.py                                                   surface:guest-view
surfaces/guest_view/graph_svg.py                                                 surface:guest-view
surfaces/guest_view/landing.py                                                   surface:guest-view
surfaces/guest_view/pages.py                                                     surface:guest-view
surfaces/guest_view/room_source.py                                               surface:guest-view
surfaces/guest_view/strings.py                                                   surface:guest-view
surfaces/guest_view/reference/render_references.py                                    surface:guest-view
surfaces/feedback_recorder/__init__.py                                           surface:feedback-recorder
surfaces/feedback_recorder/__main__.py                                           surface:feedback-recorder
surfaces/feedback_recorder/app.py                                                surface:feedback-recorder
surfaces/feedback_recorder/build_states.py                                       surface:feedback-recorder
surfaces/feedback_recorder/store.py                                              surface:feedback-recorder
surfaces/feedback_recorder/tokens.py                                             surface:feedback-recorder
stt/fundusapps/__init__.py                                                       stt:server
stt/fundusapps/bbb_tap/__init__.py                                               stt:audio
stt/fundusapps/bbb_tap/__main__.py                                               stt:audio
stt/fundusapps/bbb_tap/cdp.py                                                    stt:audio
stt/fundusapps/bbb_tap/feed_wav.py                                               stt:audio
stt/fundusapps/bbb_tap/pcm.py                                                    stt:audio
stt/fundusapps/bbb_tap/reattribute.py                                            stt:audio
stt/fundusapps/bbb_tap/speaker_attribution.py                                    stt:audio
stt/fundusapps/common/__init__.py                                                stt:server
stt/fundusapps/common/turnid.py                                                  stt:server
stt/fundusapps/stt_server/__init__.py                                            stt:server
stt/fundusapps/stt_server/__main__.py                                            stt:server
stt/fundusapps/stt_server/app.py                                                 stt:server
stt/fundusapps/stt_server/args.py                                                stt:server
stt/fundusapps/stt_server/audio_clock.py                                         stt:audio
stt/fundusapps/stt_server/backends/__init__.py                                   stt:server
stt/fundusapps/stt_server/backends/_vendored_whisper_streaming/__init__.py       retire
stt/fundusapps/stt_server/backends/_vendored_whisper_streaming/whisper_online.py  retire
stt/fundusapps/stt_server/backends/base.py                                       stt:server
stt/fundusapps/stt_server/backends/infomaniak_whisper_backend.py                 retire
stt/fundusapps/stt_server/backends/speechmatics_rt_backend.py                    stt:engine-speechmatics
stt/fundusapps/stt_server/backends/vosk_backend.py                               retire
stt/fundusapps/stt_server/backends/whisper_backend.py                            stt:engine-whisper-local
stt/fundusapps/stt_server/backends/whisper_streaming_backend.py                  retire
stt/fundusapps/stt_server/botland_callbacks.py                                   stt:server
stt/fundusapps/stt_server/events.py                                              stt:server
stt/fundusapps/stt_server/instance_vocab.py                                      stt:server
stt/fundusapps/stt_server/interview_signal.py                                    stt:audio
stt/fundusapps/stt_server/pcm_source.py                                          stt:audio
stt/fundusapps/stt_server/settings.py                                            stt:server
stt/fundusapps/stt_server/track_speaker_resolver.py                             stt:audio
stt/fundusapps/stt_server/sr.py                                                  stt:audio
stt/fundusapps/stt_server/test_vosk.py                                           retire
stt/fundusapps/stt_server/thought_end.py                                         stt:thought-end
stt/fundusapps/stt_server/vad.py                                                 stt:audio
stt/fundusapps/stt_server/vad_detectors.py                                       stt:audio
stt/pipeline/__init__.py                                                          stt:server
stt/pipeline/speaker_labels/__init__.py                                           stt:speaker-labels
stt/pipeline/speaker_labels/enroll.py                                             stt:speaker-labels
stt/pipeline/speaker_labels/label.py                                              stt:speaker-labels
stt/pipeline/speaker_labels/label_llm.py                                          stt:speaker-labels
stt/pipeline/speaker_labels/mic_holder.py                                         stt:speaker-labels
stt/pipeline/speaker_labels/split.py                                              stt:speaker-labels
surfaces/inscribe_workshop/__init__.py                                           surface:inscribe-workshop
surfaces/inscribe_workshop/wire.py                                               surface:inscribe-workshop
surfaces/inscribe_workshop/room.py                                               surface:inscribe-workshop
surfaces/inscribe_workshop/scenario_play.py                                      surface:inscribe-workshop
surfaces/inscribe_workshop/links.py                                              surface:inscribe-workshop
surfaces/inscribe_workshop/strings.py                                            surface:inscribe-workshop
surfaces/inscribe_workshop/app.py                                                surface:inscribe-workshop
surfaces/inscribe_workshop/seats.py                                              surface:inscribe-workshop
surfaces/inscribe_workshop/__main__.py                                           surface:inscribe-workshop
plugins/contrast_pairs/__init__.py                                                block:contrast-pairs
plugins/contrast_pairs/sort.py                                                    block:contrast-pairs
plugins/contrast_pairs/sort_themes.py                                             block:contrast-pairs
plugins/contrast_pairs/dossier.py                                                 block:contrast-pairs
plugins/contrast_pairs/wall_themes.py                                             block:contrast-pairs
plugins/interview_questions/__init__.py                                            block:interview-questions
plugins/interview_questions/_llm.py                                                block:interview-questions
plugins/interview_questions/own_question.py                                       block:interview-questions
plugins/interview_questions/own_question_match.py                                 block:interview-questions
plugins/interview_questions/own_question_sweep.py                                 block:interview-questions
plugins/interview_questions/own_question_sweep2.py                                block:interview-questions
plugins/interview_questions/long.py                                                block:interview-questions
plugins/interview_questions/selection.py                                           block:interview-questions
surfaces/inscribe_production/__init__.py                                          surface:inscribe-production
surfaces/inscribe_production/app.py                                               surface:inscribe-production
surfaces/inscribe_production/dashboard.py                                         surface:inscribe-production
surfaces/inscribe_production/audio.py                                             surface:inscribe-production
surfaces/inscribe_production/extensions.py                                        surface:inscribe-production
surfaces/inscribe_production/group_view.py                                        surface:inscribe-production
surfaces/inscribe_production/limits.py                                            surface:inscribe-production
surfaces/inscribe_production/page.py                                              surface:inscribe-production
surfaces/inscribe_production/session_host.py                                      surface:inscribe-production
surfaces/inscribe_production/design_gate.py                                       surface:inscribe-production
surfaces/inscribe_production/listen_offer.py                                      surface:inscribe-production
surfaces/inscribe_production/fixture.py                                          surface:inscribe-production
surfaces/inscribe_production/guide.py                                            surface:inscribe-production
surfaces/inscribe_production/intro.py                                            surface:inscribe-production
surfaces/inscribe_production/progress.py                                         surface:inscribe-production
surfaces/inscribe_production/phase_complete.py                                    surface:inscribe-production
surfaces/inscribe_production/workbench.py                                        surface:inscribe-production
surfaces/inscribe_workshop/desk.py                                               surface:inscribe-workshop
surfaces/inscribe_workshop/audio.py                                              surface:inscribe-workshop
surfaces/inscribe_workshop/speech_fixture.py                                     surface:inscribe-workshop
surfaces/inscribe_workshop/state_script.py                                       surface:inscribe-workshop
surfaces/external_display/__init__.py                                            surface:external-display
surfaces/external_display/__main__.py                                            surface:external-display
surfaces/external_display/app.py                                                 surface:external-display
surfaces/external_display/display.py                                             surface:external-display
surfaces/external_display/layout.py                                              surface:external-display
surfaces/external_display/render.py                                              surface:external-display
surfaces/external_display/replay.py                                              surface:external-display
surfaces/external_display/scenario.py                                            surface:external-display
surfaces/external_display/room_source.py                                         surface:external-display
surfaces/external_display/strings.py                                             surface:external-display
surfaces/external_display/theme_layout.py                                        surface:external-display
surfaces/external_display/reference/render_references.py                         surface:external-display
```
