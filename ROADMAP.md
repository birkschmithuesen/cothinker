# Roadmap

CoThinker is built one module at a time. A module gets its check mark only when it works on its own and
a named test proves it; until then it is *open* or *partial*, whatever the code already contains.

Status: **open** (not built or not usable yet) · **partial** (code exists, not finished or not proven
on its own) · **works** (finished, the proof column names the test).

## Milestone 1 — usable for one real meeting

Goal: one person can run CoThinker in a real online meeting on their own laptop. The transcript runs
with names, and the agent acts only when someone asks it in the chat or by its wake word; nothing runs
on its own yet. GitHub milestone
[M1](https://github.com/birkschmithuesen/cothinker/milestone/7) holds the issues.

Order of work, top to bottom:

| # | Module | Status | Issue | Proof that checks it off |
|---|---|---|---|---|
| 1 | Audio capture from any meeting platform (mic + call audio, Mac and Windows) | open | [#374](https://github.com/birkschmithuesen/cothinker/issues/374) | transcript lines from a local and a remote speaker on two platforms |
| 2 | Speaker names out of the box (voice print / per-participant tracks) | partial | [#11](https://github.com/birkschmithuesen/cothinker/issues/11) | named speaker on every line of a replayed multi-speaker meeting |
| 3 | Sentence cuts: end-of-utterance threshold | partial | [#192](https://github.com/birkschmithuesen/cothinker/issues/192) | measured cut rate on real meeting speech |
| 4 | Transcript: one line per speaker turn, not per pause | works | [#375](https://github.com/birkschmithuesen/cothinker/issues/375) | `plugins/live_transcript/tests/test_transcript.py` (`test_replay_single_speaker_stretch_is_one_line`, `test_speaker_change_always_starts_a_new_line`, `test_pause_above_the_bound_starts_a_new_line`) |
| 5 | Meet Dev template: only blocks that act on order, beside the continuous call lane (ADR 0031) | works | [#376](https://github.com/birkschmithuesen/cothinker/issues/376) | `tests/test_meet_dev_template.py`, `tests/test_meet_dev_run.py` (replay: zero unasked agent turns) |

## Later

Modules that decide on their own when to act (thought-end detection, the decisions/tasks block with its
decider, the coach) come after milestone 1: the manual path above is what they will automate.

## How a module gets its check mark

1. Its issue's acceptance is met and the named test is green on `main`.
2. The row's status changes to **works** and the proof column names the test, in the same pull request.
