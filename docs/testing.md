# Testing: declared states, variants and level 3

ADR 0022 defines the four test levels; ADR 0035 adds what levels 1 and 3 must cover. This page is
the how-to.

## Declare states and variants

Each surface declares them in `surfaces/<surface>/surface.toml` (format: `docs/surface-contract.md`,
section "Declared states and variants").

- A **state** is something a participant or operator can see or do. Write it as `when` (facts)
  plus `trigger` (the condition in words), with `evidence` and the tests that pin it.
- A **variant** is a dimension a session can differ in, with its values (the first is the
  default). For each value, give the scenario `steps` it adds (`at` = the cue or phase they follow)
  and any `set` placeholders. Mark values that are slow, or that need a macro no target has yet,
  as `listed_only`.

Check: `python3 -m tools.parity matrix-check` and `python3 -m pytest -q tests/test_parity_variants.py`.

### Level 1 covers every declared state

A surface that sets `state_coverage = true` in its manifest opts in (ADR 0035 rule 3; the quote wall
does). Every state of its `[views.*]` must then be reached by a level-1 test marked
`@pytest.mark.reaches("<state id>")`, and a test must not name a state that no opted-in surface
declares. The markers are read from the test sources, so the check needs no test run:

```
python3 -m tools.state_coverage quote_wall      # one surface; without an argument: every opted-in surface
python3 -m pytest -q tests/test_state_coverage.py
```

CI runs the first command before the root suite. A state no test can reach does not get a fake test:
it is a state to remove or a missing test to write.

## How level 3 generates scenarios

A template's profile `templates/<template>/level3.toml` names, per format, the surfaces whose
variants are combined, the views to capture, the skeleton of cues or phases, and the listed
combinations. `python3 -m tools.parity scenarios <template> <format>` prints the scenario ids:

- every pair of values of two variants appears in at least one scenario (pairwise, `allpairspy`);
- every listed combination is a scenario of its own; it may carry `expect` (declared states a
  generated step must reach) and a stable `name`;
- the same declarations always give the same ids and steps.

Hand-written scenarios in `tools/parity/scenarios/` remain for sequences no single variant value
expresses. `python3 -m tools.parity coverage` fails when a declared state is expected nowhere.

## Run level 3 and compare with the baseline

- `python3 -m tools.parity check <template> <format> --out parity-out/<name>` runs the port over the
  format's scenarios and compares the run with `docs/parity/baselines/<template>-<format>/`. It
  prints the run time. Exit 0: no difference that `docs/parity/accepted.toml` does not list.
- `--listed-only` runs only the listed combinations and the hand-written files.
- The run result counts too. `check` fails on a failed step, on any step that is not `ok` and is not
  named in `docs/parity/step-allowlist.toml`, and on a non-zero run exit without a failed step. An
  allowlist entry (`target`, `status`, `do`, `reason`, `owner`, `issue`, `why`) is written by hand.
  `target` is `workshop` or `production` (the format being checked) and is required: a missing or
  unknown target is an error, never "both". An entry counts only for its own target's run; on a full
  run (not `--listed-only`) an entry of that target that matches no step is stale and fails the check.
- `python3 -m tools.parity conform parity-out/<name>/port` (production: `.../port-production`) fails
  when a row a step expects is not reached on that run. CI runs it after each `check` step on the
  same output. `docs/parity/unreached.toml` is the reviewed list of rows it may not reach yet (`target`,
  `row`, `reason`, `issue`, `owner`; written by hand, never by the tools): a listed row is reported as
  known unreached, and a listed row whose expectations all conform is a stale entry and fails.
- The pass criterion is the structured record (facts, reached states, messages). Screenshots
  are evidence only.

## Accept a difference

The tools never write `docs/parity/accepted.toml`. To accept a difference, a maintainer:

1. adds an `[[accepted]]` entry (`key`, `reason`, `issue`, `against = "baseline"`) by hand;
2. runs `python3 -m tools.parity baseline-promote parity-out/<name>/port --to docs/parity/baselines/<template>-<format>`;
3. deletes the entries it prints as `stale accepted`;
4. commits all of this in one reviewed pull request.

