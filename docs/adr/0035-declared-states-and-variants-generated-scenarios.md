# ADR 0035: Declared states and variants; generated scenario tests per template and instance

- **Status:** accepted, amended by ADR 0038
- **Date:** 2026-12-09

## Context

Source: decision by Birk, 2026-12-09, after the comparison of the ported workshop surfaces with the previous build.

ADR 0022 defines four test levels, and ADR 0025 sharpens level 4. Neither level says which *states* of a surface,
or which *special cases* of a session, must be covered. The comparison of the ported workshop surfaces with the
previous build showed what that gap costs:

- **One state per cue.** The renders looked right, but a screen has several states per cue. For example, the
  seat phone's "tap to turn your microphone back on" bar shows only after the microphone was suspended.
- **Special cases were never exercised.** Nobody tested fewer than five people at a table, a late joiner, a
  reconnecting phone, a skipped or passed turn, or a turn timeout.
- **The previous build's tests stayed behind.** The previous build checked this behaviour in about 260 test modules.
  The port carried almost none of them over, because nothing required it.

So a combination of blocks can pass levels 1 to 3 and still behave differently from what it replaced. The same
holds for every new instance that combines existing blocks in a new way.

## Decision

Every block and surface declares its states and variants. Level 3 generates scenarios from these declarations,
for every template and every instance, and records behaviour as data.

1. **States are declared.** Every block and surface lists its visible states in its manifest (`block.toml`,
   `module.toml`, or the surface's manifest). Each state names the condition that triggers it. A state is
   something a participant or operator can see or do, for example `mic-suspended`, `waiting-for-turn` or
   `table-empty`.
2. **Variants are declared.** Every block and surface lists the dimensions along which a session can differ for
   it, with their values. Examples: people at a table `1..5`; microphone `allowed | blocked | suspended`; joining
   `on time | late`; connection `stable | reconnect`; turn `taken | skipped | passed | timed out`.
3. **Level 1 covers every declared state.** CI fails when a declared state has no level-1 test that reaches it, and
   when a test refers to a state that is not declared. This extends ADR 0022 rule 1 ("every component has tests") to
   "every declared state has a test".
4. **Level 3 generates scenarios from the combination.** For a template, the runner reads the variants of every
   block and surface the template uses. It generates scenarios that cover every pair of variant values at least
   once (pairwise coverage), plus every explicitly listed combination. The runner drives the cues with fake
   participants, fake phones and a recorded transcript. It does not touch the network and costs nothing (ADR 0022
   rule 2). A new combination of blocks gets its special-case scenarios without anyone writing them by hand.
5. **Level 3 records behaviour, not only pixels.** At every step it records two things:
   - per surface, the visible state as structured facts: the declared state, the visible elements, the text;
   - the messages that flow between the core and the surfaces.

   A screenshot may be added as evidence. The pass criterion is the structured record. A recorded run is a
   baseline: a later change is compared against it, and every difference is listed.
6. **Instances run the same level 3 with their own content.** The public repository runs level 3 per template with
   example content. A private instance repository runs the same runner, with its own content and its own baseline,
   in its own CI (ADR 0015). The runner and the declarations are public. Content and baselines of an instance stay
   private.
7. **A port starts from the old behaviour.** When a build is replaced, its behaviour is recorded once with the same
   runner. That recording is the first baseline of the replacement. Every test of the old build that checks
   behaviour is either ported, or listed as not applicable with a reason.
8. **Only a human accepts a difference.** A difference from the baseline fails the run. Accepting one follows ADR
   0025 rule 7: the tools never write an acceptance. The maintainer accepts it in a version-controlled file, and
   the accepted run becomes the new baseline.

The four levels stay as ADR 0022 defines them. Level 2 is unchanged. Level 4 keeps what only a real deployment can
show: real speech, real calls, the public path. The special cases move down to level 3, where they run on every
commit.

## Consequences

- The module and surface manifest formats get `states` and `variants` sections (`docs/module-format.md`, the surface
  contract). Existing blocks and surfaces declare theirs. The workshop surfaces go first.
- One level-3 scenario runner, with fake phones, a fake table hub, cue driving, a behaviour recorder and a diff,
  lives in the public repository. The workshop parity harness is its first implementation.
- `docs/testing.md` (new) describes how to declare states and variants, and how an instance runs level 3.
- Pairwise generation keeps the number of scenarios near-linear in the number of variant values. Scenarios still
  grow with every block, so the runner reports its run time, and a template may mark expensive variants as
  "listed combinations only".
- Writing a new block costs a little more, because its states and variants must be named up front. In return, a
  reviewer can see what the block can look like and what can go wrong, without reading its code.

## Rejected options

- **Hand-written scenarios per template:** they miss the combinations nobody thought of, which is exactly what went
  wrong in the port.
- **Screenshot diffs as the pass criterion:** content, fonts and timing make them noisy. They also show neither
  messages nor states that look alike.
- **Every combination of every variant:** the count explodes with the number of blocks. Pairwise coverage catches
  most interaction faults at a fraction of the cost.
- **Special cases at level 4:** slow and costly, run only before live use, and too late to show which block broke.
- **A fifth test level:** the gap is in what levels 1 and 3 must cover, not in where tests run.
