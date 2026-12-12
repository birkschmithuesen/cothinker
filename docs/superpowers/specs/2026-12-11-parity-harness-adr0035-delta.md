# Parity harness parts B and C: delta for ADR 0035 and today's main

State 2026-12-11, base `main` at `62af6e05`. This is a delta, not a new design. The design is
`2026-12-09-parity-harness-design.md` (cited **D §n**), with its measurements
(`2026-12-09-parity-harness-measurements.md`, **M §n**) and its plan
(`docs/superpowers/plans/2026-12-09-parity-harness.md`, **P Task Xn**). Part A of that plan
(A1 to A9) is on main. Task A0 is dropped: the decision it was to record is covered by the
accepted ADR 0035 (`docs/adr/0035-declared-states-and-variants-generated-scenarios.md`). ADR number
0034 is now used by another decision. This delta writes and changes no ADR.

The executable task order is `docs/superpowers/plans/2026-12-11-parity-harness-parts-b-c.md`.

## 1. What changes, at a glance

| # | topic | 2026-12-09 design | now | why |
|---|---|---|---|---|
| 1 | where states live | `docs/parity/matrix/<surface>.toml` (D §4.1) | the surface manifest `surfaces/<surface>/surface.toml`, section `[views.<view>]` | ADR 0035 rule 1 |
| 2 | variants | implicit in hand-written scenarios (D §5.3) | declared per manifest, `[variants.<name>]` | ADR 0035 rule 2 |
| 3 | scenario set | 21 hand-written files (D §5.3) | generated per template (pairwise plus listed combinations) and 12 hand-written files | ADR 0035 rule 4 |
| 4 | what passes a run | conform against the original, plus the diff (D §13) | adds a diff against a committed baseline; a difference not listed in `accepted.toml` fails | ADR 0035 rules 5 and 8 |
| 5 | test-port verdicts | `ported`, `covered`, `not-applicable` (D §11) | `ported` (scenario, level-1 test or declared state) or `not-applicable` | ADR 0035 rule 7 |
| 6 | branches | B and C-public as two PRs (P parts table) | one branch `384-parity-harness-parts-b-and-c-level-3-sce` and one PR `Refs #384`. C-private stays in the private instance repository | card decision D1 and D9 |
| 7 | interfaces of the port | as on main `844a1303` | corrected for `62af6e05` (section 8) | main moved |

## 2. Manifests first (ADR 0035 rules 1 and 2)

**Decision.** Every port surface gets a new manifest `surfaces/<surface>/surface.toml`
(`schema = "cothinker-surface/1"`, `name = "<surface>"`). Each matrix view becomes one
`[views.<view>]` table with `title`, `origin`, `port`, `states = [...]` (the matrix rows, unchanged)
and `[views.<view>.facts.*]` (the facts, unchanged). The head `docs/parity/state-matrix.toml` keeps
the shared data: schema, origins and the event vocabulary. It lists the manifests under
`manifests = [...]`, and the loader `tools/parity/matrix.py:load` merges them into the same dict as
before.

| view | manifest |
|---|---|
| `phone`, `tdesk`, `odesk` | `surfaces/inscribe_workshop/surface.toml` |
| `wall`, `floor`, `room` | `surfaces/external_display/surface.toml` |
| `results` | `surfaces/guest_view/surface.toml` |
| `feedback` | `surfaces/feedback_recorder/surface.toml` |
| `group`, `monitor`, `ticker` | `surfaces/inscribe_production/surface.toml` |

