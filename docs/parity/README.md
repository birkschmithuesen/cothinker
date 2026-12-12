# Parity matrix

The parity harness (issue #384) compares the original build and the port in one vocabulary:

- **rows** (`M-<surface>-<slug>`): a visible state of one surface. `when` gives the facts that
  identify it; `trigger` and `evidence` (`original:<path>:<line>`) give the code branch;
  `pinned_by` names the original tests that pin it.
- **facts** (`<surface>.<name>`): what an extractor reads from a page. Types: `enum`, `bool`,
  `count`, `text` (text is reduced to `present`/`absent` or `sha8:<hex>`, never copied).
- **events** (`ev.<topic>.<what>`, direction `s2c`/`c2s`/`poll`): what goes between server and
  surface. A frame that maps to no event is reported as `ev.unmapped`.

Files: `state-matrix.toml` (head: schema, origins, events), the surface manifests `surfaces/<surface>/surface.toml` (`[views.<view>]`: facts and states per view),
`state-matrix.md` (generated, `python3 -m tools.parity matrix-md`), `original-test-modules.txt`.

Citing a row from a port chain: write the id in backticks, for example `M-phone-mic-resume-suspended`.
Ids are never renumbered; a wrong row gets `retired = "<reason>"`.

States and variants are declared in the surface manifests; level-3 scenarios are generated from
them, run against the port and compared with the committed baselines in `baselines/`. The
test-port list `test-port.toml` gives every test module of the older build one verdict. The
commands are described in `docs/testing.md`.

Checks: `python3 -m tools.parity matrix-check` and `python3 -m pytest -q tests/test_parity_matrix*.py`.
On a host with the original trees, set `PARITY_ORIGINAL_WORKSHOP_TREE` and
`PARITY_ORIGINAL_INTERVIEW_TREE` and the evidence test checks every cited line.

The quote-wall template (`templates/quote-wall/level3.toml`, format `example`, target `port-quote-wall`) has no
older build; its rows cite `port:<path>:<line>` and its baseline and report are in `baselines/quote-wall-example/` and
`reports/quote-wall-example.md`.

## Steps the port target does not drive yet

`check` fails on a failed step and on a step that is not `ok` unless `docs/parity/step-allowlist.toml`
names it (owner, issue, reason). The committed baselines hold 39 `unsupported` and 4 `failed` steps
(workshop: 11 kinds incl. `tap_start` x30; production: macros and `phase_pre` / `phase_post`); each kind
has one allowlist entry per target (`target = "workshop"` or `"production"`).

Decision: none of them is implemented in this change. `tap_start` (and `tap_pick`, `tap_done`,
`desk_force_start`, `desk_release_seat`) stay unsupported on purpose: the port's Room does not handle
those phone messages yet (`PORT_UNHANDLED_TAPS` in `tools/parity/targets/port.py`), so a target that
sent them would make the run disagree with the committed baseline, and re-promoting the baseline needs
a real 50-minute run. They are allowlisted under #402. The four `reconnect` steps fail with
`seat_not_joined` (the scenario reconnects a seat it never joined on this target); they are allowlisted
under #384. Baseline re-promotion for newly implemented steps is pending.

The `parity: scripted STT stream dropped` thread dump is expected: `stt drop` raises it on purpose
and the port's reader thread ends on it. It is filtered in `tools/parity/fakes/scripted_stt.py`; any
other thread exception still prints.

## What this branch does not claim

The real reproduction of a recorded original run, and the first original baseline, live in the private
half of the repository pair. Acceptance 1 of #384 is not claimed here.

## Rows conform may not reach yet

`python3 -m tools.parity conform <run>` is part of CI. `docs/parity/unreached.toml` lists, per target,
the rows it may not reach yet: 145 workshop rows (phone 46, odesk 41, wall 23, tdesk 11, results 9,
floor 8, feedback 6, room 1) and 28 production rows (group 17, monitor 6, ticker 5), generated once
from the committed baselines and reviewed. Entries sitting only on allowlisted steps carry #402, the
rest #384.

## Test-port verdicts

Pending maintainer decision (requested on #384): the third verdict `deferred` and the two
not-applicable reasons added with it are not yet approved; ADR 0035 rule 7 and #384 know only
`ported` and `not applicable`. The 50 modules once filed as "tests an internal mechanism with no
visible state" were re-read against the original at 2da3bf02 (the interview modules against
a4485ce): 28 workshop modules and 11 interview modules assert something a surface shows and are now
`deferred` (#402); 11 workshop modules stay not-applicable and no interview module is filed as
"an internal mechanism with no visible state".

`test-port-check` splits the `ported` count: a module whose every target is a `state:<id>` on
`unreached.toml` is printed as `ported (state unreached)`, since `conform` passes those states only
because they are listed as known gaps. A module with at least one reachable target stays `ported`.
Its verdict in `test-port.toml` is unchanged.
