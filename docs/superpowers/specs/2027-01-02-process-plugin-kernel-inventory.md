# Process-plugin kernel: inventory

Date: 2027-01-02. One row per plugin (41), template (4), page folder (14) and module (1) of `main` at `c7b5dd27b`, mapped
onto the new kernel. Design: [design spec](2027-01-02-process-plugin-kernel-design.md), section 13.

**This is a plan for the ports, not a source.** The old code stays the spec of each feature until its switch; the port
decides the final shape of its `plugin.json`. Sizes, templates, references and direct writes were read from the code by
`...-design-probe-inventory-facts.py.txt` and `...-design-probe-inventory-io.py.txt`.

How to read the types:

- `name`{...} is an input or output with the fields of its JSON Schema object. `[...]` is a list, `?` an optional field,
  `num` a number, `int` an integer, `enum(...)` a string with fixed values. A field without a type is a string.
- `yes/no` stands for a two-value enum: the kernel has no boolean type yet.
- `utterance` is the speech layer's `{text, t_start, t_end, language?, speaker?, continues?}`.
- `phase` is `{id, title}` from a small new plugin, see "New plugins".
- "Agent orders" are today's agent tools. Each becomes one input, wired from the agent plugin.
- After #482 the folder `blocks/` is `plugins/`; the file names stay.

"Gaps" name issues of the [gap list](2027-01-02-process-plugin-kernel-gaps.md). "Permissions" also lists model slots.

## Plugins

### Wave 1: Meet Dev

| Plugin, today's code | Lines | Inputs | Outputs | Functions | State | Configuration | Permissions | Setups | Pages | Gaps | Wave |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **live-transcript** `blocks/live_transcript/__init__.py:60` | 274 | `utterance` | — | — | lines[{speaker, t_start, text}], live[{item, speaker, t_start, text}], last_final num | — | — | Meet Dev, Reflect | bridge: Meet Dev, stage, room display | — | 1 |
| **voice-attribution** `blocks/voice_attribution/__init__.py:62` | 181 | `utterance` (speaker) | — | — | speaking str, since num, recent[{speaker, last_at}] | hold_s num | — | Meet Dev, Reflect | bridge: stage, room display | speech layer | 1 |
| **meeting-chat** `blocks/meeting_chat/__init__.py:106` | 204 | `answer`{in_reply_to, text} | `question`{text, name} | ask{text, name, reference} | messages[{id, role, name, text, time, reply_to?, status}], asked[{output, reference}] | — | — | Meet Dev, Reflect | bridge: Meet Dev, meeting chat | agent plugin (for real answers) | 1 |
| **status-line** `blocks/status_line/__init__.py:78` | 235 | `activity`{waiting int, running yes/no, last_order}; group mode: `phase`, `piece_progress` | — | — | shown enum(failed, working, backlog, listening), waiting int; a pause is shown by the page | mode enum(meeting, group) | — | InScribe production, Meet Dev, Reflect | bridge: stage, room display | agent plugin (sends `activity`) | 1 |
| **screens** `blocks/screens/__init__.py:113` | 247 | `screen_order`{target, asset} from the agent | `played`{screens[], refused[]} | register{name, width, height, orientation} | screens[{name, width, height, orientation, last_seen, asset?, revision, start_at}] | — | asset store write | Meet Dev | bridge: screens page | asset store; agent plugin; UI delivery | 1 |

### Wave 2: quote wall

