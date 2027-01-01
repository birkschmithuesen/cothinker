# Deployment acceptance: `python -m demo.acceptance.e2e`

ADR 0022 names four test levels; this is level 4, "Deployment" — the only one that
touches the network, and the only one that may spend money. **A deployment is
"ready" when this command's report has no FAIL and carries the same
fingerprint as the running deployment** (ADR 0025; ADR 0022 rule 5). Levels 1 to 3 (unit, contract, template) run in CI on
every commit and never touch the network; this one is run by hand before every
live use, from a machine that is not the server.

## Why from outside the server

A browser running on the server itself tests a shortcut: it can reach the demo
over `localhost` or a hosts-file override, bypassing the public DNS name, the TLS
certificate, and the token gate a real participant's link depends on. This tool
only ever reaches the deployment the way a participant's browser does: a public
HTTPS host, the access token in the link, nothing resolved locally.

## Running it

From a laptop or any other machine outside the server, with network egress to
the deployment's host:

```
pip install -r demo/acceptance/requirements.txt
playwright install chromium        # once
python -m demo.acceptance.e2e \
    --base-url https://<host> \
    --token-file <file holding the access token, one line> \
    --preflight-report <report.json written by preflight.py --out> \
    --out <dir for report.json, report.md, screenshots, audio>
```

