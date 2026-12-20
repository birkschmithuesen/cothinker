# Architecture draft_v2: measurements

Measured on 2026-12-20 at `f1f270cad` (origin/main). Every number has the
command that produced it. Run each command from the repository root. The
probe scripts sit next to this file as `*.py.txt`, so the test suite does not
collect them. They are stdlib-only and read-only.

A fact that was read from the code but not executed is marked
`static:`. A fact that could not be verified is marked `ANNAHME:`, together
with what to check.

## M1: AI calls per segment

**Terms.** An *utterance* is one STT final. A *segment* is what the code
calls a `Block` (`gateway/segmenter.py` `BlockBuilder`): several utterances
cut by a pause (2.5 s), a maximum length (90 s) or a wake word.
`block_done` (`gateway/consumer.py:4060`) dispatches one `segment` event per
segment.

### M1a: static call sites reachable from one segment

Commands:

```
grep -n -E "def block_done|session_blocks.dispatch\(\"segment\"|lanes.handle_block\(|queue.enqueue\(b\)|conversation_history=load_history|\"--no-history\"" gateway/consumer.py gateway/worker.py
grep -rln -E "ctx\.llm|ctx\.agent|self\._llm|llm\.complete|\.submit\(" blocks/capture_bullets blocks/topics blocks/decisions_tasks_questions blocks/condense blocks/minutes_document blocks/mirroring_coach blocks/knowledge_link blocks/timer blocks/speaker_queue blocks/speaking_share blocks/status_line blocks/graph blocks/voice_attribution blocks/call_window blocks/live_transcript blocks/meeting_chat --include=*.py
grep -n -E "COTHINKER_DECIDER|lanes|policy" demo/systemd/cothinker-demo-consumer.service
```

Output (abridged to the lines used):

```
gateway/consumer.py:4060:    def block_done(b: Block) -> None:
gateway/consumer.py:4075:        session_blocks.dispatch("segment", {
gateway/consumer.py:4098:                lanes.handle_block(letzter_sprecher[0], b.text,
gateway/consumer.py:4140:            wartend = queue.enqueue(b)
gateway/worker.py:564:                                            conversation_history=load_history())
blocks/condense/__init__.py            (+ interview.py, phase_summary.py: other modes)
blocks/mirroring_coach/coach.py
blocks/decisions_tasks_questions/__init__.py
demo/systemd/cothinker-demo-consumer.service:9:Environment=COTHINKER_DECIDER=jev
demo/systemd/cothinker-demo-consumer.service:33:ExecStart=... gateway/consumer.py --policy --lanes ...
```

Only 3 of the 16 Reflect blocks (`templates/reflect/template.toml`) can
reach a model: condense, mirroring-coach and decisions-tasks-questions. The
other 13 make no model call. Outside the blocks there are the session host's
serial agent turn (`RunQueue` → `gateway/worker.py`), the call lane, and the
per-utterance options correction and speaker labels.

| Caller | Trigger | Request | Text it sends | Default |
|---|---|---|---|---|
| serial agent turn (session host, `RunQueue` → `worker.py:564`) | every segment; under a backlog, waiting segments merge into one turn | 1 agent turn (≥ 1 chat completion; tool loop not limited unless `COTHINKER_MAX_ITERATIONS`) | the segment, plus the **whole session history** replayed (`load_history`) | **on**, unless `--lanes` or `--no-agent` |
| decider (decisions-tasks-questions) | every segment | 1 request | segment + previous 5 segments | off (`COTHINKER_DECIDER` unset) |
| policy runner | each decider result, while a stage question is open or during the first 300 s | 1 extra request | same snapshot as the decider | off (`--policy`) |
| orders turn | a decider result that queued an order | 1 agent turn with history | decided segment + orders | off (`--lanes --policy`) |
| condense | confirmed topic change (not every segment) | 1 chat call, +1 retry at most | all segments of that topic | in the template, but inert without `--lanes`, a decider and `INFOMANIAK_API_KEY` |
| mirroring-coach | at most once per confirmed topic, ≥ 45 s in | 1 agent turn (`--no-history`) | briefing + window of 40–59 utterances | inert without `--lanes` |
| call lane | a segment with the wake word, or a chat message | 1 agent turn | call window + order | off (`--lanes`) |
| correction | every utterance | 1–6 chat calls (2 models × 3 tries) | utterance + previous text + name list | off (`--correct`) |
| speaker labels | an utterance where the rule fires | 1 chat call | attribution window | off (`--speaker-labels`) |