| Plugin, today's code | Lines | Inputs | Outputs | Functions | State | Configuration | Permissions | Setups | Pages | Gaps | Wave |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **quote-station** `blocks/quote_station/__init__.py:64` | 228 | `quote`{text} or `no_quote`{reason}; `contribution_closed`{id} | `recording`{op, contribution}; `phase` | choose{option}, name_crew{name}, tap{op} | step enum(choose, name, speak, poster, done), option, crew, left_s | questions[{id, text}], speak_s, poster_s, done_s, crew_max_chars | — | Quote wall | bridge: station page | speech layer (start and stop a recording) | 2 |
| **quote-pick** `blocks/quote_pick/__init__.py:54` | 257 | `contribution`{id, text, question} | `quote`{contribution, text, start, end}; `no_quote`{contribution, reason} | — | last_choice{contribution, source} | criteria[str], min_words, max_words, max_sentences, model_timeout_s | slot: pick a quote | Quote wall | — | model gateway | 2 |
| **release** `blocks/release/__init__.py:79` | 312 | `quote`; workshop: `graph`, `poster`, `prologue`, `themes` | `released`{id, version} | publish{id}, withdraw{id}, activate{id, on yes/no} | items[{id, text, active, at}] | mode enum(tables, items), target | file: public store | InScribe workshop, Quote wall | bridge: quote wall, guest view, room display | permissions; data across meetings (the wall keeps its items) | 2 |

### Wave 3: Reflect

| Plugin, today's code | Lines | Inputs | Outputs | Functions | State | Configuration | Permissions | Setups | Pages | Gaps | Wave |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **timer** `blocks/timer/__init__.py:113` | 308 | `phase`; `agenda_start` | — | step{op}, set_items{items[]} | items[{label, minutes}], current int, drift_s num, ends_at num | items[], deadline?, start_at?, follow_phases yes/no | — | InScribe workshop, Reflect | bridge: stage, room display, workshop pages | — | 3 |
| **speaker-queue** `blocks/speaker_queue/__init__.py:69` | 291 | — | `floor`{holder?, round} | ask_for_floor{name}, done{}, move{index} | holder?, waiting[{person, name}] | — | — | InScribe workshop, Reflect | bridge: stage, room display | — | 3 |
| **speaking-share** `blocks/speaking_share/__init__.py:59` | 373 | `utterance`; `floor`; `phase` | — | — | shares[{speaker, seconds, part}], turns[] | throttle_s, feedback_phase | — | InScribe workshop, Reflect | bridge: room display, workshop pages | speech layer (speakers) | 3 |
| **call-window** `blocks/call_window/__init__.py:58` | 112 | `call_state`{open yes/no, until} from the agent | `call`{op} | tap{op} | open enum(yes, no), until num | — | — | Reflect | bridge: stage | agent plugin (owns the window) | 3 |
| **capture-bullets** `blocks/capture_bullets/__init__.py:119` | 819 | `agent_reply`{text, turn}; table mode: `utterance`, `phase`, `pairs` | `bullet`{section, text, topic?, evidence?} | — | echoes[{t_start, text}] | mode enum(meeting, table), sort_phase | — | InScribe workshop, Reflect | bridge: stage, workshop wall | agent plugin | 3 |
| **topics** `blocks/topics/__init__.py:74` | 1136 | `decision`{topic_change yes/no, title?, confidence} | `topic`{id, title, started_at} | — | current{id, title}, candidate?{title, count} | threshold, min_topic_age_s, titles yes/no | slot: title a topic (when titles are on) | Reflect | bridge: stage, room display | model gateway | 3 |
| **decisions-tasks-questions** `blocks/decisions_tasks_questions/__init__.py:178` | 3044 | `utterance`; `meeting_glossary` | `decision`; `todo`{kind enum(decision, task, question), text, who?, due?} | answer{id, choice} | open[{id, kind, text}] | policy texts, limits per 300 s | slot: decide on a segment | Reflect | bridge: stage, operator console | model gateway; boolean type | 3 |
| **condense** `blocks/condense/__init__.py:254` | 1339 | `topic`; `utterance`; `meeting_glossary`; interview modes: `interview_ended`, `phase` | `summary`{topic, text, quotes[]} | redo{topic}, edit{topic, text} | texts[{topic, text, quotes[]}], not_condensed[str] | mode enum(4), prompt str, heading, summary_of, sweep_every_s | slot: summarise | InScribe workshop, InScribe production, Reflect | bridge: stage, production page | model gateway; asset store (prompt is a file today) | 3 |
| **minutes-document** `blocks/minutes_document/__init__.py:96` | 405 | `bullet`; `summary`; `topic` | `minutes`{asset, revision} | — | asset, revision int, links_dead[str] | — | file: the project's minutes | Reflect | — | permissions; asset store | 3 |
| **mirroring-coach** `blocks/mirroring_coach/coach.py:242` | 731 | `utterance`; `topic`; `agent_reply` | `coach_order`{prompt}; `mirror`{text} | — | last_at num, silent_reason? | coach_delay_s, rhythm yes/no, grounding | slot: mirror, ask or stay silent | Reflect | bridge: stage | model gateway; agent plugin | 3 |
| **knowledge-link** `blocks/knowledge_link/__init__.py:62` | 552 | `topic`; `minutes` | `notes`{topic, notes[{title, path, excerpt}]} | — | notes[{title, path, excerpt}] | project_dir | file (read): the project's notes | Reflect | bridge: stage | permissions | 3 |
| **graph** `blocks/graph/__init__.py:116` | 652 | `topic`; `minutes`; `summary`; results mode: `terms` | `graph`{nodes[], edges[]} | — | nodes[{id, label, kind}], edges[{from, to}] | mode enum(session, results), vault_root, vault_exclude | file (read): the project's notes | InScribe workshop, Reflect | bridge: stage, workshop wall, guest view | permissions | 3 |