`--preflight-report` binds this run to the host-side preflight (see "Before and
after a run" below). Without it the run records the SKIPPED check
`fingerprint.bound`, and the go/no-go gate will not accept it.

Useful flags:

- `--minutes 4` — a floor on how long the two participants stay in the call
  (default 4); the actual connect time is whichever is longer, this or the
  generated script's own length plus the time the checks below need while
  the call is still up.
- `--keep-artifacts` — keep the rendered `alex.wav`/`sam.wav` in `--out`
  (deleted by default once the run is done; screenshots and reports are always
  kept).
- `--tts piper` (default) or `--tts espeak` — see "Speech" below.
- `--piper-voice-alex PATH` / `--piper-voice-sam PATH` — local Piper voice
  model files. Without them, give `--piper-voice-url-alex URL
  --piper-voice-sha256-alex HASH` (and the `-sam` pair) to auto-download and
  checksum-verify a voice into `--out/voices/`. There is no built-in default
  URL or hash — a voice this tool has not verified itself is not assumed
  trustworthy; the operator supplies one local path or one verified URL+hash
  per speaker.
- `--wiki-dir DIR` — only needed so the knowledge-hit check is not SKIPPED.

Exit code is 0 only if the report has no FAIL. `report.json` and `report.md` are
written to `--out`; `report.md` is also printed to stdout. **The token is read
from `--token-file` and never appears in either report, in a screenshot, or on
stdout** — every check's evidence string goes through redaction before it is
rendered or printed.

## What each check proves (and does not)

1. **Preflight** — every public route from ADR 0020/0021's path table
   (the call-only page `/meeting/`, the split page `/meeting-split/`, `/stage/`,
   `/monitor/`, the dev view `/meet-dev/`, the contract's `/api/snapshot` and `/api/events`, and
   `/api-fixtures/snapshot`) answers 200 with the token and 404 without it; the TLS
   handshake on the host succeeds. Proves the token gate and certificate are
   live for every surface. Does **not** prove the page behind a 200 renders
   correctly — later checks do that.

2. **Speech** — a script is generated: silent lead-in, alternating keyword
   sentences for two speakers (reused from `make_tts.sentences()`, scored
   later), the isolated line "Hallo Robo, fass bitte kurz zusammen." spoken
   twice ("Hallo", not "Hey": the recogniser hears a synthesised "Hey" as
   "High"), one agenda-like line, one decision-like line. With `--tts piper`
   (default), each speaker gets a distinct local Piper voice. **`--tts
   espeak` is an explicit fallback**, not a silent default: espeak's robotic
   speech is not reliably recognised by the real speech recogniser, so the
   wake-phrase check (point 7) is reported `SKIPPED`, never `PASS`, whenever
   this flag is used — a skip here does not mean the call lane works, only
   that this run did not test it.

3. **Participants** — two headless Chrome instances join the real call
   through the public call-only page URL (token included, no host-resolver
   mapping, no `localhost`), each playing one rendered WAV as its fake
   microphone capture. Proves the join path participants actually use works.
   Does not prove two *human* browsers would behave identically (headless
   Chrome, fixed window size, fake audio device).

4. **Media path proof** — each participant's `RTCPeerConnection.getStats()`
   is read (via an init script `participant.py --stats-out` installs before
   navigation, so it captures connections Jitsi creates internally) and
   classified: the selected candidate pair's type (`host`/`srflx`/`relay`)
   and transport (`udp`/`tcp`), and inbound/outbound audio byte counters.
   FAILs if no audio bytes flow at all. Proves media actually moved and
   which path it took (direct, STUN-assisted, or relayed); does not prove
   audio *quality* — byte counters are blind to packet loss or jitter.

5. **Surfaces** — Playwright opens stage and monitor at 1920×1080 against
   `?api=` on the public contract route, connecting before the script
   finishes so their SSE subscriptions are live through the rest of it,
   then asserts: the two participants' real names appear on each surface
   (never a generic "Speaker N"), monitor's current agenda item
   (`agenda.current_text`, from the project's own `agenda.md` -- unrelated
   to the spoken script's probe lines; `SKIPPED` when no agenda is
   configured; stage was never expected to show it, see below), and no
   console errors were logged; screenshots are saved. Does not prove the
   layout is usable at other viewport sizes.

   Two things this check can legitimately report FAIL for today, not
   because the check is wrong but because the feature behind it is not
   wired up yet: monitor's own markup renders participant names from the
   `transcript:recent` view-intent (last three contributions), which
   `surfaces/contract/live_player.py` does not yet derive for a live
   session (only `StatusIntent` is); and `stage/stage.py`'s own protocol
   rendering never includes `agenda.current_text` as a label, only the
   written protocol's own topics -- the current agenda item is monitor's
   job (ADR 0012), not stage's.

6. **Contract** — `surfaces/contract/check.py`'s own conformance check
   (ADR 0019) runs against the live monitor URL, exactly as
   `python -m surfaces.contract.check --surface <url>` would from the
   command line. Proves the deployed monitor still keeps the surface
   contract (fetches `/snapshot`, subscribes to `/events`, requests nothing
   outside the contract, handles `planned` fields). This tool's own
   `contract/report.json` artifact is redacted of the token before anything
   else touches it, the same way the top-level report is.

7. **Results** — speaker attribution via `score.py`, reusing it unchanged:
   the stage's own rendered "Rohtranskript" lines are read back from the DOM
   and turned back into the `- **HH:MM** *Speaker:* text` bullets `score.py`
   already parses, then scored against the generated script (≥ 90% by
   default). The wake-phrase check polls the public `/api/snapshot`'s
   `call_answer` field (the contract's own description: "the last
   call-and-answer line, if any") for up to 60 s after the probe audio and is
   `SKIPPED`, never `PASS`, under the espeak fallback (point 2). A topic
   event and a view-intent event are checked for in the same snapshot's
   history. The knowledge-hit check is `SKIPPED` without `--wiki-dir`; with
   it, it looks for a notice whose `kind` names knowledge or wiki — a
   heuristic on the raising plugin's own naming, not a guarantee every
   knowledge plugin uses that exact word.

8. **Cleanup** — there is no automated cleanup tool for this deployment, and
   the tool says so plainly instead of naming one that does not exist: the
   run's checks exercise the deployment's own live, already-running session
   (its title is fixed when its session host process starts, see
   `demo/systemd/cothinker-demo-consumer.service`), not a separate session
   created for this run, so there is nothing scoped to just this run to
   delete. **This tool never deletes server data itself.** If the run's
   synthetic probe lines ever need removing from the transcript, the
   operator locates today's session folder (`<date>-<title-slug>` under
   the deployment's configured sessions directory — see
   `gateway/consumer.py`'s `slugify()`) and edits or removes it by hand.

9. **Output** — `report.json` and `report.md`, one row per check with its
   status (`PASS`/`FAIL`/`SKIPPED`) and evidence; exit code 0 only if no
   check is `FAIL`.

## Scenarios

`demo/acceptance/scenarios.py --catalogue <dir>` runs the scenario catalogue
in `demo/acceptance/scenarios/` (one YAML file per scenario). Each scenario is
a short scripted meeting: speakers with placeholder names, a timeline of
spoken lines, pauses and overlaps, and an `expect` section. Invented speakers
and invented sentences only.

| id | request class | regression only | check groups |
|----|---------------|-----------------|--------------|
| a | order-with-pause | no | lane_calls, judge |
| b | answer-from-files | no | answer, judge |
| c | natural-segmentation | no | transcript (uses the committed clip `de-parl-01`; graded with `--via call`, SKIPPED with `--via transcript`) |
| d | wake-never-topic | no | topic |
| e | structure-a-list | no | lane_calls, answer, judge |
| f | interruption | no | lane_calls, transcript, judge |
| g | overlap | no | lane_calls, transcript, judge |
| h | order-one-breath | yes | lane_calls |

Check ids are `scenario.<id>.<group>`. Scenario h is a regression guard for a
bug that was fixed; it has no judge question, and its check is the count of
lane calls only (the order has no content noun to look for). Every ordering
utterance opens with the default wake phrase "Hey Robo" (a bare "Robo" is not
an order). The `voice` field of a speaker is a label only: call mode picks the
Piper voice from the speaker's name (`--piper-voice-alex` / `-sam`).

### The oracle: mechanical first, the judge can only fail

The oracle (`oracle.py`) decides every check mechanically from one
observation record: the number and text of lane calls, the answer, the
transcript, the topic titles. A group that cannot be observed is `SKIPPED`
with a reason, never `PASS`. Notably:

- keyword and substring matches (lane call keywords, answer keywords and
  forbidden text, transcript keywords, forbidden topic text) ignore case and
  fold German transliterations on both sides (ae/ä, oe/ö, ue/ü, ss/ß), so the
  YAML keyword "Oberflaechen" matches an answer's "Oberflächen". Keywords are
  content nouns that the order or a correct answer repeats;
- in transcript mode a lane call is the order text only (the final request of
  the lane prompt), not the whole prompt, so keywords in the conversation
  history or in an acknowledgement line cannot satisfy a check;
- `answer` is `SKIPPED` in transcript mode (no answer exists offline);
- `topic` is `SKIPPED` ("no topic observed") when no topic was seen. Topic
  detection needs a decider model, so an offline replay normally yields no
  topics; an empty list never passes silently.

The judge (`judge.py`) runs only on a scenario whose mechanical checks
passed and which carries a `judge.question`. It can turn that PASS into a
FAIL; it never produces a PASS on its own and never rescues a mechanical
FAIL. A scenario with a mechanical FAIL (or with nothing that passed) does not
spend a judge call. Its flags are all-or-none (giving some but not all is an argument
error):

- `--judge-model`, `--judge-endpoint`, `--judge-key-env` (the name of the
  environment variable holding the key; the value is never printed),
  `--judge-api` (`anthropic-messages` or `openai-chat`),
  `--judge-max-calls`, `--judge-max-tokens`.

The judge is pinned to the configured model. It refuses to run when that
model equals the lane model (`--lane-model`; pass it whenever the judge is
on, because the preflight report does not carry it today), so the system
does not grade itself, and it stops at
`--judge-max-calls`. It only sees the invented spoken text of a catalogue
scenario and the answer to it: the judge never sees a real meeting.

### Thresholds

In catalogue mode a numeric threshold (for example the share of segments
allowed to end mid-sentence in scenario c,
`baseline:scenario.share_no_sentence_end`) is never a default in code. (The
older a-d runner without `--catalogue` still has its own `--mid-sentence-max`
default; that predates the catalogue and is left as it is.) It comes from `demo/acceptance/baseline.yaml`, where
every entry carries a `measured_by` string, or from `--threshold KEY=VALUE`.
If a selected scenario needs a threshold that neither provides, the run
prints `missing threshold(s): <keys> -- pass --threshold or run the part-4
baseline` to stderr and exits 2 before anything runs.

### Two drivers

`--via transcript` replays the scenario text offline through the real
session host, with a recording worker standing in for the lane agents. It costs
nothing, needs no network, and proves the session host logic: segmentation,
wake-phrase handling, how many lane calls an order produces. It cannot prove
the speech path or an answer's content. Clip scenarios such as c cannot be
replayed offline and are `SKIPPED` in this mode. `--speed` scales the replay
clock.

`--via call` runs the whole path: Piper renders each speaker, headless
Chrome joins the real call (`--base-url`, `--token-file`, `--chrome`,
`--piper-voice-alex`, `--piper-voice-sam`), and the run observes the
deployment. It costs real lane calls, so point it at a test or demo project:
the answer comes from that project's files and is sent to the judge endpoint
when the judge is on, which a live meeting's project must never be.
Observation sources: lane calls are counted from the `ORDER` lines of the
session host log (`--consumer-log`); the transcript comes from the session's
`protokoll.md` (`--session-dir`); topics come from the snapshot `history` and
the `###` headings of `protokoll.md`; agenda lines come from the snapshot's
`agenda.items` titles, with `--agenda-file` as a fallback. Live order text is
not visible, so keyword checks on a lane call are made on the answer in this
mode.

Each scenario is observed in its own window. Before it starts, the driver
records the current `call_answer`, the number of history titles, topic
headings and transcript lines, and the number of `ORDER` lines. Afterwards only
what is new is graded: an answer equal to the pre-scenario one is not counted,
and older topics and transcript lines are dropped. A scenario that raises
(missing Piper, unreadable file, wrong WAV rate) becomes a FAIL row and the
run continues, so the report is always written. `--audio-dir` is required when
a selected scenario has a clip step with no committed
`demo/acceptance/clips/<id>.opus`, or an `audio-dir:` voice; a private
`<audio-dir>/<id>.wav` takes precedence over a committed clip of the same id.
Without it the run exits 2 naming the flag.

Other flags: `--only a,b` selects scenarios, `--baseline` points at another
baseline file, `--preflight-report` binds the run to a preflight, and
`--out` is required and receives `report.json` and `report.md` (tool
`scenarios`). Exit code 0 without FAIL, 1 with a FAIL, 2 for a missing
threshold, unknown scenario id or broken catalogue; `SKIPPED` does not change the exit code.

## Before and after a run: preflight, fingerprint, go/no-go, acceptances

The run above has two halves. The outside half (`e2e.py`, the scenario
runner) behaves like a participant and cannot see the server. The host half
runs on the deployment's own machine, only reads (`/proc`, `systemctl --user
show`/`cat`, files), and never restarts, reloads or reconfigures a unit. Both
halves carry the same fingerprint of the running deployment, and a separate
gate on the host decides go or no-go from them.

### Preflight (host)

```
python demo/acceptance/preflight.py \
    --consumer-unit <consumer-unit> \
    [--expect-eou <seconds>] [--expect-max-delay <seconds>] \
    --unit <unit> [--unit <unit> ...] \
    --stt-log <stt log> --consumer-log <consumer log> --template <template> \
    --out <reports-dir>
```

Each line is `PASS|FAIL|SKIPPED <check id>: <evidence>`; the exit code is 1
if any check FAILs. Checks:

- `preflight.lane-profile.<main|coach|call>`: each lane's profile is checked
  against `demo/acceptance/invariants.yaml` (which toolsets the profile
  disables or enables, what its `SOUL.md` must not say, which path patterns it
  must not match, which other lane it must differ from). Toolsets are read from
  `agent.disabled_toolsets`, the key the runtime applies; a profile without it
  counts as having nothing disabled.
- `preflight.stt.eou` and `preflight.stt.max_delay`: the values in the last
  start line of the STT log must equal `--expect-eou` and
  `--expect-max-delay`. Neither flag has a default in code; when `--stt-log`
  is given and a flag is omitted, its value falls back to `stt.eou_silence` /
  `stt.max_delay` of `--baseline` (see "Segmentation" below) and the evidence
  says so (`expected <v> (baseline <id>)`). With `--stt-log` given, a flag
  omitted, and no usable baseline entry, the tool exits 2 instead of guessing
  the expected value.
- `preflight.blocks.registry`: every plugin of the template loads, and the
  session host log since its last start has no "no plugin registered" line.
- `preflight.unit.pending`: FAIL when systemd reports a pending daemon reload
  or a unit file or drop-in is newer than the running process, meaning the
  files on disk are not what is running. It needs `--unit`; without one it is
  SKIPPED.
- `preflight.fingerprint`: records the digest and its parts. It FAILs when the
  repository cannot be determined or no lane profile was found, because such a
  digest could never match the gate's.

`--out` writes `preflight-<run id>/report.json` under `<reports-dir>`,
including the fingerprint. The outside machine has no access to the host's
files, so copy that one file to the outside machine by any means you trust
and pass its path to the outside run as `--preflight-report`. A preflight
report without a fingerprint makes the run record a FAIL `fingerprint.bound`.
Every FAIL in the preflight report also counts at the gate (see below).

### Getting the outside report to the gate

The gate reads `<reports-dir>/<name>/report.json`, exactly one directory level
below `--reports`, and the preflight report must sit in the same `<reports-dir>`
so the gate can resolve the run's `preflight_run_id`. After an outside run,
copy its whole `--out` directory to the host as
`<reports-dir>/<some name>/` (a name unique per run). Each report records the
`tool` that wrote it (`e2e` or `scenarios`).

### The fingerprint

The digest is a SHA-256 over a canonical JSON map of input name to the
SHA-256 of that input's bytes. The report keeps the per-input hashes, so a
mismatch names the input that changed. Only hashes are ever printed;
environment values are hashed, never shown.

Inputs:

- per demo unit: the running process's command line (this captures hand-written
  drop-in overrides), an allow-listed slice of its environment (the
  `HERMES_PROFILE_DIR*`, `LANE_*` and `COTHINKER_*` keys, except the session
  pointer), and `systemctl --user cat` (unit file plus drop-ins);
- per lane profile: `config.yaml`, `SOUL.md`, and every file under its
  `skills/` tree;
- the deployed repository: `HEAD`, the diff of tracked files against `HEAD`,
  and the untracked files that are not ignored (compiled `.pyc` files and
  `__pycache__` directories are left out, the runtime rewrites them);
- the deployment's `demo.env`.

Excluded, with the reason: `secrets.env` (rotating a key is not a behaviour
change, and a test tool must not read a secret); `run.env` and the session
pointer (they change on every start without changing behaviour); logs and
project content.

### Go/no-go gate (host)

```
python -m demo.acceptance.gate \
    --reports <reports-dir> --acceptances <acceptances-file> \
    --consumer-unit <consumer-unit> --marker <start marker> \
    [--agent-identity "<name> <<email>>" ...] [--allowed-signers <file>]
```

`--marker` is required. `demo.sh start` writes the start marker, a JSON file
`{"at": <epoch seconds>}`, to `$DEMO_HOME/acceptance/last-start.json` after the
demo is up. The gate
recomputes the fingerprint of the running deployment and prints `GO`
(exit 0) or `NO-GO: <reason>` (exit 1). It says GO only when all of these hold:

1. for each tool that has an outside report with the current fingerprint, the
   newest such report names a preflight report with the same digest, and that
   preflight has a passing `preflight.fingerprint` check. A rerun of a tool
   can therefore clear that tool's own earlier FAIL, but a passing run of one
   tool cannot hide a failing run of another. A report without a `tool` is
   NO-GO;
2. each of those reports is well formed: no duplicate run ids, no unreadable or
   malformed report, at least one PASS other than `fingerprint.bound`, and its
   `fingerprint.bound` check is PASS (a report that is empty, only SKIPPED,
   or not bound to a preflight is NO-GO);
3. each started after the start marker, and the marker file is readable (a
   missing marker is NO-GO);
4. neither those reports nor their preflight reports have a FAIL, except a
   FAIL covered by an acceptance for its check id and the current
   fingerprint.

When the fingerprint does not match, the NO-GO names the changed inputs. An
acceptance for a different fingerprint does not count, so every change to the
deployment expires all acceptances. `--consumer-unit` is required; it also
locates the deployed repository.

### Human acceptances

An acceptance lets a person knowingly accept a specific FAIL for the current
fingerprint. The file is TOML, kept in a git repository the operator owns,
outside every run-output directory:

```toml
[[accept]]
check_id = "<check id>"
fingerprint = "<digest>"
accepted_by = "<human name>"
reason = "<why this FAIL is acceptable>"
```

No tool in `demo/acceptance/` writes this file or an `accepted_by` field.
The gate reads the file from `HEAD` and counts an entry only if all of these
hold:

- the entry is committed; uncommitted changes are ignored and reported;
- every line of the entry comes contiguously from one commit, so an entry
  edited across several commits is rejected and has to be re-committed whole;
- that commit's author and committer are both not an agent identity. Agent
  identities are matched case-insensitively by name or by email, ignoring
  `.mailmap`; they are the `commit_identity` of `FACTORY.yaml` plus every
  `--agent-identity`. If no agent identity is known (for instance
  `FACTORY.yaml` is unreadable), no acceptance counts;
- when `--allowed-signers` is given, the commit also carries a valid SSH
  signature from a listed key;
- `fingerprint` equals the current digest.

Each accepted FAIL is printed with its `verification`, which is
`author-checked` or `signature-checked`, and never anything stronger.
Rejected entries are printed with the reason.

### What this does not prevent

On a single-user host, where an agent runs as the same Unix user as the
operator, an agent can forge any author string, so the author check only
catches an agent following its normal workflow. If a signing key is unlocked
on that host the agent can sign too; the signature is a real barrier only if
the key is not usable by the agent's user, for example a passphrase-protected
or hardware key that the human unlocks. The gate therefore reports which check
it did and never calls the result "secure". The rule is that an agent never
writes the acceptance file, and a review that finds an agent-authored entry
treats the run as NO-GO.

## Segmentation

Natural speech must reach the stage as sentence-sized transcript lines.
Scenario c (a committed clip with a reference text,
`clips/<id>.ref.txt`, one sentence per line) therefore also emits
`segmentation.<scenario>.wer`, `.boundary_error` and `.share_short` rows in
`--via call` mode.

**Unit scored.** One speech-to-text final is one `## Rohtranskript` line of
the session protocol. The session host neither merges nor splits finals (unless
the opt-in `--speaker-split` is used), so the lines scored are the finals as
the speech-to-text service cut them.

**Metrics** (`demo/acceptance/segmentation.py`, lower is better for all
bounded ones):

- WER of all lines joined against the reference text, via `jiwer`.
- Sentence-boundary precision, recall and F1: the end of each hypothesis line
  is projected onto the reference words through the `jiwer` alignment and
  matched against the reference sentence ends with a tolerance of one word.
  `boundary_error` is 1 - F1.
- Fragmentation: median line length in characters, the share of lines
  without a sentence end, and the share of short lines (under 15
  characters, `share_short`).

**Threshold rule.** A bound is the maximum over the repeats of the chosen
configuration plus the larger of the observed spread and 0.02. Thresholds
are committed only if the pre-fix setting (end-of-utterance silence 0.5 s)
exceeds at least one bound; otherwise `derive_bounds` raises `NotSeparated`
and nothing is committed. Bounds are read as `baseline:segmentation.<metric>`
(`wer`, `boundary_error`, `share_short`) from `baseline.yaml` `thresholds`.

**Re-measuring.** `python -m demo.acceptance.seg_run` starts its own, second
speech-to-text instance on a private port pair (it refuses the live ports
5051 and 5053 and never restarts or reconfigures the live service), feeds
one clip in real time and appends one numeric JSON line per run. The
instance writes its own log into a temporary folder, never into the live
service's log. Run it per configuration and repeat, passing `--repeat 1|2`
for baseline runs (the line carries `"repeat": N`, or `null` without the
flag), then derive the bounds; the derive step groups the lines by
(`eou`, `repeat`). Private excerpts are
passed only by path with `--private`; only numbers are written. The chosen
`eou_silence` and `max_delay` go to `baseline.yaml` as
`stt.eou_silence` / `stt.max_delay` entries
(`{value: <number>, measured_by: "<measurement id>: <how it was chosen>"}`);
preflight then uses them as the expected values and prints
`expected <v> (baseline <id>)`, where `<id>` is the `measured_by` text before
the first `:` (spaces become `-` when that matches a `measurements[].id`).
A baseline file that cannot be read (or whose root or `stt` is not a
mapping) is reported as such, not as a missing measurement. The baseline
fallback applies only when `--stt-log` is given; without an STT check neither
expected value is needed.

**Measured baseline (`seg-baseline-2026-11-28`).** End-of-utterance silence
0.5, 1.0 and 2.0 s (max delay 2.0 s), 2 repeats each, over the committed clips
with gap profile `track-a` (seed 1) and without gaps; 121.9 audio minutes in
total. eou 1.0 had the lowest mean `boundary_error` on the gap-injected clips
(0.570; 0.572 at 2.0, 0.611 at 0.5) and is the expected preflight value. The
bounds of eou 1.0 are separated from eou 0.5 by `boundary_error` only (0.6125
against 0.5924). Calibration (share without sentence end at eou 0.5): 0.150 on
the gap-injected clips against 0.0 on excerpts of affected private tracks,
inside the 0.15 tolerance with almost no margin. The private excerpts are
fragmented (median 19 characters per line, against 80 on the gap-injected
clips) but every line ends in punctuation, so this share does not capture their
fragmentation. All means are in `baseline.yaml` `measurements`.

`--threshold <key>=<v>` and `--expect-eou` / `--expect-max-delay` still override
the baseline for a single run. A missing bound (for example with another
`--baseline` file) exits 2 before anything starts. A `--via transcript` run
cannot render the clip and needs no segmentation bounds.

`python -m demo.acceptance.segmentation --check RUNS.jsonl --config eou=0.5
[--baseline baseline.yaml]` checks one `seg_run.py`-shaped JSONL of rows
against the baseline's own bounds, offline: one `segmentation.<config>.<metric>`
row per metric, `FAIL` if the worst matching row exceeds its bound.
`docs/acceptance-evidence.md` records a red/green pair from it.

## Audio

The synthetic participant can speak with two classes of audio, so a run
covers both the best case and a realistic one.

- **Synthetic voices with injected gaps.** A text-to-speech voice, then a
  seeded packet-gap injection that mimics what per-track call audio does in
  practice: runs of zero samples inside speech.
- **Licence-clean recorded speech.** Short German clips with natural pauses
  and a punctuated reference text, selected by a timeline step
  `clip: <id>` (the speaker's `voice: "clip:<id>"` is a label). The clip is decoded with `ffmpeg` to 16 kHz WAV
  before gap injection.

### Gap profiles

`python -m demo.acceptance.gap_probe <wav>...` measures zero-sample runs
inside speech on per-track call audio and prints numbers only: run count,
voiced minutes, runs per voiced minute, and the p50 and p90 run length. The
profiles in `demo/acceptance/baseline.yaml` (`gap_profiles`, each with
`measured_by`) come from such measurements on private meeting audio. A fresh
probe run on private per-track call audio reproduced the first profile (about
360 runs over about 30 voiced minutes, p50 0.58 s, p90 1.90 s, about 12 runs
per voiced minute); the second track was within 3 %.

`demo/acceptance/audio.py` fits a log-normal distribution to a profile's p50
and p90, clipped to 0.2 to 3.0 s. The fitted p75 lies within 0.07 s of the
measured p75, so no piecewise draw is needed. `inject_gaps` is seeded: the
same input, profile and seed give byte-identical output, and gaps are placed
only between voiced frames. With `--via call` a scenario with a `gaps:` section gets
the row `scenario.<id>.audio` (only for such scenarios) with the evidence
`gaps: profile=<p> seed=<s> injected=<n>`; speaker k (in sorted name order)
uses seed+k. The row is SKIPPED when `injected=0` (no room for gaps).

### Clips and licences

`demo/acceptance/clips/` holds three German clips from VoxPopuli, licensed
CC0 1.0. Source, licence and attribution are in `clips/SOURCES.md` and the
repository's `THIRD_PARTY.md`; the total stays under 3 MB. The reference
texts keep the source punctuation and were not corrected by listening, which
is a known limitation: a word error rate against them includes any
transcription slips in the source.

No real participant's recording is committed; private clips use
`--audio-dir` only: they are clip steps whose id has no committed opus,
supplied as `<audio-dir>/<id>.wav` (or `audio-dir:` in a scenario).

### Network impairment (netem)

`--netem loss=2%,delay=80ms` (only with `--catalogue --via call`) impairs the
synthetic participant's network. It runs rootless, in a user and network
namespace (`unshare`, `slirp4netns`, `tc netem`), and never uses `sudo`. The
`audio.netem` row is PASS with the spec when the impairment was applied. It
is reported SKIPPED, with the reason, when the tools or user namespaces are
not available, or when the wrapper fails with one of its reserved exit codes
95 to 98 (slirp4netns died, namespace handoff timed out, the `tap0` device
timed out, or `tc` failed). A SKIPPED row is not a pass: the run did not
exercise the impaired network.

## What a green report does not prove

- Human perception: a recogniser-friendly synthetic voice is not a human
  voice, headless Chrome with fake audio capture is not a real microphone in
  a real room.
- Load: this is a two-participant smoke run, not a capacity test.
- Anything outside the deployment fingerprint at run time — a report is only
  evidence for the deployment whose fingerprint it carries (ADR 0025).

## Red/green evidence for the live-trial failures

`docs/acceptance-evidence.md` records, for each of four failures seen in a
live trial, a red run against the pre-fix state and a green run after the
fix (or an explicit "pending `#issue`" when the fix has not landed).