static: trigger conditions and defaults come from reading
`gateway/consumer.py:1703-1726, 1850-1918, 3029-3031, 3289-3297, 3708-3726, 4060-4140`,
`gateway/call_lane.py:474-516`, `blocks/decisions_tasks_questions/{decide.py:435-545, decider.py:63, policy_runner.py:150-166}`,
`blocks/condense/__init__.py:150-153, 259-279, 431-441` and `blocks/mirroring_coach/coach.py:242-275`.

### M1b: dynamic replay

Command (no network, no keys; about 40 s per fixture):

```
python3 docs/superpowers/specs/2026-12-20-architecture-draft-v2-probe-m1-replay.py.txt reflect_meeting.jsonl
python3 docs/superpowers/specs/2026-12-20-architecture-draft-v2-probe-m1-replay.py.txt
```

Output:

```
[default] finals=40 timed_out=False returncode=0
[default] block_enqueued=2 run_started=2
[default] agent_turns=2 decider_calls=0
[demo] finals=40 timed_out=False returncode=0
[demo] block_enqueued=0 run_started=0
[demo] agent_turns=1 decider_calls=2

[default] finals=4 timed_out=False returncode=0
[default] block_enqueued=1 run_started=1
[default] agent_turns=1 decider_calls=0
[demo] finals=4 timed_out=False returncode=0
[demo] block_enqueued=0 run_started=1
[demo] agent_turns=1 decider_calls=1
```

The harness feeds finals 50 ms apart with `--pause 0.5`, so 40 finals become
2 segments. The ratio is what counts, not the segment count. In the default
profile it is 1 agent turn per segment (2/2, 1/1). In the demo shape it is 1
decider call per segment (2/2, 1/1), plus one lane turn per run (coach or
call lane). Condense and correction are not attached, because they need
`INFOMANIAK_API_KEY`.

ANNAHME: the probe does not see the policy runner's extra decide calls,
because they are not written to `decisions-*.jsonl`. To check, count
`decide_fn` calls with a counting fake decider in a test (WP safety net,
task S2).

### M1 result (the number for the ADR)

- **Code defaults: 1 model request per segment.** It is one serial agent
  turn, and it replays the whole session history every time. Per utterance:
  0.
- **Demo profile (`--lanes --policy`, `COTHINKER_DECIDER=jev`): 1–2
  requests per ordinary segment** (decider, plus the policy runner while it
  is active). **Up to about 5–6 on one segment** in the worst case (decider +
  policy + orders turn + coach + condense 1–2), plus the call lane on a
  wake-word segment.
- **The same transcript text goes to up to 5 destinations** in the demo
  profile (decider, policy, orders turn, coach window, condense). Only the
  decider and the policy runner act on every segment; the others act per
  topic or under a condition. In the default profile it goes to 1
  destination, but every earlier segment is re-sent on every turn.

## M2: writers and readers of `buehne.json`

Command:

```
python3 docs/superpowers/specs/2026-12-20-architecture-draft-v2-probe-m2-stage-file.py.txt
```

Output (counts; the file:line rows follow in the probe output):

```
disk-write: 3 sites in 3 non-test files ['gateway/consumer.py', 'scripts/demo-stage.py', 'surfaces/meet_dev/screenshots.py']
publish: 18 sites in 5 non-test files ['blocks/decisions_tasks_questions/policy_runner.py', 'gateway/call_lane.py', 'gateway/consumer.py', 'gateway/stage_surface.py', 'gateway/timing.py']
state-mutate: 24 sites in 4 non-test files ['blocks/decisions_tasks_questions/policy_runner.py', 'gateway/call_lane.py', 'gateway/consumer.py', 'gateway/stage_surface.py']
read: 9 sites in 3 non-test files ['gateway/consumer.py', 'stage/stage.py', 'surfaces/contract/live_player.py']
test files touching the stage file: 22
```

`gateway/timing.py:41` is a docstring line, not a call (checked by reading
it). That leaves **17 publish sites in 4 files**.