### Wave 4: InScribe workshop

| Plugin, today's code | Lines | Inputs | Outputs | Functions | State | Configuration | Permissions | Setups | Pages | Gaps | Wave |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **intro-round** `blocks/intro_round/__init__.py:108` | 607 | `phase`; `utterance` | `intro`{seat, text}; `speaks`{seat?} | take_role{seat, role}, start{}, skip{} | seats[{seat, role?, name?, mic enum(yes, no)}], turn int, left_s | persons, per_person_s, blink_s, roles, icons | slot: find the role in speech | InScribe workshop | bridge: workshop phone, wall, floor | several tables; model gateway | 4 |
| **interview-round** `blocks/interview_round/__init__.py:127` | 1642 | `phase`; `utterance` | `turn`{asks, answers}; `interview_ended`{id, title, lines[]} | start{}, done{}, pass{}, back{}, name{title} | turn{asks, answers, left_s}, round int, deck[str], recordings[{id, title}] | mode enum(seats, recording), table, laps, max_s, questions, roles, positions | — | InScribe workshop, InScribe production | bridge: workshop phone, production page | several tables (workshop only) | 4 |
| **interview-questions** `blocks/interview_questions/__init__.py:139` | 1143 | `utterance`; `turn`; `terms`; `phase` | `offer`{list, items[]}; `questions`{items[]} | swap{seat}, take{seat, id} | per_seat[{seat, question}], list[{id, text, done}] | mode enum(own, long), cue, model, deadline_s, min_interval_s, own_minimum | slot: phrase a question | InScribe workshop, InScribe production | bridge: workshop phone, production page | model gateway; several tables (workshop only) | 4 |
| **capture-terms** `blocks/capture_terms/__init__.py:85` | 709 | `utterance`; `evaluation`; agent order `set_terms` | `terms`{items[{form, mentions}]} | confirm{form}, drop{form}, add{form} | terms[{id, label, by, confirmed, quotes[]}] | mode enum(table, board) | slot: collect terms (board mode) | InScribe workshop, InScribe production | bridge: workshop wall, production page | model gateway; several tables (workshop only) | 4 |
| **merge-terms** `blocks/merge_terms/__init__.py:67` | 391 | `terms` | `merged_terms`{items[{form, mentions, aliases[]}]} | — | merged int | threshold num | slot: compare words (embedding) | InScribe workshop | — | model gateway (embeddings, not only text) | 4 |
| **setting-round** `blocks/setting_round/__init__.py:111` | 1052 | `phase`; `utterance` | `setting`{answers[{question, text}]} | next{}, redo{question} | question?, left_s, answers[{question, text, source}] | questions[], slot_s, block_s, tail_s, check_s, limits | slots: answer from speech; check an answer | InScribe workshop | bridge: workshop wall, phone | model gateway; several tables | 4 |
| **contrast-pairs** `blocks/contrast_pairs/__init__.py:82` | 941 | `bullet`; `merged_terms` | `pairs`{pairs[]}; `themes`{themes[]} | — | pairs[{a, b, question}], themes[{label, quotes[]}] | — | — | InScribe workshop | bridge: workshop wall | several tables | 4 |
| **write-text** `blocks/write_text/__init__.py:145` | 8273 | `phase`; `setting`; `pairs`; `bullet`; `scene_card`; agent orders: 9 tools | `scene_text`{scene, version, text}; `prologue`{text} | revise{wish}, accept{scene} | versions[{scene, language, text, final}], progress{step, of} | mode enum(prologue, scene), 14 more | slots: write, edit, check language | InScribe workshop, InScribe production | bridge: workshop phone, production page | model gateway; agent plugin; asset store; several tables (workshop only) | 4 |
| **dramaturgy-checks** `blocks/dramaturgy_checks/__init__.py:194` | 1589 | `scene_text`; `scene_card`; agent orders: 5 tools | `finding`{scene, rule, text} | — | findings[{scene, rule, text}] | mode, max_rounds, judge_model, judge_requires_consent yes/no | slot: judge a scene | InScribe workshop, InScribe production | bridge: production page | model gateway; boolean type | 4 |
| **poster** `blocks/poster/poster.py:335` | 473 | `prologue`; `image`; `phase` | `image_order`{prompt, width, height, ref}; `poster`{asset} | — | step, asset? | title_prompt, motif_prompt, style, width, height | slot: title and motif; asset store write | InScribe workshop | bridge: workshop wall, guest view | model gateway; asset store; several tables | 4 |
| **image-generation** `blocks/image_generation/__init__.py:71` | 97 | `image_order` | `image`{asset, ref} | — | running int | provider, model | slot: make an image | InScribe workshop | — | model gateway (images); asset store | 4 |
| **feedback-round** `blocks/feedback_round/__init__.py:104` | 188 | `phase`; `utterance` | `feedback`{seat, text} | start{}, done{} | open enum(yes, no), entries[{seat, text}] | phase_id | — | InScribe workshop | bridge: workshop phone | several tables | 4 |