## An instance runs the same level 3

A private instance repository keeps its own content, its own `level3.toml` profile and its own
baselines, and runs the same commands against them in its own CI (ADR 0015). Its baselines and
content stay private. When an instance replaces an older build, that build's behaviour is recorded
once with the same runner (a target directory, `--targets PATH`). The recording is the first baseline
(`diff --against original`), and every test of the older build gets a verdict in a test-port list.

### The test-port list

`docs/parity/test-port.toml` gives every test module of the older build one verdict.
`python3 -m tools.parity test-port-check` validates it and prints
`test-port ok: <n> modules, ported <p>, ported (state unreached) <u>, not-applicable <n>, deferred <d>`;
a `ported` module whose every target is a `state:<id>` listed in `docs/parity/unreached.toml` is
counted as `ported (state unreached)`, because the port run never shows those states;
`python3 -m tools.parity test-port-md` writes the generated twin `docs/parity/test-port.md`.

- `ported`: `to` names a scenario, an expected state or a test in this repository.
- `not-applicable`: `reason` is one of a closed list: "module absent at the original commit",
  "tests the meeting session host, not a workshop surface", "tests a deployment script / systemd unit",
  "tests a paid model prompt, not visible behaviour", "tests original-only content",
  "tests the original's own test tooling", "tests an internal mechanism with no visible state".
  A new reason needs a maintainer decision.
- `deferred`: not ported yet. It must carry `issue = "#<n>"` naming an open follow-up issue and a
  one-line `reason`; without the issue the check fails with `T-deferred-issue`.

Pending maintainer decision (requested on #384): the third verdict `deferred` and the two
not-applicable reasons added with it are not yet approved. ADR 0035 rule 7 and #384 know only
`ported` and `not applicable`. A module that asserts something a participant or operator sees is
never `not-applicable` for "an internal mechanism with no visible state"; it is `deferred` (#402).


### The quote wall

`templates/quote-wall/level3.toml` has one format, `example`; its manifest is
`surfaces/quote_wall/surface.toml` and its target is `port-quote-wall` (the real host in-process,
a fake station and curator, a scripted speech engine, a fake model; the net guard refuses every
outgoing connection, so a run needs no network and no key). The committed run is
`docs/parity/baselines/quote-wall-example/`, its report `docs/parity/reports/quote-wall-example.md`.

An instance of this template (ADR 0035 rule 6) runs the same level 3 with its own content, in its own
repository and CI:

1. Point the target at the instance: `PARITY_QUOTE_WALL_INSTANCE=<instance dir>` (its `instance.toml`
   gives the questions, criteria and `[quote_wall]` keys; the run sets its own curation password and a
   100 s speaking budget, and never reads the instance's secrets). The variants name the questions
   `q1`, `q2`, `q3`, so the instance's questions use those ids.
2. If the instance's words matter for the pick, give the fake STT its own lines:
   `PARITY_QUOTE_WALL_SPEECH=<file>`, a copy of `tools/parity/fixtures/quote-wall.toml` with the same
   keys and the instance's (invented or anonymised) sentences.
3. Record the first run and keep it as the instance's baseline (private):

   ```
   python3 -m tools.parity run --target port-quote-wall --template quote-wall --format example --out parity-out/run
   python3 -m tools.parity baseline-promote parity-out/run/port-quote-wall --to <instance-repo>/baselines/quote-wall-example
   ```
4. In the instance's CI, after every change of content or configuration:

   ```
   python3 -m tools.parity check quote-wall example --out parity-out/quote-wall --baseline <instance-repo>/baselines/quote-wall-example
   python3 -m tools.parity conform parity-out/quote-wall/port-quote-wall
   ```

   A difference fails the run; only a human accepts one (see "Accept a difference"). Reports and
   baselines hold facts, counts and hashes of text, never the text itself, but an instance's
   baselines still stay in its private repository.

The scenarios themselves (variants, listed combinations) are the public template's; an instance does
not change them. A combination only an instance needs is proposed as a variant value or a listed
combination in this repository, with example content.