| Role | Where (file:line) |
|---|---|
| **disk write, production (exactly one)** | `gateway/consumer.py:2913` `StageWriter.write()` → `write_stage` (`:1944`) → `atomic_write_text` (`gateway/sync_safe.py:58`). The path is set once at `consumer.py:2259`. |
| disk write, dev scripts | `scripts/demo-stage.py:195`, `surfaces/meet_dev/screenshots.py:34` (sample files, not a live session) |
| publish (call the one writer) | `gateway/consumer.py` ×10 (3408, 3663, 3790, 4212, 4245, 4256, 4410, 4731, …), `gateway/call_lane.py` ×7 (620, 804, 861, 869, 885, 917, 923), `blocks/decisions_tasks_questions/policy_runner.py:597`, `gateway/stage_surface.py:162` |
| change the shared in-memory `StageState` | `gateway/consumer.py` (2126, 2416–2427, 2830, 2980, 3406, 3442, 3955, 4002, 4211, 4409), `gateway/call_lane.py` (609, 856, 868, 884, 916, 922), `policy_runner.py` (354, 373, 588), `gateway/stage_surface.py` (230, 330, 378) |
| read | `stage/stage.py:87` (`BUEHNE_JSON`), `:558-560` (`stage_file`), `:1036, 1264, 1507` (`read_stage` callers); `surfaces/contract/live_player.py:103`; `gateway/consumer.py:2960` `restore_stage` (restart) |
| not writers (picture A says otherwise) | `blocks/capture_bullets` (emits `stage_proposal` events only, `__init__.py:12-19`); `blocks/graph/session_graph.py:120` (pure function on a dict); `blocks/mirroring_coach` (emits `ViewIntent("mirror:n")`, `coach.py:31-40`) |

Other session files with more than one writer, from reading the code
(static):

- `results.sqlite3`: `blocks/release/__init__.py:101,107` and `gateway/quote_wall_host.py:361`.
- `protokoll.md`: `MinutesFile` (`gateway/raw_transcript.py:54`, "the one writer"), but before it exists `main()` writes the header (`consumer.py:3235`, `continue_protocol` `:355`).
- `transkript-korrigiert.md`: `CorrectionWorker._append` (`gateway/correction.py:697`) and `write_prefiltered` (`consumer.py:1418`); the two exclude each other through an if/elif.

**M2 result.** `buehne.json` has **one** disk writer. The real
multi-writer is the **in-memory `StageState`**: 4 modules change it at 24
sites. Two of them bypass the writer lock: `call_lane` calls `state.apply`
directly, and `stage_surface` sets fields with `setattr`.

## M3: rename candidates, occurrences per top-level directory

Command:

```
python3 docs/superpowers/specs/2026-12-20-architecture-draft-v2-probe-m3-terms.py.txt
```

The counts are regex matches in tracked text files. `docs/adr` (immutable)
and `docs/superpowers` (plan history) are counted on their own, because the
vocabulary lint allow-lists them.