### Wave 5: InScribe production

| Plugin, today's code | Lines | Inputs | Outputs | Functions | State | Configuration | Permissions | Setups | Pages | Gaps | Wave |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **piece-model** `blocks/piece_model/__init__.py:45` | 2104 | agent orders: 25 tools | `scene_card`; `piece_progress`{rev, scenes, done}; `text_refused`{scene, reason} | edit{path, text}, undo{} | piece{title, frame, figures[], scenes[], questions[], decisions[]}, rev int | — | — | InScribe production | bridge: production page | agent plugin | 5 |
| **quote-anchoring** `blocks/quote_anchoring/__init__.py:78` | 603 | `interview_ended`; agent orders: 7 tools | `passage`{scene, text, source, t_start} | — | index[{interview, lines int}], passages[{scene, text, status}] | — | slot: propose passages | InScribe production | bridge: production page | model gateway; agent plugin | 5 |
| **characters** `blocks/characters/__init__.py:57` | 408 | `scene_text`; agent orders: 3 tools | `character_sheet`{figure, language, manner} | — | sheets[{figure, language, manner, source}] | — | — | InScribe production | bridge: production page | agent plugin | 5 |
| **forms-styles** `blocks/forms_styles/__init__.py:86` | 344 | agent orders: 4 tools | `scene_form`{scene, form, style} | — | choices[{scene, form, style}] | music_forms yes/no | — | InScribe production | — | agent plugin; boolean type | 5 |
| **translation** `blocks/translation/__init__.py:76` | 289 | agent order `translate_scene`{scene, to} | `scene_text` | — | versions[{scene, language, text}] | second_language_from_phase | slot: translate | InScribe production | bridge: production page | model gateway; agent plugin | 5 |
| **research** `blocks/research/__init__.py:70` | 432 | agent orders: 2 tools | `claim`{text, source, evidence} | — | questions[str], claims[{text, source, evidence}] | search_url, fetch_url | slot: propose questions; hosts: search service, any page it finds | InScribe production | bridge: production page | model gateway; permissions; plugin tools; agent plugin | 5 |
| **choice-list** `blocks/choice_list/__init__.py:48` | 233 | `offer`; agent orders: 2 tools | `choices_done`{list, items[]} | choose{item, answer}, edit{item, text}, done{} | lists[{id, items[{id, text, answer?}]}] | — | — | InScribe production | bridge: production page | agent plugin | 5 |
| **conversation-agent** `blocks/conversation_agent/__init__.py:65` | 385 | `utterance`; `phase`; `question` | `answer`; one output per tool it may use | say{text} | thread[{role, text, time, status}], running yes/no | prompt, entry_text, threshold | slot: talk with the group; slot: short answers | InScribe production | bridge: production page | model gateway; agent plugin (this is one) | 5 |
| **export** `blocks/export/__init__.py:78` | 608 | `scene_text`; `interview_ended`; `passage`; agent orders: 5 tools | `exported`{asset, kind} | export{kind, language}, tick_need{id} | files[{asset, kind, at}], needs[{section, text, done}] | pdf yes/no | asset store write; a program: PDF renderer | InScribe production | bridge: production page | asset store; permissions; agent plugin | 5 |

