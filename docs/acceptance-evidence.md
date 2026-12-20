# Level-4 acceptance evidence: the four live-trial failures

Synthetic content only (no deployment names, hosts, paths, people, tokens or
real transcript text). For each failure: a red run against the pre-fix
state, and a green run after the fix, or an explicit "pending `#issue`" when
the fix has not landed (only a human may accept a row that stays red). Every
row below is free unless its own line says otherwise.

Base check, as of the commit this file first landed in (`git log -1`, this
branch): issue #180 (call window) is **merged** — the series starting at
commit `0c236e6d` lands on `main` with `a5947248` ("BlockBuilder opens a call
window instead of an instant cut"); the commit right before it is
`8bd75e05`, used below as "pre-fix". Issues #194 (F1), #195 (F2) and #196
(F3) are **open**.

| Failure | Check id | Red (pre-fix) | Green (post-fix) | Cost |
|---|---|---|---|---|
| 1: call lane on a silent profile | `preflight.lane-profile.call` | `FAIL ... profile=.../call-coach ...: toolset file disabled; SOUL matches (?i)\bcoach\b; path matches *coach*` | `PASS ... profile=.../call-ok ... disabled_toolsets=[]` | free |
| 2: order without its content | `scenario.i.lane_calls` | `FAIL lane calls missing keyword(s): Infrastruktur, Server, Oberflaechen` at `8bd75e05` | `PASS 1 lane call(s)` at this branch's HEAD | free |
| 3: sentences cut inside packet gaps | `segmentation.eou=0.5.boundary_error` / `segmentation.eou=1.0.*` | `FAIL 0.6111 > bound 0.5924` (eou=0.5) | `PASS` on all three metrics (eou=1.0, the chosen config) | free |
| 4: wake sentence as topic | `scenario.j.topic` | not run (automated) — see below | pending F2 (#195) | n/a |

## Failure 1: a call runs on a silent/tool-free profile

Fixture profiles under `tests/fixtures/acceptance/profiles/` (synthetic
names: `main`, `coach`, `call-coach`, `call-ok`); `--profile-root`,
`--lane NAME=PROFILE` (repeatable) and `--only GROUP` were added to
`demo/acceptance/preflight.py` for this (commit `8187ba5f`), offline only —
no running consumer or server is contacted.

Red:

```
python3 -m demo.acceptance.preflight --profile-root tests/fixtures/acceptance/profiles \
    --lane call=call-coach --lane coach=coach --lane main=main --only lane-profile
PASS preflight.lane-profile.main: profile=tests/fixtures/acceptance/profiles/main disabled_toolsets=['file']
PASS preflight.lane-profile.coach: profile=tests/fixtures/acceptance/profiles/coach disabled_toolsets=['file']
FAIL preflight.lane-profile.call: profile=tests/fixtures/acceptance/profiles/call-coach disabled_toolsets=['file']: toolset file disabled; SOUL matches (?i)\bcoach\b; path matches *coach*
```

Green: the same command with `--lane call=call-ok` instead of
`--lane call=call-coach`:

```
PASS preflight.lane-profile.call: profile=tests/fixtures/acceptance/profiles/call-ok disabled_toolsets=[]
```

Live: not run — no non-production deployment is reachable from this
worktree, and the running demo units are never touched for this card.

F3 (#196, "the consumer unit's call lane defaults to the tool-free main
profile") is still open: the rows above show the *preflight check itself*
correctly tells a tool-free call profile from a tool-enabled one; whether a
given live deployment's call lane actually resolves to the tool-enabled one
is a separate, per-deployment fact `#196` is still about.

## Failure 2: order appears without its content

The plan named scenario `a` ("order with a pause after the wake phrase") for
this. It does not reproduce the regression: at `8bd75e05` (and at the
current HEAD), its shape — a bare "Hey Robo." final, a 4 s pause, then the
full order — was already immune to a premature cut, because an empty
bare-wake block is falsy (`Block.__bool__` returns `bool(self.text)`) and so
never trips the pause-cut in `gateway/segmenter.py`'s pre-#180
`BlockBuilder.sentence()` — a separate, earlier fix ("live finding 2,
2026-10-26"). Tried at both `--speed 2` and `--speed 1`; confirmed by
tracing `BlockBuilder` directly, not just the replay subprocess. The actual
#180 regression needs the wake phrase *welded into the same STT final* as a
first clause of content ("Hey Robo. Ich gebe dir ...", issue #180's own
example), with the rest of the order arriving in later finals.

`demo/acceptance/scenarios/i.yaml` (commit `c0fd63a3`) reproduces that exact
shape: `Hey Robo. Ich geb dir mal einen Auftrag.` / `Fass bitte zusammen, was
wir zu Infrastruktur, Server und Oberflaechen besprochen haben.` / `Robo,
Ende.`. `tests/test_acceptance_scenario_a_replay.py` was not added (scenario
`a` does not cover this failure); `tests/test_acceptance_scenario_i_replay.py`
covers it instead, in CI, at HEAD, no network.

Red, replayed through the real consumer at the pre-fix commit:

```
python3 -m demo.acceptance.scenarios --catalogue demo/acceptance/scenarios \
    --via transcript --only i --consumer-repo <worktree at 8bd75e05> --speed 1
FAIL scenario.i.lane_calls: lane calls missing keyword(s): Infrastruktur, Server, Oberflaechen
FAIL scenario.i.regression: mechanical FAIL: scenario.i.lane_calls
```

Green, the same replay at this branch's HEAD (`--consumer-repo` the repo
itself):

```
PASS scenario.i.lane_calls: 1 lane call(s)
PASS scenario.i.regression: mechanical PASS
```

## Failure 3: sentences cut inside packet gaps

Reuses the Part-4 segmentation baseline measurement already committed in
`demo/acceptance/baseline.yaml` (`measurements[0]`, id
`seg-baseline-2026-11-28`) — no new paid run. That measurement recorded
means over repeats, not a raw per-run JSONL; `tests/fixtures/acceptance/
segmentation/seg-baseline-2026-11-28.jsonl` reshapes the same numbers (one
row per config) into the format `demo.acceptance.segmentation --check` reads
(commit `818ea33f`).

Red (eou=0.5, the pre-fix config):

```
python3 -m demo.acceptance.segmentation \
    --check tests/fixtures/acceptance/segmentation/seg-baseline-2026-11-28.jsonl \
    --config eou=0.5
PASS segmentation.eou=0.5.wer: 0.1989 <= bound 0.2378
FAIL segmentation.eou=0.5.boundary_error: 0.6111 > bound 0.5924
PASS segmentation.eou=0.5.share_short: 0.0640 <= bound 0.1091
```

Green (eou=1.0, the chosen config):

```
PASS segmentation.eou=1.0.wer: 0.2170 <= bound 0.2378
PASS segmentation.eou=1.0.boundary_error: 0.5695 <= bound 0.5924
PASS segmentation.eou=1.0.share_short: 0.0879 <= bound 0.1091
```

This green is not "pending F1 (#194)": `baseline.yaml`'s own
`derive_bounds`/`separated_by` note (`boundary_error: eou=0.5 max 0.6125 >
bound 0.5924`) shows the chosen config already separates cleanly from the
pre-fix one; Part 4 did not end in a `NotSeparated` state. The green row
above is the configuration-level mitigation (choosing `eou=1.0`) and, by
itself, did not fix #194: gaps of 1.0 s or more (p90 1.90 s on the measured
track) still fire an EndOfUtterance inside a sentence.

The utterance hold (#194) closes that: `shared/utterance.py` holds a flushed
utterance that does not end in sentence punctuation for `DEFAULT_HOLD_S` =
1.9 s after the EOU and merges a same-speaker continuation into it; a speaker
change, the timeout, or a close/stream end flushes it (nothing is lost).
Derivation from `baseline.yaml`: gap profile `track-a` p50 0.58 s, p90
1.90 s, 12.1 zero runs per voiced minute; `stt.eou_silence` 1.0 s, so up to
0.9 s of the p90 gap is still ahead after the EOU, plus up to about a second
of recogniser confirmation latency (`stt.max_delay` 2.0 s). The hold is
level-1 tested (`tests/test_utterance_hold.py`, `tests/test_stt_inprocess.py`,
the speechmatics-rt backend tests); the segmentation check above, run
offline on the committed baseline numbers, is unchanged and green at the
baseline bounds. It reads recorded numbers, so it does not by itself measure
the hold: that needs a live or replayed gap-injected run after a deployment
adopts it (not run here).

Live (deferred, step 3 of the original plan): not run — needs a live run
after a deployment adopts the chosen eou; the running demo units are never
touched for this card.

## Failure 4: wake sentence becomes the topic

Red: **not captured by an automated replay in this pass.** Two free, offline
tooling gaps had to be closed first (both committed, commit `6286681b`):

- `demo/acceptance/replay.py`'s own completion check declared a scenario
  done as soon as every step's last word occurred *anywhere as a substring*
  in the protocol so far — a short, common last word (German "um") can
  already be a substring of earlier boilerplate text, so the consumer got
  `SIGTERM`'d before its actual last line had arrived. Fixed to match on a
  word boundary (`all_words_spoken`).
- Topic confirmation under `--lanes` needs `COTHINKER_DECIDER`; `replay.run()`
  unconditionally stripped every `COTHINKER_*` variable, so
  `scenario.*.topic` always read `SKIPPED "no topic observed"` regardless of
  scenario content. `consumer_env()` now passes `COTHINKER_DECIDER` (and
  `_SCRIPT`) through when a caller sets one of the two no-network backends
  (`fake`/`script`; never `jev`/`laya`, which call out).

With both fixes, `demo/acceptance/scenarios/j.yaml` (a dedicated regression
scenario for this failure: a wake order that opens and immediately closes
its own call, followed by ordinary content) replays cleanly end to end with
`COTHINKER_DECIDER=fake`:

```
COTHINKER_DECIDER=fake python3 -m demo.acceptance.scenarios --catalogue demo/acceptance/scenarios \
    --via transcript --only j --speed 1
PASS scenario.j.topic: 1 topic(s) clean
PASS scenario.j.regression: mechanical PASS
```

That is a green, not a red: with the shipped default config, the topic
title read back is a placeholder ("Thema"), not the wake sentence. Tracing
the actual pre-#195 titling bug to a reproducible red needs the `topics`
block's `titles = true` (`blocks/topics/title.py`'s own module docstring:
*"Until now a confirmed topic change took its history title from the first
line of the triggering block — live 2026-10-20 that was half a spoken
sentence."* — the exact precursor to #195). `templates/reflect/template.toml`
ships `titles = false`, and `gateway/consumer.py` has no CLI override for a
single block's template setting — reaching the buggy code path from this
worktree, offline, was out of reach in this pass. This is recorded here as
code-level evidence, not a fabricated PASS; `tests/test_acceptance_scenario_j_replay.py`
locks in the clean baseline in CI so a future fix to reach `titles = true`
offline has something to turn red first.

Green: pending F2 (#195) — not claimed here, per the acceptance criterion
("only a human may accept" a failure whose fix has not landed).

## Suite and publish check

`python3 -m pytest -q tests` and `python3 tools/publish_check.py` are run
after every task of this evidence-gathering pass; see the branch's commits
for the exact state each was run against.