| term | total | (root) | .github | blocks | demo | deploy | docs | docs/adr | docs/superpowers | gateway | graph | instances | modules | publish | scripts | shared | stage | stt | surfaces | templates | tests | tools |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| block (word) | 8123 | 17 | 0 | 2647 | 56 | 0 | 744 | 153 | 912 | 513 | 6 | 36 | 7 | 1 | 25 | 165 | 79 | 68 | 640 | 158 | 1886 | 10 |
| Block*/block_* (identifier) | 2430 | 0 | 0 | 939 | 21 | 0 | 18 | 8 | 174 | 149 | 0 | 5 | 0 | 0 | 1 | 95 | 2 | 5 | 133 | 0 | 878 | 2 |
| blocks/ (path) | 1170 | 2 | 0 | 517 | 0 | 0 | 276 | 7 | 216 | 17 | 0 | 0 | 0 | 0 | 1 | 3 | 0 | 2 | 52 | 4 | 73 | 0 |
| plugin | 135 | 1 | 0 | 0 | 0 | 0 | 2 | 1 | 96 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 19 | 16 |
| module | 1895 | 19 | 1 | 252 | 8 | 2 | 237 | 51 | 296 | 26 | 4 | 1 | 32 | 4 | 8 | 65 | 165 | 40 | 165 | 2 | 479 | 38 |
| block host | 143 | 0 | 0 | 23 | 2 | 0 | 7 | 4 | 1 | 20 | 0 | 0 | 0 | 0 | 0 | 10 | 0 | 0 | 1 | 0 | 75 | 0 |
| session host | 165 | 0 | 0 | 24 | 0 | 0 | 7 | 4 | 28 | 19 | 0 | 0 | 0 | 0 | 0 | 10 | 0 | 0 | 44 | 3 | 26 | 0 |
| kernel | 4 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 | 1 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| event bus | 205 | 0 | 0 | 4 | 0 | 0 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2 | 0 | 194 | 0 | 0 | 2 | 0 |
| consumer | 975 | 2 | 0 | 45 | 74 | 10 | 56 | 5 | 63 | 108 | 2 | 0 | 0 | 0 | 11 | 16 | 27 | 28 | 23 | 1 | 503 | 1 |
| gateway | 823 | 6 | 1 | 73 | 20 | 4 | 97 | 9 | 130 | 99 | 0 | 2 | 0 | 1 | 27 | 28 | 13 | 43 | 22 | 3 | 240 | 5 |
| lane | 1116 | 1 | 0 | 85 | 95 | 0 | 54 | 49 | 8 | 254 | 0 | 0 | 0 | 0 | 0 | 10 | 1 | 2 | 25 | 2 | 530 | 0 |
| contract | 1313 | 17 | 5 | 78 | 33 | 10 | 133 | 51 | 342 | 15 | 1 | 0 | 3 | 0 | 3 | 10 | 19 | 15 | 388 | 0 | 188 | 2 |
| stage | 1823 | 23 | 9 | 274 | 34 | 31 | 113 | 49 | 166 | 221 | 5 | 0 | 0 | 14 | 28 | 35 | 96 | 24 | 172 | 18 | 503 | 8 |
| buehne/Bühne | 763 | 0 | 0 | 54 | 1 | 0 | 26 | 3 | 69 | 44 | 2 | 0 | 0 | 0 | 8 | 0 | 52 | 0 | 259 | 10 | 233 | 2 |
| screens | 839 | 4 | 0 | 154 | 14 | 0 | 34 | 52 | 18 | 61 | 0 | 1 | 0 | 0 | 1 | 1 | 25 | 4 | 329 | 9 | 126 | 6 |
| surface | 6689 | 42 | 9 | 153 | 17 | 7 | 666 | 185 | 2697 | 107 | 8 | 2 | 0 | 0 | 12 | 39 | 25 | 1 | 1712 | 44 | 659 | 304 |
| operator console | 77 | 1 | 0 | 0 | 2 | 1 | 7 | 3 | 22 | 0 | 0 | 0 | 0 | 0 | 0 | 4 | 0 | 0 | 31 | 0 | 6 | 0 |
| operator view | 9 | 0 | 0 | 6 | 0 | 0 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| desk | 1970 | 0 | 0 | 47 | 0 | 0 | 149 | 0 | 595 | 0 | 0 | 1 | 0 | 0 | 1 | 0 | 1 | 0 | 965 | 1 | 177 | 33 |
| hook | 183 | 2 | 0 | 26 | 0 | 0 | 2 | 2 | 25 | 14 | 0 | 0 | 3 | 10 | 2 | 3 | 3 | 23 | 10 | 0 | 39 | 19 |
| glossary | 19 | 0 | 0 | 0 | 0 | 0 | 1 | 1 | 0 | 17 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| term(s) (meeting terms) | 3396 | 1 | 1 | 784 | 2 | 0 | 55 | 3 | 755 | 26 | 0 | 9 | 2 | 0 | 15 | 23 | 14 | 10 | 951 | 105 | 625 | 15 |
| Begriff* (German) | 220 | 0 | 0 | 38 | 0 | 0 | 9 | 0 | 48 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 75 | 35 | 15 | 0 |

How to read the table: a high count is not an error. Three readings
matter for the rename:

- **"block" has two meanings in the code today.** It names the working
  unit (`blocks/`, `BlockHost`), and it names a transcript **segment**
  (`gateway/segmenter.py` `BlockBuilder`, `Block(reason="orders")`,
  `block_done`, README "cuts speech into blocks"). Command:
  `grep -n -E "class Block\b|class BlockBuilder|def block_done" gateway/segmenter.py gateway/consumer.py`.
- **"stage" has two meanings.** It names the meeting web view (`stage/`),
  and it names an STT pipeline stage (`TranscriptStage`, `docs/architecture/target.md` §3).