### Rule breaks a port has to solve

- Imports another plugin: `dramaturgy_checks` imports `write_text`, `piece_model` imports `write_text`. Both must be free of it before their port.
- Writes files itself: `decisions_tasks_questions` (decider.py:368); `export` (pdf.py:60); `screens` (__init__.py:184, __init__.py:224); `write_text` (prologue/prologue_time.py:38, prologue/prologue_fast.py:318, prologue/scene.py:119, prologue/scene.py:617, prologue/scene.py:654, prologue/prologue_orchestrator.py:388, prologue/table_files.py:134, prologue/table_files.py:73, prologue/table_files.py:83, prologue/table_files.py:92, prologue/table_files.py:102, prologue/textfiles.py:112). `export` writes only into a temporary folder. On the new side each write is an asset or a granted file permission.

## New plugins

These have no old plugin behind them; today the host does their work.

| Plugin | Inputs | Outputs | Functions | State | Permissions | Setups | Gaps | Wave |
|---|---|---|---|---|---|---|---|---|
| **agent** (answers typed and spoken orders; today `gateway/call_lane.py`, `gateway/agent_lane.py`) | `utterance`; `question`; `played` | `answer`; `activity`; `screen_order`; one output per tool of another plugin | — | waiting int, running yes/no, last_order enum | slots: notice that it is spoken to; answer | all but quote wall | model gateway; agent plugin | 1 |
| **phase-guide** (today `shared/phases.py`) | `phase_done`? | `phase`{id, title} | go_to{id}, next{} | current, phases[{id, title}] | — | quote wall, InScribe | — | 2 |
| **meeting-glossary** | `utterance` | `meeting_glossary`{entries[{form, meaning, confirmed}]} | confirm{form}, edit{form, meaning} | entries[] | slot: collect terms | Reflect | data across meetings; model gateway | 3 |
| **task-distributor** | `todo` | `task`{text, who, state} | send{id} | tasks[{id, text, who, state}] | plugin tool: send a message | Reflect | plugin tools; permissions | 3 |