The mapping is the `port` key of the matrix head. It was checked against the tree on 2026-12-11,
and all five directories exist on main. The `feedback` head entry still says "none on main yet
(issue #381)". The move keeps that string verbatim. The variants task corrects it to
`surfaces/feedback_recorder (/feedback/)`.

**Why a new file, not `states.toml`.**

1. `states.toml` is the design gate's render list. Its `states = [...]` is an array of state names
   that `tools/design_gate/reference_diff.load_states` and six surface tests read. ADR 0035 states
   are tables with a condition, and both cannot share the key `states` in one TOML file.
2. The open branches `382-external-display-port-the-original-wall` and
   `383-inscribe-workshop-port-the-original-phon` both change `states.toml` of their surface
   (measured with `git diff --name-only origin/main...<branch>`). Neither touches `surface.toml`
   or `docs/parity/`, so the move conflicts with neither, and no rebase order is needed.
3. The name mirrors `module.toml` (`docs/module-format.md`).

**No behaviour change.** The move is mechanical (a one-off script, not committed). The loaded
matrix serialises to the same JSON before and after (checked in the replay). `matrix-check` prints
the same line. The generated twin `docs/parity/state-matrix.md` changes only in its header sentence,
which names the manifests instead of `matrix/*.toml`.

**Documented** in `docs/surface-contract.md`, in a new section "Declared states and variants".

## 3. Variants (ADR 0035 rule 2)

A manifest declares `[variants.<name>]` with `values` (slugs, and the first value is the default),
optional `says` and `listed_only` (values that run only in listed combinations), and per value
`[variants.<name>.on.<value>]` with:

- `set`: placeholder values, for example `join_mic = "blocked"`;
- `steps`: scenario steps in the D §5.2 vocabulary, each with `at`, the cue or phase the step
  follows.

The subject of every step is seat 1 at table 01. The validator rules `V-values`, `V-listed-only`,
`V-on-known`, `V-step-at` and `V-placeholder` each have a single-rule test.

| manifest | variant | values (default first) | listed only | source |
|---|---|---|---|---|
| inscribe_workshop | `joining` | on-time, late | — | ADR example |
| inscribe_workshop | `people` | 5, 1, 2, 3, 4 | — | ADR example (people at a table 1..5) |
| inscribe_workshop | `mic` | allowed, blocked, suspended, busy, hang | busy, hang | ADR example; busy and hang from the B15 mic-gate scenario |
| inscribe_workshop | `intro` | done, skipped | — | B15 skip-roles |
| inscribe_workshop | `turn` | taken, skipped, passed, timed-out | — | ADR example |
| inscribe_workshop | `connection` | stable, reconnect | — | ADR example |
| inscribe_workshop | `speaker` | known, unknown | — | B15 unknown-voice |
| inscribe_workshop | `stt` | stable, drop-restore | — | B15 stt-reconnect |
| external_display | `floor-toggle` | none, blackout, testgrid, feedback-circle, projection | all but none | B15 operator toggles |
| guest_view | `release` | unreleased, released, withdrawn | released, withdrawn | B15 results-release |
| feedback_recorder | `recording` | none, saved, failed, denied | all but none | B15 feedback-recorder |
| inscribe_production | `interview` | off, on | — | B15 production-interview |

`turn = skipped` means the seat has left and the hub skips its dead turn (`wait dead-seat-skip`).
`turn = timed-out` means the seat is present but stays silent (`wait turn-timeout`). The values in
the "listed only" column run the session to cue 8 or 9, or need a macro that no target supports
yet. They stay declared, and a test builds a valid scenario from each of them, so a declaration
cannot rot while no combination lists it.

## 4. Generated scenarios (ADR 0035 rule 4)

**Profile.** `templates/inscribe/level3.toml` (`schema = "cothinker-level3/1"`) has one
`[formats.<format>]` per template format, with these keys:

- `domain`;
- `surfaces`: the manifests whose variants are combined, i.e. the surfaces the format uses;
- `views`: what each scenario captures;
- `advance`: `cue` or `phase`;
- `cues`: the skeleton, which is phase ids of `template.toml`;
- `tables`;
- `[[listed]]` combinations.

The profile lists the surfaces explicitly. `template.toml` names surfaces as `wall`, `phone`,
`desk` and so on, which are not port directories. Deriving the list from it is a follow-up
(section 9).

**Generation** (`tools/parity/generate.py`) works in five steps.

1. For every variant of every listed surface, it drops the `listed_only` values.
2. It covers every pair of the remaining values of two variants at least once with
   `allpairspy.AllPairs`.
3. It adds every listed combination. A listed combination names only the values that differ from
   the defaults. It may give a stable `name` and an `expect` table keyed by generated step id.
   When a listed combination equals a pairwise row, it replaces that row.
4. Each assignment becomes one scenario: `<advance>-<cue>` steps along the skeleton. After each
   cue come the variant steps anchored there, in profile, manifest and declaration order, with
   placeholders resolved. The scenario stops after the last cue that any of its steps uses.
5. The scenario id is `g.<template>-<format>` plus `.<variant>-<value>` for each non-default value,
   or the listed `name`.

The generator rules `G-variant-unique`, `G-at-unknown`, `G-set-conflict`, `G-unresolved`,
`G-listed-unknown` and `G-expect-step` each have a single-rule test.

**Determinism.** The same declarations give the same ids, the same steps and the same order. There
is no randomness. `allpairspy` weighs candidates by set sizes, never by set iteration order, so the
string hash seed does not matter. A test compares three processes with `PYTHONHASHSEED` 1, 2 and 3.

**Library.** `allpairspy==2.5.1` is pinned in `requirements-dev.txt`, which CI already installs. It
is maintained, MIT-licensed, pure Python with no dependencies, uses no random generator, and
supports `n`-wise and filters. PICT was considered and rejected: it is a native binary outside
pip, which the repository's dependency set (pip requirement files only) does not carry. Generator
tests skip without the library. A guard test fails when `CI` is set and the library is missing,
so CI never skips them.

**Size.** The workshop format gives 20 pairwise scenarios and 11 listed ones, 31 scenarios with
448 steps in all. The pairwise part cannot go below 20, because `people` has 5 values and `turn`
has 4, and every pair of those must appear. The production format gives 2 scenarios. The runner
reports its run time, and `--listed-only` runs only the listed combinations and the hand-written
files.

**The 21 B15 scenarios.**

| B15 scenario | now | why |
|---|---|---|
| `small-table-1` .. `small-table-4` | listed combination `people = n`, same name | expressible as variant values |
| `late-join-small-table` | listed `people = 3, joining = late` | same |
| `skip-roles` | listed `people = 3, intro = skipped` | same |
| `turn-timeout` | listed `people = 3, turn = timed-out` | same |
| `unknown-voice` | listed `people = 2, speaker = unknown` | same |
| `stt-reconnect` | listed `people = 2, stt = drop-restore` | same |
| `full-day-five` | hand-written file | all ten cues and five browser seats in one run, plus the extra table-desk view |
| `reconnect-mid-answer`, `mic-suspended`, `pass-turn` | hand-written files | sequences inside one turn (answer, suspend, resume; two laps), which one variant value per dimension cannot interleave |
| `seat-taken`, `mic-gate`, `wall-empty-groups` | hand-written files | several devices or tables acting against each other |
| `mic-off`, `results-release`, `feedback-recorder` | hand-written files | the variants exist (`release`, `recording`) but are listed only; the hand-written files carry the expectations |
| `production-phases`, `production-interview` | hand-written files | every phase with `pre` and `post`, and the ticker ageing |

The B15 coverage rule stays: every live state is expected by some step of some scenario,
generated or hand-written. Generated pairwise scenarios carry no `expect`. Their pass criterion
is the baseline diff (section 6), because the right state for a combination is what the baseline
recorded, not a guess. The rows that the replaced files expected move as follows. Each listed
combination has an `expect`, keyed by generated step id. The rows of the late-join example that
belong to a blocked second seat move to `mic-gate`: `M-odesk-ring-mic-missing`,
`M-odesk-alert-mic-missing-amber`, `M-odesk-tile-amber` and `M-phone-login-mic-allowed`.

## 5. Recording (ADR 0035 rule 5)

The snapshot row of P Task B6 already records both halves of rule 5:

- per step and view, the declared facts and the reached states (`rows`);
- the core-surface messages, as vocabulary events with direction and count. An unknown frame type
  becomes `ev.unmapped` with its raw type name.

Raw payloads never enter a public file (D §9). Two things are added:

- a `kind = "scenario"` row with `seconds`;
- the summary line `run <target>: <n> scenario(s), <s> steps, <t> s, exit <rc>`.

Screenshots stay evidence. `pixel-info` is informational and never fails a run.

## 6. Baselines and accepted differences (ADR 0035 rules 5 to 8)

A baseline is a `snapshot.jsonl` directory.

- **Public baseline.** The repository commits one per template format with example content:
  `docs/parity/baselines/inscribe-workshop/snapshot.jsonl` and `.../inscribe-production/`. These
  are runs of the port target. They hold structure only, `png` is set to `null`, and
  `report.assert_public_safe` passes on them. They make every later change visible at level 3.
  They are not parity with the original.
- **Original baseline.** The original build's recording is the first baseline of the port (rule 7).
  It and the original content stay in the private instance repository (Part C-private).

Commands and exit codes:

| command | does | exit |
|---|---|---|
| `python3 -m tools.parity diff BASELINE_DIR RUN_DIR --out DIR [--against baseline\|original] [--full] [--private DIR]` | P Task B13/B14 diff, now filtered by `against` | 0 no unaccepted difference and no `A-*` rule failed; 1 otherwise; 2 a snapshot is missing or the arguments are bad |
| `python3 -m tools.parity check <template> <format> --out DIR [--baseline DIR] [--listed-only]` | runs the port target over the format's scenarios (generated plus hand-written of its domain), then `diff` against the committed baseline | 0 / 1 as `diff`; 2 target unavailable, profile or baseline missing |
| `python3 -m tools.parity baseline-promote RUN_DIR --to DIR [--against baseline\|original]` | copies the run's snapshot (with `png` set to `null`) to `DIR`, but only if `diff DIR RUN_DIR` has no unaccepted difference; prints every accepted key that becomes stale | 0 promoted; 1 refused; 2 bad arguments |

`docs/parity/accepted.toml` entries get `against = "baseline" | "original"` (new rule
`A-against`, own test). `A-stale` and matching only look at entries of the `against` in use, so
original-versus-port acceptances never go stale in a baseline run. The tools never write
`accepted.toml` (ADR 0025 rule 7). A maintainer accepts a difference by adding an entry by hand,
then promotes the accepted run with `baseline-promote`, then deletes the stale entries it printed,
all in one reviewed pull request. That pull request is the acceptance of ADR 0035 rule 8. The first
baseline has nothing to differ from: `baseline-promote` writes it when `DIR` does not exist yet,
and review of the PR that adds it is its acceptance.

Before a baseline is committed, two consecutive port runs must diff clean against each other. A
difference between two runs of the same commit is fixed in the target's settle or declared
`count_stable = false`. It is never accepted.

CI gets one step, `parity level 3`, after the root pytest. It runs `check inscribe workshop` and
`check inscribe production` against the committed baselines. Conform is not part of that step,
because the port does not reach every expected state until the chains land. Conform stays in
`accept <chain>` (P Task B16).

## 7. Test-port list (ADR 0035 rule 7)

The input is `docs/parity/original-test-modules.txt` on main: 259 workshop and 47 interview
modules, 306 in all. The verdicts are now:

- `ported`, with `to = [...]` naming `scenario:<id>` (hand-written, listed or generated), a level-1
  test `tests/<file>.py::<name>`, or `state:<row id>`, a declared state that some scenario step
  expects;
- `not-applicable`, with a reason.

`covered` and `T-rows-exist` are gone. `T-target-exists` now checks all three target kinds.

## 8. Today's main: breaks in the interfaces Part B consumes

These were checked by reading the code at `62af6e05`. Unchanged and correct:

- `shared.stt` (`SttConfig`, `TranscriptEvent`, `run_stages`, `SttAudioSession`);
- `Room(open_stt=..., stt_config=...)` at `room.py:342-343`, with sessions opened in table order
  at `:108-111`;
- `Room.current_phase()` at `:414`;
- `Desk.apply` at `desk.py:226`, and `cue_advance` in `_handlers` at `desk.py:69-78`;
- `create_app` and the routes `/table/NN/ws`, `/table/NN/desk`, `/desk`, `/{wall,floor,room}`;
- `diff_images` and `DiffResult.ratio` in `tools/design_gate/reference_diff.py:131` and `:76`.

The breaks:

| P task | break | correction (plan task) |
|---|---|---|
| B8 | credit for PCM piles up while no line is pending, so a later `say` comes out at once | reset the credit when the queue is empty, and add a test (plan step B8-fix) |
| B9 | `desk_control_result` echoes no `id` (`desk.py:222-223`, `wire.py:570-572`) | match the first result after the send by `action` |
| B9/B16 | `PortStack` mounts only the workshop app, so `results` and `feedback` would always be `view-missing` | mount `guest_view.create_router` and `feedback_recorder.create_router` on the same app |
| B10 | phone probe: `micButton(turn)` needs `{seatMode: true}` (`table-state.js:199`); `#panel-seat-taken` has no `data-reason`; `data-locked` is a 400 ms flash on `#next` | pass `seatMode`; take the reason from the last `view_state` frame of the seat; report `phone.control` as unexpressible |
| B10 | operator desk: `[data-tile-status]`, `[data-mic-gate]`, `[data-action="force_start"]`, `.offline` and `[data-alert]` match nothing | `[data-gm="tile"]` with `dataset.status`, `.op-btn.force-start`, `.op-offline-bar`; the mic gate line and the alerts stay unexpressible |
| B10 | wall: `.group-point-empty` is a canvas class, not DOM, and `body.wallEmpty` and `[data-goodbye-qr]` do not exist | empty groups and groups stay unexpressible until #382 adds a `wallDebug` hook; keep `.wall-poster`, `#room-mode-overlay`, `wallStep` |
| B10 | floor: `[data-seat-mode]` does not exist | `floorDebug.seatMode("01", n)` for n = 1..5, plus `floorDebug.seatQrGateOpen()`, `blackoutOn()`, `testgridOn()`, `feedbackCircleOn()` |
| B10 | the table desk's `#phase-bar` has no `data-mode` | the phase bar mode stays unexpressible when visible (the mapping already does this) |
| B11 | the phone's turn taps (`turn_start`, `pick`, `turn_done`, …) have no handler in `Table.on_text` (`room.py:226-259`) | the port target raises `UnsupportedAction("tap_<control>")` for them, so a recorded `unsupported` step replaces a silent `ok`; #383 removes entries as it adds handlers |
| B11 | the release block acts only on a `UserAction` (`blocks/release/__init__.py`), with no desk or wire path | macro `release-accept` calls `room.act_table("01", UserAction("release:control", "accept", …))` with the payload of `blocks/release/tests/fixtures/accept-payload.json`; `release-withdraw`, `feedback-record` and `feedback-upload-fail` start out `unsupported` |
| B12 | group page: the stepper is `li.stepper-segment.aktiv[data-phase="<n>"]`, already a number (`page.py:309-311`); tabs are `chat/stand/textbuch/buehne` (`page.py:75`); interview mode is `#fuss[data-interview="1"]` (`page.py:488`) | read the number, pass the tab through unmapped, use `#fuss[data-interview="1"]` |
| B12 | monitor `.monitor-badge` and `.monitor-attention`; ticker `article.ticker-new`, `details.ticker-old`, `.ticker-stale` (`dashboard.py:145,225,359-372`) | use these selectors |
| B12 | anchors: `design_gate.py:98-141`, `app.py:77-92` | cite the new lines |
| matrix | `M-results-gone` and `M-results-list-empty` have no port counterpart (no retention page, no list route) | stay expected by `results-release`; their conform failure is #381's work list, not a harness error |

Part C-private (the private instance repository) is based on its rig v2 head `f37cab2`. That head
contains the sibling rig line as an ancestor, and the 2026-12-09 plan's rig line numbers match it
exactly. Its corrections are in the plan, Tasks P1 to P5. Among them, the recorded reference run
is no longer on disk. P3 records it once with the rig itself before reproducing it.

## 9. Follow-ups, not in this chain

- ADR 0035 rule 3: CI fails when a declared state has no level-1 test, across all blocks and
  surfaces.
- Declaring states and variants for blocks and surfaces outside the matrix (`stage`, the blocks
  under `blocks/`, modules).
- Deriving a level-3 profile's surface list from `template.toml` once its surface names map to
  port directories.
- A `wallDebug` hook for groups and empty groups (#382), and handlers for the phone's turn taps
  (#383). The harness records both as unexpressible or unsupported until then.

`docs/testing.md` (ADR 0035 Consequences) is in scope: one task describes how to declare states
and variants and how an instance runs level 3.