- **"glossary" already exists in the code**, as the correction stage's name
  list (`gateway/correction.py:141` `build_glossary`, 17 hits in `gateway/`).
  That is neither the meeting glossary nor the development glossary.
- **"plugin" is already taken** by the parity harness:
  `tools/parity/plugins.py` ("the original targets live in a plugin
  directory"), `--plugin`, `PARITY_PLUGIN_PATH`. That accounts for the 16
  `tools` and 19 `tests` hits; the 96 in `docs/superpowers` are plan
  history. Command: `grep -rln -i -w -E "plugins?" tools tests --include=*.py`.
  Output: 5 files, all of the parity harness (`tools/parity/{__main__,accept,plugins}.py`,
  `tests/test_parity_plugins.py`, `tests/test_parity_check_steps.py`).
- "event bus": 194 of 205 hits are inside `stt/`, the STT server's internal
  dispatcher. The meeting path has no event bus. It has the synchronous
  `BlockHost.dispatch` (`shared/blocks.py:171-202`).
- "desk": 965 of the 1970 hits are in `surfaces/`, and all of them belong to
  InScribe Workshop (`surfaces/inscribe_workshop/desk.py`, `gp-desk.js`).
  "desk" is not a name for the operator console.

## M4: block inventory

Commands:

```
python3 docs/superpowers/specs/2026-12-20-architecture-draft-v2-probe-m4-blocks.py.txt
python3 docs/architecture/inventory_check.py
```

Output:

```
block_folders: 41
with_README.md: 41
with_PROVENANCE.toml: 12
with_tests_dir: 34
inventory_block_targets: 42
inventory_blocks_table_rows: 32
inventory_blocks_table_duplicate_names: ['graph (session / results / terms)', 'minutes document', 'status line', 'write text']
folders_with_file_rows_in_inventory: 41
folders_without_file_rows: []
block_target_ids_without_folder: ['block:segment']
folders_without_block_target: []
template_inscribe_blocks: 36
template_meet-dev_blocks: 5
template_quote-wall_blocks: 3
template_reflect_blocks: 16
folders_used_by_no_template: []

cothinker@HEAD: 399 source files, 399 mapped, 0 unmapped, 0 stale, 0 unknown targets
OK
```

- The 7 folders without `tests/` are `capture_terms`, `export`,
  `feedback_round`, `interview_questions`, `quote_anchoring`, `research` and
  `write_text`. Their tests sit in `tests/` on the allow-list of
  `tests/test_components_have_tests.py` (`grep -n ALLOWLIST -A40 tests/test_components_have_tests.py`).
- `PROVENANCE.toml` is in 12 folders: `capture_bullets`, `capture_terms`,
  `condense`, `contrast_pairs`, `dramaturgy_checks`, `forms_styles`,
  `interview_questions`, `piece_model`, `quote_pick`, `setting_round`,
  `translation` and `write_text`. It records the sha256 of imported prompt
  files, and `tests/test_public_text_hygiene.py` enforces it.
- No `block.toml` exists anywhere (`git ls-files "*block.toml"` prints
  nothing), although accepted ADR 0035 names it as the block manifest.
  Surfaces already have one: `git ls-files "surfaces/*/surface.toml"`.
- `inventory_check.py` checks the file → target mapping (399/399). It does
  **not** check the human "Blocks" table. That table has 4 duplicate names,
  and its expected-output example says `89 source files`.

## M5: drift-audit claim extraction, dry run

Command:

```
python3 docs/superpowers/specs/2026-12-20-architecture-draft-v2-probe-m5-claims.py.txt
python3 docs/superpowers/specs/2026-12-20-architecture-draft-v2-probe-m5-claims.py.txt --unresolved   # adds the list
```

Output (head):

```
sources: 112
candidate_claims_total: 2837
  path: 1709
  module: 455
  command: 126
  port: 47
  env: 87
  block: 299
  symbol: 114
path_claims_checked: 1709
path_claims_not_resolving: 225
  of_which_contain_slash: 31
```

Top sources by candidate claims (the full per-source table is in the
probe output):

| source | claims | paths not resolving |
|---|---:|---:|
| docs/architecture/blocks-inventory.md | 888 | 88 |
| docs/architecture/gap-analysis.md | 213 | 49 |
| README.md | 104 | 4 |
| demo/README.md | 97 | 7 |
| docs/architecture/target.md | 69 | 7 |
| docs/module-format.md | 61 | 10 |
| docs/instance-format.md | 44 | 7 |
| 40 block READMEs | 9–25 each | 0–4 each |
| 24 accepted ADRs | 0–21 each | 0–3 each |

How to read it: "not resolving" means the path does not exist from the
repository root or from the source's own directory. Most of the 194 bare
names are short forms inside a table row (`hysteresis.py` after
`blocks/topics/detect.py`) or runtime session files (`buehne.json`,
`protokoll.md`). The probe cannot tell those from real drift, so the audit
script must resolve short forms against the row's first full path. The 31
unresolved paths with a slash are strong drift candidates. Examples:
`docs/operations.md`, `docs/stt.md`, `scripts/stt-vserver.sh`,
`tests/known_red.json`, `tests/test_workshop_fallback.py` (all in
`gap-analysis.md`, which still describes the pre-port `workshop/` tree) and
`stage/session_graph.py` (moved to `blocks/graph/`).

Sizing for WP1: about 2,800 candidates. About 85 % are mechanical (path,
module, env, port, block, symbol), and about 126 commands plus the prose
claims of 24 accepted ADRs and 4 architecture docs need human judgement.

## Other facts the plan relies on

| Fact | Command | Output |
|---|---|---|
| next free ADR number | `ls docs/adr` and `gh pr list --state open --json number,title,files` | files go up to 0036; open PR #320 adds 0030 and #423 adds 0037, so **0038** |
| #94 root-cause rule already merged | `git log --oneline -3 -- tests/test_publish_check_image_sources.py` | `e0b878dff feat(publish): flag docs/ raster images with no sibling text source` |
| `docs/architecture/` tree scan clean | `python3 tools/publish_check.py --tree docs/architecture --skip-detect-secrets` | `CLEAN: 0 hits, 2 lists` |
| CI's own list needs a secret | `python3 tools/publish_check.py --tree docs/architecture --hmac ci-denylist.hmac --skip-detect-secrets` | `ERROR COTHINKER_DENYLIST_KEY missing`. ANNAHME: the CI run with the key is clean on `docs/architecture/`; check in the #94 PR's CI log. |
| `blocks-inventory.png` is stale | open the image | it still shows the pre-port `workshop/…` paths and `gateway/decide.py`, which no longer exist (`git ls-files workshop` prints nothing) |
| terms blocks are not in the meeting | `grep -n -E "capture-terms\|merge-terms" templates/*/template.toml` | only `templates/inscribe/template.toml` |
| block contract has no declared ports | `grep -n -E "inputs\|outputs\|subscribe" shared/blocks.py shared/templates.py shared/block_registry.py` | one match, the docstring `shared/blocks.py:172` ("Routes `ev` to every active block, then their outputs"); no declaration. `BlockHost.dispatch` sends every event to every active block (`shared/blocks.py:171-202`) |
| blocks reacting to the catch-all output | `grep -rl -E "kind (==\|!=) \"block_output\"" blocks --include=*.py --exclude-dir=tests` | 33 files in **32 folders** (write_text has two) |
| ... of them selecting by another block's id | `grep -rn -E "\.get\(\"from\"\) (==\|!=\|not in\|in) \|\[\"from\"\] ==\|payload.get\(\"from\"\) not in" blocks --include=*.py --exclude-dir=tests` | 20 lines. After dropping the 5 self-checks (`== self.id` / `self.block_id`): **13 folders** select a named producer (capture_bullets, characters, condense, contrast_pairs, dramaturgy_checks, export, graph, meeting_chat, piece_model, quote_station, release, screens, timer). condense and release take the producer id from config. |
| operator console UI strings | `grep -n "export const TEXT" surfaces/*/texts.js` | `surfaces/operator_console/texts.js:2` and 4 participant surfaces (`room_display`, `meet_dev`, `meeting_chat`, `screens`) |
| stage UI strings | `grep -n -E "^(STATES\|WARNINGS) = " gateway/stage_texts.py` | `STATES` (57), `WARNINGS` (69); every other stage label is a German literal inside `stage/stage.py` (`stage_parts` 1255–1398, `SCRIPT` 1870, `PARTICIPATE_HTML` 2876) |