The speech layer is a program beside the kernel, not a plugin: `next/speech/live`, next to the imported playback.

## Templates become setups

| Template | Entries | Setup | What does not carry over as it is | Wave |
|---|---|---|---|---|
| `templates/meet-dev/template.toml` | 5 | `next/setups/meet-dev.json`: speech, agent, 5 plugins | `surfaces`, `rules` and the one phase: rules go into the agent's configuration | 1 |
| `templates/quote-wall/template.toml` | 3 | `next/setups/quote-wall.json` plus phase-guide | 5 phases; the host injects the public store (`gateway/quote_wall_host.py`), which becomes configuration plus a file permission | 2 |
| `templates/reflect/template.toml` | 16 | `next/setups/reflect.json` | prompt files per language become configuration text | 3 |
| `templates/inscribe/template.toml` | 36 | `next/setups/inscribe-workshop.json` and `inscribe-production.json` | `runs_in = "table"`: one node per table and plugin, blocked by "several tables". `state_scope = "group"`: one meeting per group, continued by its ID. 12 + 7 phases. `condense` twice in production: two plugin nodes of one plugin | 4, 5 |

## Pages (`surfaces/`)

A page is not a plugin (imported record "UIs are not plugins"). "Bridge UI" means: the old page keeps running, the
adapter feeds it from plugin state.

| Folder | What it is | On the new side | Gaps | Wave |
|---|---|---|---|---|
| `surfaces/meet_dev` | page: transcript and chat | bridge UI; the adapter serves it already | — | 1 |
| `surfaces/meeting_chat` | page: chat | bridge UI; the adapter serves it already | — | 1 |
| `surfaces/room_display` | page for a projector | bridge UI; transcript and chat answer today, more fields per wave | — | 1 |
| `surfaces/screens` | one page per room screen | bridge UI; the adapter gets `screens` and a route for the content | asset store; UI delivery | 1 |
| `surfaces/contract` | old contract server and its models | stays as the adapter's back end until the last bridge UI goes | — | 6 |
| `surfaces/design` | design tokens | stays; single source of the look (ADR 0023), also for new pages | UI delivery (tokens for new pages) | — |
| `surfaces/quote_wall` | station page, public feed, curation, late upload | station: bridge UI. Feed and curation: read and call the `release` plugin. Late upload: part of the speech layer | permissions; speech layer | 2 |
| `surfaces/operator_console` | page for the operator | bridge UI, then a page that gives kernel commands | UI delivery | 3 |
| `surfaces/operator` | operator contract and server | goes with the operator console | — | 6 |
| `surfaces/external_display` | wall, floor and room projection | bridge UI from plugin state | — | 4 |
| `surfaces/inscribe_workshop` | phones, one link per seat | bridge UI; needs who-sits-where per person | several tables | 4 |
| `surfaces/feedback_recorder` | records spoken feedback, no transcript | stays a program of its own; touches no plugin | — | 4 |
| `surfaces/guest_view` | public results | bridge UI, reads the `release` plugin's state | data across meetings | 4 |
| `surfaces/inscribe_production` | group page with chat and phase bar | bridge UI first; the most likely page to be rebuilt | UI delivery | 5 |

The stage (`stage/`) is not under `surfaces/`, but it shows most of Reflect: a bridge UI in wave 3.

## Module

| Item | On the new side | Wave |
|---|---|---|
| `modules/example_echo` (`modules/example_echo/module.py`) | No counterpart: modules add tools and phases to the old host. Its job, the smallest worked example, is done by the imported test plugins. Deleted with the old side | 6 |

## Counts

| Wave | Plugins ported |
|---|---|
| 1 | 5 |
| 2 | 3 |
| 3 | 12 |
| 4 | 12 |
| 5 | 9 |
| all | 41 |
