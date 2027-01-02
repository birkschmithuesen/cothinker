# Native Audio Capture Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A person in any online call on a Mac or Windows computer gets a CoThinker transcript with their own lines as `local` and the other people's as `remote:1`, `remote:2` (issue #374).

**Architecture:** A Python program on the computer records the microphone and the system's sound separately, puts both on one clock and sends them to two loopback ports of the STT service, opened by an extra compose file. The STT server labels the channels; for `whisper-local` a small voice model tells the remote voices apart. Design: [spec](../specs/2027-01-02-native-audio-capture-design.md), numbers: [measurements](../specs/2027-01-02-native-audio-capture-measurements.md).

**Tech Stack:** Python 3.11+, numpy, SoundCard 0.4.6, pyobjc-framework-CoreAudio 13.1 (macOS), faster-whisper 1.2.1, sherpa-onnx 2.0.4, Docker Compose, GitHub Actions.

## Global Constraints

- Everything in English; no person names, host names, internal tool names or task ids in files, issues or commits. Invented meetings and synthetic voices only.
- One branch and one pull request per chain, from a fresh `origin/main`, draft while in progress. PR body: what and why in plain words, `Closes #<sub-issue>`, `Part of #374`.
- Every commit is signed off (`git commit -s`); no `Co-Authored-By` trailer with a mail address that is not on `publish/allow-public.txt`.
- Do not create or change `kernel/`, `protocol/`, `adapter/`, top-level `speech/` or `GLOSSARY.md`. Do not change an accepted ADR.
- Audio never leaves the computer unless the user chose `STT_ENGINE=speechmatics-eu`. Voice embeddings are never written, logged or sent.
- Speaker labels: `local`, `remote`, `remote:N`. Ports: 5055 = `local`, 5056 = `remote`, published on `127.0.0.1` only.
- Sound format everywhere: 16 kHz, mono, signed 16-bit little-endian, blocks of 2048 samples.
- Oldest macOS: 14.2. Windows 10/11 with x64 Python.
- Exact pins: `SoundCard==0.4.6`, `pyobjc-framework-CoreAudio==13.1`, `sherpa-onnx==2.0.4`, `LABSN/sound-ci-helpers@55846af113d30a2e6aa99be178b41a59ea92c759`.
- Run root tests from the repository root with `python3 -m pytest -q <paths>`, stt tests with `cd stt && python3 -m pytest -q <paths>` (AGENTS.md rule 12).
- **Push lane:** an agent running this plan does not push. Steps marked **[push lane]** are done by whoever may push: push the branch, open or update the draft PR, wait for the named workflow, and put its result into the PR body.

## State of the code in this plan

The Python code and the diffs were taken out of this document, applied chain by chain to a scratch copy of `main` at c7b5dd27b on Linux, and every pytest command below gave the result written next to it. Not run anywhere yet, because that needs GitHub or a real computer: the three workflow files, `mac_tap.py`, `devices.py` on a real system, and everything in Docker. Those are exactly the steps marked [push lane] or assigned to a person.

If `main` has moved and a diff does not apply, make the same change by hand; the surrounding lines show where.

## File map

| File | Chain | Job |
|---|---|---|
| `tools/ci/audio_probe.py`, `.github/workflows/audio-probe.yml` | C1 (removed in C5) | measure what runners can record |
| `stt/fundusapps/stt_server/channel_speakers.py` | C2 | channel + engine label -> speaker |
| `stt/fundusapps/stt_server/whisper_segments.py` | C2 | Whisper segments -> events |
| `compose.capture.yaml` | C2, C4 | open the two ports |
| `tools/call_fixture.py`, `tests/fixtures/call/` | C3 | the synthetic call |
| `stt/fundusapps/stt_server/remote_speakers.py` | C4 | tell remote voices apart |
| `deploy/ci/capture_acceptance.py`, `.github/workflows/capture-acceptance.yml` | C4 | real engine, real stack |
| `stt/fundusapps/call_capture/` | C5 | the program on the user's computer |
| `deploy/ci/call_capture_check.py`, `.github/workflows/call-capture.yml` | C5 | real macOS and Windows |
| `docs/call-capture.md` | C6 | setup guide |
| `docs/evidence/call-capture.json`, `ROADMAP.md` | C7 | proof by real calls |

Order: C1 and C2 can run at the same time. Then C3, C4, C5, C6, C7. One change to the expected order of the proof: two *different* remote voices are first proven at the end of C4, not C3, because before C4 nothing local can tell them apart.

---

# Chain C1 — Measure what sound hosted runners can record

**Issue title:** CI probe: which sound can hosted macOS and Windows runners capture?
**Size:** S · **Depends on:** nothing
**Issue text:**

> Part of #374. Before we write the capture program, measure on GitHub's hosted macOS and Windows runners what actually opens: the microphone, the Windows system loopback, and the macOS system audio tap from Python, each with and without preparing the runner. The job reports numbers and never fails on silence. Done when one run has produced a table for macos-15, macos-26 and windows-2025 and the result is posted here.

**Test command:** `python3 -m pytest -q tests/test_audio_probe.py`, then the workflow run `audio-probe`.

### Task C1.1: The probe

**Files:**
- Create: `tools/ci/audio_probe.py`
- Create: `.github/workflows/audio-probe.yml`
- Test: `tests/test_audio_probe.py`

**Interfaces:**
- Consumes: nothing.
- Produces: one JSON line per case with `system`, `label` (`as delivered` or `prepared`), `case` (`devices`, `microphone`, `loopback`, `tap-autostart`, `tap-no-autostart`) and either `rms` + `tone` or `error`. C5 reads the results and deletes these files.

- [ ] **Step 1: Write the failing test** `tests/test_audio_probe.py`

```python
"""The runner sound probe reports a silent, failing or hanging case as such."""
from __future__ import annotations

import sys

import numpy as np

from tools.ci.audio_probe import RATE, run_case, tone_share


def test_only_the_played_tone_counts_as_heard():
    t = np.arange(RATE) / RATE
    noise = np.random.default_rng(1).normal(size=RATE)
    assert tone_share(0.1 * np.sin(2 * np.pi * 1000 * t)) > 0.99
    assert tone_share(noise) < 0.01
    assert tone_share(np.zeros(RATE)) == 0.0


def test_a_case_reports_its_result_or_its_failure():
    def run(code, limit=20):
        return run_case("x", "test", limit, [sys.executable, "-c", code])

    assert run("print('noise'); print('{\"rms\": 0.1}')")["rms"] == 0.1
    assert "exit 1: RuntimeError: no device" in run("raise RuntimeError('no device')")["error"]
    assert run("import time; time.sleep(30)", 0.5)["error"] == "no answer within 0 s"
```

- [ ] **Step 2: Run it**

Run: `python3 -m pytest -q tests/test_audio_probe.py`
Expected: FAIL, `ModuleNotFoundError: No module named 'tools.ci.audio_probe'`

- [ ] **Step 3: Write** `tools/ci/audio_probe.py`

```python
"""What sound can a hosted macOS or Windows runner capture? A measurement, not
a test: it always exits 0 and prints one JSON line per case.

    python tools/ci/audio_probe.py all --label "as delivered" --out probe.jsonl

Each case runs in a process of its own with a time limit, because a recorder
without a device can block for ever. While a case records, another process
plays a 1 kHz tone; `tone` is the share of the recorded energy at 1 kHz.
Needs numpy and SoundCard, on macOS also pyobjc-framework-CoreAudio.
"""
from __future__ import annotations

import argparse
import json
import platform
import subprocess
import sys
import uuid

RATE, TONE_HZ, SECONDS, LIMIT_S = 48000, 1000, 3, 45
CASES = {"darwin": ("devices", "microphone", "tap-autostart", "tap-no-autostart"),
         "win32": ("devices", "microphone", "loopback")}


def tone_share(x, rate: int = RATE, hz: float = TONE_HZ) -> float:
    import numpy as np

    power = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2
    freq = np.fft.rfftfreq(len(x), 1 / rate)
    total = float(power.sum())
    return float(power[abs(freq - hz) < 20].sum()) / total if total > 0 else 0.0


def play() -> None:
    import numpy as np
    import soundcard as sc

    t = np.arange((SECONDS + 4) * RATE) / RATE
    sc.default_speaker().play(0.3 * np.sin(2 * np.pi * TONE_HZ * t), RATE)


def record(microphone, **kw) -> dict:
    import numpy as np

    player = subprocess.Popen([sys.executable, __file__, "play"])
    try:
        with microphone.recorder(samplerate=RATE, **kw) as r:
            r.record(2 * RATE)                       # the player needs a moment
            x = r.record(SECONDS * RATE).mean(axis=1)
    finally:
        player.kill()
    return {"rms": round(float(np.sqrt(np.mean(x * x))), 5), "tone": round(tone_share(x), 3)}


def tap(autostart: bool) -> dict:
    import CoreAudio
    import soundcard as sc

    description = CoreAudio.CATapDescription.alloc().initStereoGlobalTapButExcludeProcesses_([])
    description.setPrivate_(True)
    status, tap_id = CoreAudio.AudioHardwareCreateProcessTap(description, None)
    if status != 0:
        return {"error": f"AudioHardwareCreateProcessTap status {status}"}
    try:
        status, device = CoreAudio.AudioHardwareCreateAggregateDevice({
            "name": "probe", "uid": str(uuid.uuid4()), "private": True, "tapautostart": autostart,
            "taps": [{"uid": str(description.UUID().UUIDString()), "drift": True}]}, None)
        if status != 0:
            return {"error": f"AudioHardwareCreateAggregateDevice status {status}"}
        try:
            return record(sc.get_microphone(int(device)))
        finally:
            CoreAudio.AudioHardwareDestroyAggregateDevice(device)
    finally:
        CoreAudio.AudioHardwareDestroyProcessTap(tap_id)


def case(name: str) -> dict:
    import soundcard as sc

    if name == "devices":
        return {"outputs": [s.name for s in sc.all_speakers()],
                "inputs": [m.name for m in sc.all_microphones()]}
    if name == "microphone":
        return {"device": sc.default_microphone().name,
                **record(sc.default_microphone(), channels=1)}
    if name == "loopback":
        speaker = sc.default_speaker()
        return {"device": speaker.name,
                **record(sc.get_microphone(speaker.id, include_loopback=True))}
    return tap(name == "tap-autostart")


def run_case(name: str, label: str, limit: float = LIMIT_S, command=None) -> dict:
    row = {"system": platform.platform(), "label": label, "case": name}
    command = command or [sys.executable, __file__, "case", name]
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=limit)
    except subprocess.TimeoutExpired:
        return {**row, "error": f"no answer within {limit:.0f} s"}
    try:
        return {**row, **json.loads(done.stdout.strip().splitlines()[-1])}
    except (IndexError, ValueError):
        last = (done.stderr.strip().splitlines() or ["no output"])[-1]
        return {**row, "error": f"exit {done.returncode}: {last[:300]}"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    everything = sub.add_parser("all")
    everything.add_argument("--label", required=True)
    everything.add_argument("--out", required=True)
    sub.add_parser("case").add_argument("name")
    sub.add_parser("play")
    a = ap.parse_args(argv)
    if a.cmd == "play":
        play()
    elif a.cmd == "case":
        print(json.dumps(case(a.name)))
    else:
        with open(a.out, "a", encoding="utf-8") as out:
            for name in CASES.get(sys.platform, ()):
                line = json.dumps(run_case(name, a.label))
                print(line, flush=True)
                out.write(line + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Run the test again**

Run: `python3 -m pytest -q tests/test_audio_probe.py`
Expected: `2 passed`

- [ ] **Step 5: Write** `.github/workflows/audio-probe.yml`

````yaml
name: audio-probe
# What sound can a hosted macOS or Windows runner capture? Measures and
# reports; it does not fail on silence (tools/ci/audio_probe.py).
on:
  workflow_dispatch:
  pull_request:
    branches: [main]
    paths:
      - .github/workflows/audio-probe.yml
      - tools/ci/audio_probe.py

permissions:
  contents: read

jobs:
  probe:
    strategy:
      fail-fast: false
      matrix:
        os: [macos-15, macos-26, windows-2025]
    runs-on: ${{ matrix.os }}
    timeout-minutes: 20
    defaults:
      run:
        shell: bash
    steps:
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683 # v4.2.2
      - uses: actions/setup-python@0b93645e9fea7318ecaed2b359559ac225c90a2b # v5.3.0
        with:
          python-version: "3.13"
      - run: python -m pip install numpy SoundCard==0.4.6
      - if: runner.os == 'macOS'
        run: python -m pip install pyobjc-framework-CoreAudio==13.1
      - name: the runner as delivered
        run: python tools/ci/audio_probe.py all --label "as delivered" --out probe.jsonl
      - name: a virtual sound card (Windows)
        if: runner.os == 'Windows'
        uses: LABSN/sound-ci-helpers@55846af113d30a2e6aa99be178b41a59ea92c759
      - name: allow system audio recording for this throwaway runner (macOS)
        if: runner.os == 'macOS'
        # The row format of the runner image's own configure-tccdb-macos.sh.
        run: |
          for client in /opt/hca/hosted-compute-agent /bin/bash "$(python -c 'import os, sys; print(os.path.realpath(sys.executable))')"; do
            row="'kTCCServiceAudioCapture','$client',1,2,4,1,NULL,NULL,NULL,'UNUSED',NULL,NULL,1736467200,NULL,NULL,'UNUSED',1736467200"
            sudo sqlite3 "/Library/Application Support/com.apple.TCC/TCC.db" "INSERT OR REPLACE INTO access VALUES($row);" || echo "system row refused: $client"
            sqlite3 "$HOME/Library/Application Support/com.apple.TCC/TCC.db" "INSERT OR REPLACE INTO access VALUES($row);" || echo "user row refused: $client"
          done
      - name: the runner prepared
        run: python tools/ci/audio_probe.py all --label "prepared" --out probe.jsonl
      - name: summary
        if: always()
        run: |
          { echo '```json'; cat probe.jsonl; echo '```'; } >> "$GITHUB_STEP_SUMMARY"
      - uses: actions/upload-artifact@v4
        if: always()
        with:
          name: audio-probe-${{ matrix.os }}
          path: probe.jsonl
````

- [ ] **Step 6: Commit**

```bash
git add tools/ci/audio_probe.py tests/test_audio_probe.py .github/workflows/audio-probe.yml
git commit -s -m "ci: measure what sound hosted macOS and Windows runners can capture"
```

### Task C1.2: Run it and record the result

**Files:** none in the repository.

**Interfaces:**
- Produces: the table below, filled in, as a comment on the sub-issue. C5 chooses its CI requirements from it.

- [ ] **Step 1 [push lane]: Push and wait for the workflow**

Run: `gh run watch <run id of audio-probe> --exit-status`
Expected: green on all three systems (the job is green even when a case fails).

- [ ] **Step 2 [push lane]: Read the numbers**

Run: `gh run download <run id of audio-probe>`
Expected: three folders, each with a `probe.jsonl`.

- [ ] **Step 3: Post the result on the sub-issue** in this form, one row per system, label and case. "Heard" means `tone` is at least 0.5.

```markdown
| System | Runner | Case | rms | tone | Heard | Error |
|---|---|---|---|---|---|---|
```

- [ ] **Step 4: Decide the macOS route for C5** and write the decision under the table:

| Result on macos-15, `prepared` | Decision |
|---|---|
| `tap-autostart` heard | C5 as written |
| only `tap-no-autostart` heard | C5 with `"tapautostart": False` in `mac_tap.py` |
| no status error, but not heard | C5 as written, and the macOS row of `call-capture.yml` gets `require: ""`; the proof moves to C7 |
| `AudioHardwareCreateProcessTap` or `...AggregateDevice` status not 0 | stop before C5; ask the maintainer on #374 about the fallback (audiotee built in CI needs a signing decision, see the spec) |

---

# Chain C2 — Two named channels into the STT service

**Issue title:** STT: accept a captured call as two channels, `local` and `remote`
**Size:** M · **Depends on:** nothing
**Issue text:**

> Part of #374. The STT server gets two inputs with the fixed names `local` (microphone) and `remote` (the call's sound), and these names reach the transcript. With Speechmatics, both channels would currently appear as the same speaker `S1`; labels are therefore qualified by channel (`remote:1`, `remote:2`). A second compose file, `compose.capture.yaml`, opens one port per channel on this computer's loopback. The default demo does not change, and the demo engine refuses this mode because it hears no audio. First step: an ADR for the two-channel decision, in its own pull request.

**Test command:** `python3 -m pytest -q tests/test_compose_capture.py tests/test_deploy_stt_engine.py tests/test_compose_file.py` and `cd stt && python3 -m pytest -q fundusapps/stt_server/tests/test_call_channels.py fundusapps/stt_server/tests/test_speechmatics_rt_backend.py fundusapps/stt_server/tests/test_args_config.py`

### Task C2.1: The ADR, in its own pull request

**Files:**
- Create: `docs/adr/<next free number>-a-call-is-captured-as-two-channels.md`
- Modify: `docs/adr/README.md` (index line, same form as its neighbours)

**Interfaces:** Produces: the accepted decision the other tasks cite.

- [ ] **Step 1: Find the number.** Run `git ls-tree --name-only origin/main docs/adr/` and `gh pr list --state open --search "ADR in:title"`; take the next number neither uses.
- [ ] **Step 2: Write the ADR** from `docs/adr/0000-template.md`, status `proposed`, with the text under "ADR needed" in the spec: each of its parts (Context, Decision, Consequences, Rejected) goes under the heading of the same name.
- [ ] **Step 3: Check.** Run `python3 -m pytest -q tests/test_doc_links.py tests/test_language_guard.py`. Expected: all pass.
- [ ] **Step 4: Commit**

```bash
git add docs/adr
git commit -s -m "docs(adr): a call on any platform is captured as two channels"
```

- [ ] **Step 5 [push lane]: Open the pull request** with label `needs-human`. An ADR needs the maintainer's explicit go; the other tasks can be written meanwhile but merge after it.

### Task C2.2: Channel names and labels in the STT server

**Files:**
- Create: `stt/fundusapps/stt_server/channel_speakers.py`, `stt/fundusapps/stt_server/whisper_segments.py`
- Modify: `stt/fundusapps/stt_server/args.py`, `pcm_source.py`, `sr.py`, `backends/speechmatics_rt_backend.py`, `backends/whisper_backend.py` (all under `stt/fundusapps/stt_server/`)
- Test: `stt/fundusapps/stt_server/tests/test_call_channels.py`

**Interfaces:**
- Consumes: `TranscriptionEvent` and its optional `speaker`/`channel` attributes (`events.py`).
- Produces:
  - `channel_speakers`: `LOCAL = "local"`, `REMOTE = "remote"`, `CALL_CHANNELS`, `remote_speaker(number: int) -> str`, `channel_speaker(channel: str, label: str | None) -> str | None`
  - `whisper_segments.segment_events(segments, audio, recognizer_id, turn_id, remote_label=None) -> Iterator[TranscriptionEvent]`, where `remote_label(audio: np.ndarray) -> str` is supplied by C4
  - server options `--channels local remote` (after the engine name) and `--pcm-allow-nonloopback` (before it)

- [ ] **Step 1: Write the failing test** `stt/fundusapps/stt_server/tests/test_call_channels.py`

```python
"""The two channels of a captured call: labels, arguments, PCM inputs.

Every text is an invented placeholder; no audio is committed.
"""
import sys
from types import SimpleNamespace

import numpy as np
import pytest

_original_argv = sys.argv.copy()
sys.argv = ["pytest", "vosk"]
from fundusapps.stt_server.args import parser  # noqa: E402
from fundusapps.stt_server.pcm_source import PcmTcpSource, parse_tcp_device  # noqa: E402
sys.argv = _original_argv

from fundusapps.stt_server.backends.speechmatics_rt_backend import _UtteranceCollector  # noqa: E402
from fundusapps.stt_server.channel_speakers import channel_speaker  # noqa: E402
from fundusapps.stt_server.events import EventBus  # noqa: E402
from fundusapps.stt_server.whisper_segments import segment_events  # noqa: E402


@pytest.mark.parametrize("channel, label, expected", [
    ("local", "S1", "local"), ("local", "S2", "local"), ("local", None, "local"),
    ("remote", "S1", "remote:1"), ("remote", "S12", "remote:12"),
    ("remote", "UU", "remote"), ("remote", None, "remote"),
    ("remote", "speaker3", "remote"), ("remote", "S1x", "remote"), ("remote", "xS1", "remote"),
    ("0", "S1", "S1"), ("0", None, None), ("left", "S2", "S2"),
])
def test_labels_are_qualified_by_channel_only_on_a_call(channel, label, expected):
    assert channel_speaker(channel, label) == expected


def test_the_same_engine_label_on_both_channels_is_two_speakers():
    bus = EventBus()
    sub = bus.subscribe()
    for channel in ("local", "remote"):
        col = _UtteranceCollector(channel, bus)
        col.on_final("eins zwei.", "S1", 0.0, 0.5)
        col.flush()
    events = [sub.get_nowait().to_dict() for _ in range(2)]
    assert [(e["speaker"], e["recognizer_id"], e["channel"]) for e in events] == [
        ("local", "local", "local"), ("remote:1", "remote:1", "remote")]


def _segments(*spans):
    return [SimpleNamespace(text=f" text {i} ", start=a, end=b, avg_logprob=-0.1)
            for i, (a, b) in enumerate(spans)]


def test_whisper_labels_each_remote_segment_from_its_own_audio():
    audio = np.concatenate([np.full(16000, 0.1), np.full(16000, 0.2)]).astype(np.float32)
    seen = []

    def label(x):
        seen.append((len(x), round(float(x.mean()), 2)))
        return f"remote:{len(seen)}"

    events = list(segment_events(_segments((0, 1), (1, 2)), audio, "remote", "t1", label))
    assert [e.to_dict()["speaker"] for e in events] == ["remote:1", "remote:2"]
    assert seen == [(16000, 0.1), (16000, 0.2)]


def test_whisper_without_a_voice_model_names_the_channel_only():
    audio = np.zeros(16000, dtype=np.float32)
    for channel in ("local", "remote"):
        (e,) = segment_events(_segments((0, 1)), audio, channel, "t1")
        assert e.to_dict()["speaker"] == channel and e.to_dict()["channel"] == channel


def test_whisper_never_asks_for_a_voice_on_the_local_channel():
    (e,) = segment_events(_segments((0, 1)), np.zeros(16000, np.float32), "local", "t1",
                          lambda x: pytest.fail("local is one person"))
    assert e.speaker == "local"


def test_other_channels_keep_the_event_shape_they_had():
    (e,) = segment_events(_segments((0, 1)), np.zeros(16000, np.float32), "0", "t1")
    assert "speaker" not in e.to_dict() and "channel" not in e.to_dict()


def test_the_command_line_takes_both_call_channels():
    ns = parser.parse_args(["whisper", "--channels", "local", "remote"])
    assert ns.channels == ["local", "remote"] and ns.pcm_allow_nonloopback is False


def test_a_pcm_input_off_loopback_needs_the_named_flag():
    with pytest.raises(ValueError, match="--pcm-allow-nonloopback"):
        parse_tcp_device("tcp:0.0.0.0:5055")
    with pytest.raises(ValueError):
        PcmTcpSource("tcp:0.0.0.0:5055", 16000)
    assert parse_tcp_device("tcp:0.0.0.0:5055", allow_nonloopback=True) == ("0.0.0.0", 5055)
    assert parse_tcp_device("tcp:127.0.0.1:5055") == ("127.0.0.1", 5055)
```

- [ ] **Step 2: Run it**

Run: `cd stt && python3 -m pytest -q fundusapps/stt_server/tests/test_call_channels.py`
Expected: FAIL at collection, `ModuleNotFoundError: No module named 'fundusapps.stt_server.channel_speakers'`

- [ ] **Step 3: Write** `stt/fundusapps/stt_server/channel_speakers.py`

```python
"""Who speaks on the two channels of a captured call.

The capture bridge (fundusapps.call_capture) sends the microphone as channel
`local` and the call's sound as channel `remote`. `local` is one person by
definition; `remote` carries everybody else, so its speakers are numbered.
Labels are opaque ids, never names.
"""
from __future__ import annotations

import re
from typing import Optional

LOCAL = "local"
REMOTE = "remote"
CALL_CHANNELS = (LOCAL, REMOTE)


def remote_speaker(number: int) -> str:
    return f"{REMOTE}:{number}"


def channel_speaker(channel: str, label: Optional[str]) -> Optional[str]:
    """The transcript label for an engine's diarization `label` (`S1`, `S2`,
    `UU` = unknown) on `channel`. Two sessions both start counting at `S1`,
    so the label alone would merge the microphone with a remote voice. Any
    other channel keeps the engine's label unchanged."""
    if channel == LOCAL:
        return LOCAL
    if channel == REMOTE:
        match = re.fullmatch(r"S(\d+)", label or "")
        return remote_speaker(int(match[1])) if match else REMOTE
    return label
```

- [ ] **Step 4: Write** `stt/fundusapps/stt_server/whisper_segments.py`

```python
"""Whisper segments -> `final` events, one per segment.

Kept apart from backends/whisper_backend.py so it can be tested without
faster-whisper installed.
"""
from __future__ import annotations

import time
from typing import Callable, Iterator, Optional

import numpy as np

from fundusapps.stt_server.channel_speakers import CALL_CHANNELS, REMOTE
from fundusapps.stt_server.events import TranscriptionEvent

RATE = 16000


def segment_events(segments, audio: np.ndarray, recognizer_id: str,
                   turn_id: Optional[str],
                   remote_label: Optional[Callable[[np.ndarray], str]] = None,
                   ) -> Iterator[TranscriptionEvent]:
    """`audio` is the chunk the segments were recognised in (float32, 16 kHz).

    On a captured call every event carries `speaker` and `channel`. With
    `remote_label`, each segment of the remote channel is labelled from its
    own stretch of audio, because one chunk may hold several voices.
    """
    for segment in segments:
        text = (segment.text or "").strip()
        if not text:
            continue
        event = TranscriptionEvent(
            recognizer_id=recognizer_id, type="final", text=text,
            timestamp=time.time(), backend="whisper",
            confidence=getattr(segment, "avg_logprob", None), turn_id=turn_id)
        if recognizer_id in CALL_CHANNELS:
            speaker = recognizer_id
            if recognizer_id == REMOTE and remote_label is not None:
                start = max(0, int(segment.start * RATE))
                speaker = remote_label(audio[start:int(segment.end * RATE)])
            setattr(event, "speaker", speaker)
            setattr(event, "channel", recognizer_id)
        yield event
```

- [ ] **Step 5: Apply these changes**

```diff
--- a/stt/fundusapps/stt_server/args.py
+++ b/stt/fundusapps/stt_server/args.py
@@ -75,6 +75,10 @@
 parser.add_argument('--port', type=int, help='Port to run the server on', default=config['STT_PORT'])
 parser.add_argument('--audio_devices', type=str, nargs='+', default=config['SST_AUDIO_DEVICES'].split(','), help='Audio device to use for STT')
 parser.add_argument('--sample_rates', type=int,  nargs='+', default=[int(sr) for sr in config['STT_AUDIO_DEVICES_SR'].split(',')], help='Sample rate for audio recording')
+parser.add_argument('--pcm-allow-nonloopback', dest='pcm_allow_nonloopback', action='store_true',
+                    help='Let tcp: inputs listen on an address that is not loopback. Only for a '
+                         'container whose ports are published on the host loopback '
+                         '(compose.capture.yaml): whoever can connect is transcribed.')
 parser.add_argument('--log_folder'    , type=str, default="logs/sst_server")
 parser.add_argument('--sid', type=str, default=None, help='Session ID to use when sending messages to botland')
 parser.add_argument('--settings-file', dest='settings_file', type=str,
@@ -113,9 +117,12 @@
 #   python -m fundusapps.stt_server ... vosk --channels left right --asio-channels 13 14 --model M
 _channel_parent = argparse.ArgumentParser(add_help=False)
 _channel_parent.add_argument('--channels', type=str, nargs='*',
-                    choices=['left', 'right', 'regie', 'audience'], default=None,
+                    choices=['left', 'right', 'regie', 'audience', 'local', 'remote'],
+                    default=None,
                     help='Per-recognizer channel selector: left/right (legacy stereo demux) '
-                         'or regie/audience (Fireface ASIO input 13/14). One value per recognizer.')
+                         'or regie/audience (Fireface ASIO input 13/14). local/remote: the two '
+                         'mono inputs of a captured call (fundusapps.call_capture). '
+                         'One value per recognizer.')
 _channel_parent.add_argument('--asio-channels', dest='asio_channels', type=int, nargs='+',
                     default=_parse_asio_channels_env(),
                     help='1-indexed ASIO input channels for the single configured device. '
```

```diff
--- a/stt/fundusapps/stt_server/pcm_source.py
+++ b/stt/fundusapps/stt_server/pcm_source.py
@@ -7,9 +7,9 @@
 blocks: same subscriber fan-out, same peak/RMS metering, same block size.
 The audio clock therefore counts these samples like any others.
 
-Selected with `--audio_devices tcp:127.0.0.1:5053`. Loopback only:
-anything that can connect to the port is transcribed as if it were the
-meeting.
+Selected with `--audio_devices tcp:127.0.0.1:5053`. Loopback only, unless
+`--pcm-allow-nonloopback` is given: anything that can connect to the port
+is transcribed as if it were the meeting.
 """
 import logging
 import socket
@@ -25,13 +25,14 @@
     return isinstance(device, str) and device.strip().startswith(TCP_PREFIX)
 
 
-def parse_tcp_device(device):
+def parse_tcp_device(device, allow_nonloopback=False):
     rest = device.strip()[len(TCP_PREFIX):]
     host, sep, port = rest.rpartition(":")
     if not sep or not host:
         raise ValueError(f"tcp device must look like tcp:127.0.0.1:5053, got {device!r}")
-    if host not in _LOOPBACK:
-        raise ValueError(f"tcp device must be on loopback, got host {host!r}")
+    if host not in _LOOPBACK and not allow_nonloopback:
+        raise ValueError(f"tcp device must be on loopback, got host {host!r} "
+                         "(--pcm-allow-nonloopback lifts this)")
     try:
         port_no = int(port)
     except ValueError:
@@ -45,11 +46,11 @@
     """AudioSource whose frames come from one TCP client at a time."""
 
     def __init__(self, device, sample_rate, num_channels=1,
-                 asio_channels=None, blocksize=4096):
+                 asio_channels=None, blocksize=4096, allow_nonloopback=False):
         super().__init__(device=device, sample_rate=sample_rate,
                          num_channels=num_channels, asio_channels=None,
                          blocksize=blocksize)
-        self.host, self.port = parse_tcp_device(device)
+        self.host, self.port = parse_tcp_device(device, allow_nonloopback)
         self.clients_accepted = 0
         self._server = None
         self._thread = None
```

```diff
--- a/stt/fundusapps/stt_server/sr.py
+++ b/stt/fundusapps/stt_server/sr.py
@@ -826,7 +826,9 @@
         if is_tcp_device(device):
             return PcmTcpSource(device=device, sample_rate=sample_rate,
                                 num_channels=num_channels,
-                                blocksize=self.chunk_size)
+                                blocksize=self.chunk_size,
+                                allow_nonloopback=getattr(
+                                    args, "pcm_allow_nonloopback", False))
         return AudioSource(
             device=device,
             sample_rate=sample_rate,
```

```diff
--- a/stt/fundusapps/stt_server/backends/speechmatics_rt_backend.py
+++ b/stt/fundusapps/stt_server/backends/speechmatics_rt_backend.py
@@ -17,7 +17,9 @@
   ..., `UU` = unknown) instead of the audio channel. That is the field
   `gateway/consumer.py` reads as the speaker (`spk`), so the label shows in
   the protocol without any consumer change. The channel id stays available
-  as the extra `channel` key; the label also as `speaker`.
+  as the extra `channel` key; the label also as `speaker`. On a captured
+  call (channels `local` and `remote`) the label is qualified by channel
+  (channel_speakers.py), because both sessions start counting at `S1`.
 * `t_start`/`t_end`: Speechmatics word times are relative to the start of
   the WebSocket session; the audio-clock offset of the first chunk sent in
   that session turns them into audio-clock seconds, as in ElevenLabs.
@@ -41,6 +43,7 @@
 
 from fundusapps.common.turnid import ulid_now
 from fundusapps.stt_server.backends.base import RecognizerBackend
+from fundusapps.stt_server.channel_speakers import channel_speaker
 from fundusapps.stt_server.events import EventBus, TranscriptionEvent
 from fundusapps.stt_server.instance_vocab import load_vocab_file
 from fundusapps.stt_server.track_speaker_resolver import build_speaker_resolver
@@ -146,6 +149,7 @@
 
     def _event(self, type_: str, text: str, label: Optional[str],
                start: Optional[float], end: Optional[float]) -> TranscriptionEvent:
+        label = channel_speaker(self.channel_id, label)
         t_start, t_end = self._clock(start), self._clock(end)
         if t_start is None or t_end is None:
             t_start = t_end = None
```

```diff
--- a/stt/fundusapps/stt_server/backends/whisper_backend.py
+++ b/stt/fundusapps/stt_server/backends/whisper_backend.py
@@ -45,6 +45,7 @@
 
 from fundusapps.stt_server.events import EventBus, TranscriptionEvent
 from fundusapps.stt_server.backends.base import RecognizerBackend
+from fundusapps.stt_server.whisper_segments import segment_events
 
 
 WHISPER_RATE = 16000
@@ -143,19 +144,7 @@
                 )
                 segments_list = list(segments)
                 texts = [s.text.strip() for s in segments_list if (s.text or "").strip()]
-                for s in segments_list:
-                    text = (s.text or "").strip()
-                    if not text:
-                        continue
-                    ev = TranscriptionEvent(
-                        recognizer_id=recognizer_id,
-                        type="final",
-                        text=text,
-                        timestamp=time.time(),
-                        backend="whisper",
-                        confidence=getattr(s, "avg_logprob", None),
-                        turn_id=turn_id,
-                    )
+                for ev in segment_events(segments_list, audio_f32, recognizer_id, turn_id):
                     self._bus.publish(ev)
                 if chunk_path is not None:
                     duration = len(audio_f32) / WHISPER_RATE
```

- [ ] **Step 6: Run the tests**

Run: `cd stt && python3 -m pytest -q fundusapps/stt_server/tests/test_call_channels.py fundusapps/stt_server/tests/test_speechmatics_rt_backend.py fundusapps/stt_server/tests/test_args_config.py fundusapps/stt_server/tests/test_levels_and_device_switch.py`
Expected: all pass (71 in the scratch run)

- [ ] **Step 7: Commit**

```bash
git add stt/fundusapps/stt_server
git commit -s -m "feat(stt): name the two channels of a captured call local and remote"
```

### Task C2.3: Open the two ports

**Files:**
- Create: `compose.capture.yaml`
- Modify: `deploy/stt_engine.py`
- Test: `tests/test_compose_capture.py` (new), `tests/test_deploy_stt_engine.py` (append)

**Interfaces:**
- Consumes: the two server options from C2.2.
- Produces: `python -m deploy.stt_engine --capture`; `CAPTURE_INPUTS: dict[str, str]`; `Engine.captures: bool`; `capture_command(engine, argv) -> list[str]`. Host ports 5055 and 5056.

- [ ] **Step 1: Write the failing test** `tests/test_compose_capture.py`

```python
"""compose.capture.yaml opens exactly two host ports, on loopback only, and
adds nothing else to the stack."""
from __future__ import annotations

from pathlib import Path

import yaml

from deploy import compose_check as cc
from deploy.stt_engine import CAPTURE_INPUTS

REPO = Path(__file__).resolve().parents[1]
TEXT = (REPO / "compose.capture.yaml").read_text(encoding="utf-8")
OVERLAY = yaml.safe_load(TEXT)


def test_only_stt_publishes_and_only_on_this_computers_loopback():
    assert cc.published(OVERLAY) == {
        "stt": ["127.0.0.1:5055:5055", "127.0.0.1:5056:5056"]}


def test_the_published_ports_are_the_ones_the_engine_opens():
    opened = {d.rpartition(":")[2] for d in CAPTURE_INPUTS.values()}
    assert opened == {p.rpartition(":")[2] for p in cc.published(OVERLAY)["stt"]}


def test_the_stt_service_starts_in_capture_mode():
    assert OVERLAY["services"]["stt"]["command"] == [
        "python", "-m", "deploy.stt_engine", "--capture"]


def test_the_overlay_reads_no_variable_and_pulls_no_image():
    assert cc.interpolations(TEXT) == {}
    assert all("image" not in s and "build" not in s for s in OVERLAY["services"].values())
```

and append the new cases to `tests/test_deploy_stt_engine.py`:

```diff
--- a/tests/test_deploy_stt_engine.py
+++ b/tests/test_deploy_stt_engine.py
@@ -135,3 +135,32 @@
         mkdir = [l for l in before_user.splitlines() if "mkdir" in l and logs in l]
         chown = [l for l in before_user.splitlines() if "chown" in l and logs in l]
         assert mkdir and chown, f"{engine.name}: {logs} is not made and chowned before USER"
+
+
+# ------------------------------------------------- --capture (compose.capture.yaml)
+@pytest.mark.parametrize("environ, backend", [
+    ({"STT_ENGINE": "speechmatics-eu", "SPEECHMATICS_API_KEY": SENTINEL}, "speechmatics-rt"),
+    ({"STT_ENGINE": "whisper-local"}, "whisper"),
+])
+def test_capture_opens_one_input_per_channel_of_the_call(environ, backend):
+    code, [(argv, _cwd, env)] = _started(environ, argv=["--capture"])
+    assert code == 0
+    assert argv.index("--pcm-allow-nonloopback") < argv.index(backend)
+    assert argv[argv.index("--channels") + 1:argv.index("--channels") + 3] == ["local", "remote"]
+    assert argv.index("--channels") > argv.index(backend)
+    assert env["SST_AUDIO_DEVICES"] == "tcp:0.0.0.0:5055,tcp:0.0.0.0:5056"
+    assert env["STT_AUDIO_DEVICES_SR"] == "16000,16000"
+
+
+def test_without_capture_the_input_stays_on_the_containers_loopback():
+    code, [(argv, _cwd, env)] = _started({"STT_ENGINE": "whisper-local"})
+    assert code == 0 and "--pcm-allow-nonloopback" not in argv and "--channels" not in argv
+    assert env["SST_AUDIO_DEVICES"] == "tcp:127.0.0.1:5053"
+
+
+@pytest.mark.parametrize("extra", [[], ["--check"]])
+def test_the_replay_engine_refuses_to_pretend_it_heard_a_call(extra, capsys):
+    code, calls = _started({}, argv=["--capture", *extra])
+    assert code == 2 and calls == []
+    err = capsys.readouterr().err
+    assert "STT_ENGINE=replay" in err and "speechmatics-eu or whisper-local" in err
```

- [ ] **Step 2: Run them**

Run: `python3 -m pytest -q tests/test_compose_capture.py tests/test_deploy_stt_engine.py`
Expected: FAIL at collection, `ImportError: cannot import name 'CAPTURE_INPUTS' from 'deploy.stt_engine'`

- [ ] **Step 3: Write** `compose.capture.yaml`

```yaml
# Your own call as the input: the capture bridge on this computer
# (stt/fundusapps/call_capture) sends the microphone to port 5055 and the
# call's sound to port 5056. Used together with compose.yaml:
#   docker compose -f compose.yaml -f compose.capture.yaml up
#
# Both ports are published on this computer's loopback only. Any program on
# this computer that connects to them is transcribed as meeting audio.
# Not together with --profile jitsi: in this mode the tap's input is closed.
services:
  stt:
    command: ["python", "-m", "deploy.stt_engine", "--capture"]
    ports:
      - "127.0.0.1:5055:5055"
      - "127.0.0.1:5056:5056"
```

- [ ] **Step 4: Apply this change**

```diff
--- a/deploy/stt_engine.py
+++ b/deploy/stt_engine.py
@@ -36,6 +36,10 @@
 # The STT server's own audio input: PCM over TCP on loopback only
 # (stt/fundusapps/stt_server/pcm_source.py), fed by the listen-only tap.
 PCM_INPUT = "tcp:127.0.0.1:5053"
+# --capture (compose.capture.yaml): one PCM input per channel of a call
+# captured on the host. They listen on every address of the container; the
+# compose file publishes them on the host's loopback only.
+CAPTURE_INPUTS = {"local": "tcp:0.0.0.0:5055", "remote": "tcp:0.0.0.0:5056"}
 
 
 class EngineRefused(Exception):
@@ -51,6 +55,7 @@
     cwd: str
     note: str
     needs_modules: tuple[str, ...] = ()
+    captures: bool = False      # serves --capture (the engine hears real audio)
 
 
 ENGINES: dict[str, Engine] = {}
@@ -96,12 +101,12 @@
     name="speechmatics-eu", required=STT_ENGINE_REQUIRED["speechmatics-eu"],
     command=_speechmatics_command, cwd="stt",
     note="audio is sent to Speechmatics' EU endpoint for transcription",
-    needs_modules=STT_SERVER_MODULES))
+    needs_modules=STT_SERVER_MODULES, captures=True))
 register(Engine(
     name="whisper-local", required=STT_ENGINE_REQUIRED["whisper-local"],
     command=_whisper_command, cwd="stt",
     note="audio stays on this machine; the model is downloaded once",
-    needs_modules=STT_SERVER_MODULES + ("faster_whisper",)))
+    needs_modules=STT_SERVER_MODULES + ("faster_whisper",), captures=True))
 
 
 def select(environ: Mapping[str, str], *,
@@ -128,12 +133,25 @@
     return engine
 
 
-def process_env(environ: Mapping[str, str], host: str, port: int) -> dict:
+def capture_command(engine: Engine, argv: list[str]) -> list[str]:
+    """The engine's command, listening to the two channels of a captured call."""
+    if not engine.captures:
+        raise EngineRefused(
+            f"{ENV}={engine.name} plays an invented meeting and hears no audio, so it cannot "
+            "transcribe a captured call. Set STT_ENGINE to speechmatics-eu or whisper-local in "
+            ".env. Nothing was started and no other engine is tried.")
+    at = argv.index("fundusapps.stt_server") + 1
+    return [*argv[:at], "--pcm-allow-nonloopback", *argv[at:],
+            "--channels", *CAPTURE_INPUTS]
+
+
+def process_env(environ: Mapping[str, str], host: str, port: int,
+                inputs: tuple[str, ...] = (PCM_INPUT,)) -> dict:
     """The engine's environment: the service's own, plus the four settings
     `stt/fundusapps/stt_server/args.py` requires at import time."""
     env = dict(environ)
-    env.update(STT_HOST=host, STT_PORT=str(port), SST_AUDIO_DEVICES=PCM_INPUT,
-               STT_AUDIO_DEVICES_SR="16000")
+    env.update(STT_HOST=host, STT_PORT=str(port), SST_AUDIO_DEVICES=",".join(inputs),
+               STT_AUDIO_DEVICES_SR=",".join(["16000"] * len(inputs)))
     env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(REPO / "stt"), str(REPO),
                                                       env.get("PYTHONPATH", "")]))
     return env
@@ -171,6 +189,8 @@
     mode = ap.add_mutually_exclusive_group()
     mode.add_argument("--check", action="store_true", help="validate the choice, start nothing")
     mode.add_argument("--prefetch", action="store_true", help="download the local Whisper model")
+    ap.add_argument("--capture", action="store_true",
+                    help="listen to a call captured on the host (compose.capture.yaml)")
     a = ap.parse_args(argv)
     environ = os.environ if environ is None else environ
     try:
@@ -178,6 +198,10 @@
             print(f"stt: {prefetch(environ, download=download, has_module=has_module)}", flush=True)
             return 0
         engine = select(environ, has_module=has_module)
+        command = engine.command(environ, a.host, a.port)
+        inputs = (PCM_INPUT,)
+        if a.capture:
+            command, inputs = capture_command(engine, command), tuple(CAPTURE_INPUTS.values())
     except EngineRefused as e:
         print(f"stt: {e}", file=sys.stderr, flush=True)
         return 2
@@ -185,8 +209,7 @@
         print(f"stt: engine {engine.name} is configured ({engine.note})", flush=True)
         return 0
     print(f"stt: starting engine {engine.name} ({engine.note})", flush=True)
-    run(engine.command(environ, a.host, a.port), REPO / engine.cwd,
-        process_env(environ, a.host, a.port))
+    run(command, REPO / engine.cwd, process_env(environ, a.host, a.port, inputs))
     return 0
 
 
```

- [ ] **Step 5: Run the tests**

Run: `python3 -m pytest -q tests/test_compose_capture.py tests/test_deploy_stt_engine.py tests/test_compose_file.py tests/test_self_hosting_doc.py`
Expected: all pass

- [ ] **Step 6: Commit**

```bash
git add compose.capture.yaml deploy/stt_engine.py tests/test_compose_capture.py tests/test_deploy_stt_engine.py
git commit -s -m "feat(deploy): compose.capture.yaml opens one loopback port per call channel"
```

---

# Chain C3 — The synthetic call and the Linux acceptance test

**Issue title:** Synthetic three-person call as a test fixture, replayed through both channels
**Size:** S · **Depends on:** C2
**Issue text:**

> Part of #374. An invented call between three synthetic voices (one local, two remote) as two sound files on one clock, with the program that makes them and their licence. A test plays both into the real STT server inputs and checks that every line arrives on its own channel at its own time. A second test runs the same call through the Meet Dev template and checks that all three speakers stay apart in the minutes and on the stage.

**Test command:** `python3 -m pytest -q tests/test_meet_dev_call_capture.py` and `cd stt && python3 -m pytest -q fundusapps/stt_server/tests/test_call_channels_e2e.py`

### Task C3.1: The fixture and the two-input test

**Files:**
- Create: `tools/call_fixture.py`, `tests/fixtures/call/local.wav`, `tests/fixtures/call/remote.wav`, `tests/fixtures/call/meeting.json`
- Modify: `publish/binaries-checked.txt`, `THIRD_PARTY.md`
- Test: `stt/fundusapps/stt_server/tests/test_call_channels_e2e.py`

**Interfaces:**
- Consumes: `segment_events` (C2.2), `feed_wav.main(argv)` (exists).
- Produces: `tests/fixtures/call/meeting.json`, a list of `{"channel": "local"|"remote", "voice": "local"|"remote-a"|"remote-b", "text", "t_start", "t_end"}`; the two WAV files, 16 kHz mono 16-bit, equal length. C4 and C5 use them.

- [ ] **Step 1: Write the failing test** `stt/fundusapps/stt_server/tests/test_call_channels_e2e.py`

```python
"""The synthetic call through the real server input path: two `tcp:` inputs,
the real STTServer, VAD, clock and event bus. Only the speech recognition is
a stand-in: it returns one placeholder text per chunk.

Fixture: tests/fixtures/call (made by tools/call_fixture.py).
"""
import json
import socket
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

_original_argv = sys.argv.copy()
sys.argv = ["pytest", "vosk"]
from fundusapps.stt_server.sr import STTServer  # noqa: E402
sys.argv = _original_argv

from fundusapps.bbb_tap import feed_wav  # noqa: E402
from fundusapps.stt_server.backends.base import RecognizerBackend  # noqa: E402
from fundusapps.stt_server.events import EventBus  # noqa: E402
from fundusapps.stt_server.whisper_segments import segment_events  # noqa: E402

CALL = Path(__file__).resolve().parents[4] / "tests" / "fixtures" / "call"
SPEED = 8.0


class PlaceholderAsr(RecognizerBackend):
    """One segment per chunk, shaped by the production segment code."""

    @classmethod
    def from_args(cls, event_bus, args):
        return cls(event_bus)

    def wants_streaming(self):
        return False

    def process_chunk(self, audio, recognizer_id, turn_id=None):
        x = audio.astype(np.float32) / 32768.0
        segment = SimpleNamespace(text="placeholder", start=0.0, end=len(x) / 16000)
        for event in segment_events([segment], x, recognizer_id, turn_id):
            self._bus.publish(event)
        return iter(())

    def close(self):
        pass


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def finals():
    bus = EventBus()
    sub = bus.subscribe()
    devices = {c: f"tcp:127.0.0.1:{_free_port()}" for c in ("local", "remote")}
    meeting = json.loads((CALL / "meeting.json").read_text(encoding="utf-8"))
    with STTServer(audio_device_indexes=list(devices.values()), backend=PlaceholderAsr(bus),
                   event_bus=bus, sample_rates=[16000, 16000], channels=list(devices),
                   vad_min_silence_ms=500, vad_min_speech_ms=250, vad_energy_threshold=0.01):
        feeds = [threading.Thread(target=feed_wav.main, args=([
            str(CALL / f"{c}.wav"), "--pcm", d, "--speed", str(SPEED), "--lead-silence", "0"],))
            for c, d in devices.items()]
        for f in feeds:
            f.start()
        for f in feeds:
            f.join(timeout=60)
        out, deadline = [], time.time() + 15
        while time.time() < deadline and len(out) < len(meeting):
            try:
                ev = sub.get(timeout=0.2)
            except Exception:
                continue
            if ev.type == "final":
                out.append(ev.to_dict())
    return out, meeting


def _spoken(rows, channel):
    """Speech intervals of one channel, pauses inside a line joined."""
    out = []
    for a, b in sorted((r["t_start"], r["t_end"]) for r in rows if r["channel"] == channel):
        if out and a - out[-1][1] < 0.85:
            out[-1][1] = b
        else:
            out.append([a, b])
    return out


@pytest.mark.parametrize("channel", ["local", "remote"])
def test_every_line_arrives_on_its_own_channel_at_its_own_time(finals, channel):
    got, meeting = finals
    want = _spoken(meeting, channel)
    have = _spoken(got, channel)
    assert len(have) == len(want), (have, want)
    for (a, b), (x, y) in zip(have, want):
        assert abs(a - x) < 0.3 and abs(b - y) < 0.3


def test_both_speakers_reach_the_wire_by_name(finals):
    got, _ = finals
    assert {e["speaker"] for e in got} == {"local", "remote"}
    assert all(e["recognizer_id"] == e["channel"] for e in got)
```

- [ ] **Step 2: Run it**

Run: `cd stt && python3 -m pytest -q fundusapps/stt_server/tests/test_call_channels_e2e.py`
Expected: ERROR, `FileNotFoundError: ... tests/fixtures/call/meeting.json`

- [ ] **Step 3: Write** `tools/call_fixture.py`

```python
"""Build tests/fixtures/call/: an invented call between three synthetic voices.

`local.wav` is the microphone channel (one voice), `remote.wav` the call's
sound (two voices); both run on the same clock, 16 kHz mono 16-bit.
`meeting.json` says who speaks when. No recording of a person is involved:
the voices are synthesised by Kokoro-82M (Apache-2.0) through sherpa-onnx
(Apache-2.0), and the text is invented.

    pip install sherpa-onnx==2.0.4 numpy
    curl -LO https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/kokoro-int8-multi-lang-v1_0.tar.bz2
    tar xf kokoro-int8-multi-lang-v1_0.tar.bz2
    python tools/call_fixture.py kokoro-int8-multi-lang-v1_0 tests/fixtures/call
"""
from __future__ import annotations

import argparse
import json
import wave
from pathlib import Path

import numpy as np

RATE = 16000
GAP_S = 0.9                     # longer than the server's 500 ms end-of-speech silence
LEVEL = 0.1                     # RMS of every line
VOICES = {"local": 3, "remote-a": 1, "remote-b": 5}      # Kokoro speaker ids
LINES = [
    ("local", "Good morning. Can we start with the plan for the garden project?"),
    ("remote-a", "Yes. I checked the budget yesterday and we still have some money left."),
    ("remote-b", "That is good news. Then we can order the wooden benches this week."),
    ("local", "The delivery takes ten days, so we should decide today."),
    ("remote-b", "Fine with me. I will send the order right after this call."),
    ("remote-a", "One more point. The watering system needs a new pump before summer."),
    ("local", "I can ask the supplier for a price and bring it to the next meeting."),
    ("remote-a", "Thank you. Then we are done for today."),
]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("kokoro", type=Path)
    ap.add_argument("out", type=Path)
    a = ap.parse_args(argv)
    import sherpa_onnx

    k = a.kokoro
    tts = sherpa_onnx.OfflineTts(sherpa_onnx.OfflineTtsConfig(
        model=sherpa_onnx.OfflineTtsModelConfig(
            kokoro=sherpa_onnx.OfflineTtsKokoroModelConfig(
                model=str(k / "model.int8.onnx"), voices=str(k / "voices.bin"),
                tokens=str(k / "tokens.txt"), data_dir=str(k / "espeak-ng-data"),
                lexicon=str(k / "lexicon-us-en.txt")),
            num_threads=2)))
    channels = {"local": [np.zeros(RATE)], "remote": [np.zeros(RATE)]}
    meeting, position = [], RATE
    for voice, text in LINES:
        made = tts.generate(text, sid=VOICES[voice], speed=1.0)
        x = np.asarray(made.samples, dtype=np.float64)
        n = int(len(x) * RATE / made.sample_rate)
        x = np.interp(np.arange(n) * made.sample_rate / RATE, np.arange(len(x)), x)
        x *= LEVEL / np.sqrt(np.mean(x * x))
        channel = voice.partition("-")[0]
        gap = np.zeros(int(GAP_S * RATE))
        for name, parts in channels.items():
            parts += [x if name == channel else np.zeros(n), gap]
        meeting.append({"channel": channel, "voice": voice, "text": text,
                        "t_start": round(position / RATE, 3),
                        "t_end": round((position + n) / RATE, 3)})
        position += n + len(gap)
    a.out.mkdir(parents=True, exist_ok=True)
    for name, parts in channels.items():
        pcm = (np.clip(np.concatenate(parts), -1, 1) * 32767).astype("<i2")
        with wave.open(str(a.out / f"{name}.wav"), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes(pcm.tobytes())
    (a.out / "meeting.json").write_text(json.dumps(meeting, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 4: Make the files.** In a scratch virtual environment outside the repository, follow the four commands in the program's docstring. Check the download first: `sha256sum kokoro-int8-multi-lang-v1_0.tar.bz2` must print `986f8279096a8feeba7debbb229c9d878cb52caed46ad53279b2a0557bf121d7`. <!-- pragma: allowlist secret -->

Expected: two WAV files of about 1 MB each and `meeting.json` with eight lines. Do not commit the model or the environment.

- [ ] **Step 5: Record their origin.** Run `sha256sum tests/fixtures/call/local.wav tests/fixtures/call/remote.wav` and append one line per file to `publish/binaries-checked.txt`, in the file's own form (checksum, path, `n/a`, today's date, two spaces between):

```text
<checksum>  tests/fixtures/call/local.wav  n/a  <YYYY-MM-DD>
<checksum>  tests/fixtures/call/remote.wav  n/a  <YYYY-MM-DD>
```

and apply:

```diff
--- a/THIRD_PARTY.md
+++ b/THIRD_PARTY.md
@@ -35,3 +35,9 @@
 
 Source, licence URL, attribution and measured pauses per clip are in
 `demo/acceptance/clips/SOURCES.md`.
+
+## Synthetic call for the capture tests
+
+`tests/fixtures/call/local.wav` and `remote.wav` hold an invented call between three synthetic voices;
+no person was recorded. `tools/call_fixture.py` made them with Kokoro-82M (Apache-2.0,
+https://huggingface.co/hexgrad/Kokoro-82M) through sherpa-onnx (Apache-2.0).
```

- [ ] **Step 6: Run the test**

Run: `cd stt && python3 -m pytest -q fundusapps/stt_server/tests/test_call_channels_e2e.py`
Expected: `3 passed`

- [ ] **Step 7: Commit**

```bash
git add tools/call_fixture.py tests/fixtures/call publish/binaries-checked.txt THIRD_PARTY.md stt/fundusapps/stt_server/tests/test_call_channels_e2e.py
git commit -s -m "test(stt): a synthetic three-person call through both call channels"
```

### Task C3.2: The same call through Meet Dev

**Files:**
- Test: `tests/test_meet_dev_call_capture.py`
- Modify: `tests/meet_dev_gate.txt`, only if it exists on `main`

**Interfaces:**
- Consumes: `meeting.json` (C3.1); `final_speaker`, `feed_utterance`, `build_session_blocks` (exist).
- Produces: a level-3 test for the Meet Dev gate.

- [ ] **Step 1: Write the test** `tests/test_meet_dev_call_capture.py`

```python
# CoThinker — level-3 run: a captured call through the Meet Dev template
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""A call captured on one laptop (ADR 0022 level 3): the finals of the
synthetic call (`tests/fixtures/call`) go through the Meet Dev block host.
The microphone and the two remote voices stay three speakers in the minutes
and on the transcript block.

    python3 -m pytest -q tests/test_meet_dev_call_capture.py
"""
from __future__ import annotations

import json
import re
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "gateway"))

from gateway import block_host_wiring as bhw  # noqa: E402
from gateway.consumer import final_speaker  # noqa: E402
from gateway.raw_transcript import MinutesFile  # noqa: E402
from shared.stt import TranscriptEvent  # noqa: E402

CALL = Path(__file__).resolve().parent / "fixtures" / "call" / "meeting.json"
SPEAKER = {"local": "local", "remote-a": "remote:1", "remote-b": "remote:2"}


def _wire(line: dict, i: int) -> dict:
    """What the STT server sends for one line of a captured call."""
    return {"type": "final", "recognizer_id": line["channel"], "channel": line["channel"],
            "speaker": SPEAKER[line["voice"]], "text": line["text"], "turn_id": f"t{i}",
            "t_start": line["t_start"], "t_end": line["t_end"], "timestamp": line["t_end"],
            "backend": "whisper"}


def test_a_captured_call_keeps_its_three_speakers(tmp_path):
    protocol = tmp_path / "protokoll.md"
    protocol.write_text("# Garden\n\n## Rohtranskript\n", encoding="utf-8")
    minutes = MinutesFile(protocol, threading.RLock())
    intents: list = []
    blocks = bhw.build_session_blocks(
        session_dir=tmp_path / "session", sink=intents.append, log=lambda *a: None,
        agent_for=lambda block_id: None, template_path=bhw.template_path_for("meet-dev"))
    lines = json.loads(CALL.read_text(encoding="utf-8"))
    for i, line in enumerate(lines, start=1):
        ev = TranscriptEvent.from_wire(_wire(line, i))
        bhw.feed_utterance(minutes, blocks, ev.text, final_speaker(ev),
                           {"turn_id": ev.turn_id, "t_start": ev.t_start, "t_end": ev.t_end,
                            "at": ev.t_start})
    raw = [x for x in protocol.read_text(encoding="utf-8").partition("## Rohtranskript")[2].splitlines()
           if x.strip()]
    assert len(raw) == len(lines)
    for row, line in zip(raw, lines):
        assert SPEAKER[line["voice"]] in row and line["text"] in row
    assert {re.search(r"\*(\S+):\* ", row).group(1) for row in raw} == {"local", "remote:1", "remote:2"}
    shown = json.dumps([i.payload for i in intents if i.block == "live-transcript"])
    for speaker in ("local", "remote:1", "remote:2"):
        assert speaker in shown
```

- [ ] **Step 2: Run it**

Run: `python3 -m pytest -q tests/test_meet_dev_call_capture.py`
Expected: `1 passed`. It passes at once: the consumer already prefers `speaker`. To see that it can fail, change `"remote-b": "remote:2"` in `SPEAKER` to `"remote:1"` for one run, expect FAIL, and change it back.

- [ ] **Step 3: The Meet Dev gate.** Run `git show origin/main:tests/meet_dev_gate.txt`.
  - It prints the list: add the line `tests/test_meet_dev_call_capture.py`.
  - It fails: do not create the file. Write in the PR body: "For the maintainer: add `tests/test_meet_dev_call_capture.py` to `tests/meet_dev_gate.txt` once that file is on main."

- [ ] **Step 4: Commit**

```bash
git add tests/test_meet_dev_call_capture.py
git commit -s -m "test(meet-dev): a captured call keeps its three speakers"
```

Add `tests/meet_dev_gate.txt` to the first command if Step 3 changed it.

---

# Chain C4 — Tell remote voices apart without a cloud

**Issue title:** whisper-local: tell the voices of a call's remote channel apart
**Size:** M · **Depends on:** C2, C3
**Issue text:**

> Part of #374. With the local engine, every line of the remote channel gets a speaker number by comparing its voice with the voices heard so far in this meeting, on the CPU, with a 27 MB model (CC-BY-4.0) that is downloaded once. The voice profiles stay in memory and are never saved or sent. A CI job plays the synthetic call into the real Docker stack with real models and checks: one label per voice, `local` for the microphone, two different labels for the two remote voices.

**Test command:** `python3 -m pytest -q tests/test_deploy_stt_engine.py tests/test_compose_capture.py tests/test_capture_acceptance.py` and `cd stt && python3 -m pytest -q fundusapps/stt_server/tests/test_remote_speakers.py fundusapps/stt_server/tests/test_call_channels.py`, then the workflow run `capture-acceptance`.

### Task C4.1: The voice book

**Files:**
- Create: `stt/fundusapps/stt_server/remote_speakers.py`
- Modify: `stt/fundusapps/stt_server/args.py`, `stt/fundusapps/stt_server/backends/whisper_backend.py`
- Test: `stt/fundusapps/stt_server/tests/test_remote_speakers.py`

**Interfaces:**
- Consumes: `REMOTE`, `remote_speaker` and the `remote_label` argument of `segment_events` (C2.2).
- Produces: `VoiceBook(embed, same_voice=0.6, max_voices=8).label(audio: np.ndarray) -> str`; `load_voice_book(model: str) -> VoiceBook`; server option `--remote-speaker-model PATH` of the `whisper` engine; `WhisperBackend(..., remote_label=None)`.

- [ ] **Step 1: Write the failing test** `stt/fundusapps/stt_server/tests/test_remote_speakers.py`

```python
"""VoiceBook: which voice of the remote channel speaks. Vectors are made up;
the real model runs in the `capture` workflow (deploy/ci/capture_acceptance.py)."""
import numpy as np
import pytest

from fundusapps.stt_server.remote_speakers import VoiceBook, load_voice_book

LONG = 32000                                    # 2 s
A, B, C = np.eye(3, dtype=np.float32)


def _book(vectors, **kw):
    it = iter(vectors)
    return VoiceBook(lambda audio: next(it), **kw)


def _labels(book, *lengths):
    return [book.label(np.zeros(n, dtype=np.float32)) for n in lengths]


def test_voices_are_numbered_in_order_of_first_appearance():
    book = _book([A, B, A, C, B])
    assert _labels(book, *[LONG] * 5) == ["remote:1", "remote:2", "remote:1", "remote:3", "remote:2"]


def test_a_voice_is_recognised_although_it_never_sounds_exactly_the_same():
    book = _book([A, B, A + 0.5 * B, B + 0.5 * C])
    assert _labels(book, *[LONG] * 4) == ["remote:1", "remote:2", "remote:1", "remote:2"]


def test_a_known_voice_is_followed_as_it_changes():
    # Line 3 is too far from line 1 alone (0.32), close enough to lines 1 and 2 together (0.65).
    book = _book([A, A + B, A + 3 * B])
    assert _labels(book, *[LONG] * 3) == ["remote:1"] * 3


def test_a_short_line_joins_the_closest_voice_and_never_opens_one():
    book = _book([A, B, 0.5 * A + C, C])
    assert _labels(book, LONG, LONG, 8000, LONG) == ["remote:1", "remote:2", "remote:1", "remote:3"]


def test_a_short_first_line_has_no_number_yet():
    assert _labels(_book([A, A]), 8000, LONG) == ["remote", "remote:1"]


def test_a_breath_is_not_compared_at_all():
    book = VoiceBook(lambda audio: pytest.fail("too short to embed"))
    assert _labels(book, 1600) == ["remote"]


def test_a_silent_or_broken_embedding_is_no_voice():
    book = _book([np.zeros(3), np.full(3, np.nan), A])
    assert _labels(book, LONG, LONG, LONG) == ["remote", "remote", "remote:1"]


def test_past_the_limit_a_new_voice_joins_the_closest_one():
    book = _book([A, B, C + 0.1 * B], max_voices=2)
    assert _labels(book, LONG, LONG, LONG) == ["remote:1", "remote:2", "remote:2"]


def test_a_missing_model_refuses_with_the_command_that_fetches_it(tmp_path):
    with pytest.raises(RuntimeError, match="--profile whisper"):
        load_voice_book(str(tmp_path / "absent.onnx"))
```

- [ ] **Step 2: Run it**

Run: `cd stt && python3 -m pytest -q fundusapps/stt_server/tests/test_remote_speakers.py`
Expected: FAIL at collection, `ModuleNotFoundError: No module named 'fundusapps.stt_server.remote_speakers'`

- [ ] **Step 3: Write** `stt/fundusapps/stt_server/remote_speakers.py`

```python
"""Tell the voices of a call's remote channel apart, on this machine.

Each recognised line gets one voice embedding (sherpa-onnx, CPU), compared
with the voices heard so far in this meeting: close enough is the same
speaker, anything else opens a new number. The labels are `remote:1`,
`remote:2`, ... in order of first appearance.

An embedding is biometric data. It lives in this process's memory only: it is
never written, logged or sent, and ends with the process.
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable, List

import numpy as np

from fundusapps.stt_server.channel_speakers import REMOTE, remote_speaker

RATE = 16000
#: Cosine similarity at which a line counts as a known voice. Measured on
#: synthetic voices: same voice >= 0.73, different voices <= 0.51.
SAME_VOICE = 0.6
#: A shorter line joins the closest known voice but never opens a new one.
OPENS_A_VOICE_S = 1.0
#: Below this there is not enough voice to compare at all.
TOO_SHORT_S = 0.3
MAX_VOICES = 8


class VoiceBook:
    """The voices of one meeting. `embed` maps float32 16 kHz audio to a vector."""

    def __init__(self, embed: Callable[[np.ndarray], np.ndarray],
                 same_voice: float = SAME_VOICE, max_voices: int = MAX_VOICES):
        self._embed = embed
        self._same_voice = same_voice
        self._max_voices = max_voices
        self._voices: List[np.ndarray] = []      # sum of unit vectors per voice

    def label(self, audio: np.ndarray) -> str:
        seconds = len(audio) / RATE
        if seconds < TOO_SHORT_S:
            return REMOTE
        vector = np.asarray(self._embed(audio), dtype=np.float32)
        norm = float(np.linalg.norm(vector))
        if not np.isfinite(norm) or norm == 0.0:
            return REMOTE
        vector = vector / norm
        likeness = [float(vector @ v) / float(np.linalg.norm(v)) for v in self._voices]
        best = int(np.argmax(likeness)) if likeness else -1
        if best >= 0 and likeness[best] >= self._same_voice:
            self._voices[best] = self._voices[best] + vector
            return remote_speaker(best + 1)
        if seconds >= OPENS_A_VOICE_S and len(self._voices) < self._max_voices:
            self._voices.append(vector)
            return remote_speaker(len(self._voices))
        return remote_speaker(best + 1) if best >= 0 else REMOTE


def load_voice_book(model: str) -> VoiceBook:
    """A VoiceBook on the sherpa-onnx speaker model at `model`. Refuses a
    missing file: labels must not silently collapse into one speaker."""
    if not Path(model).is_file():
        raise RuntimeError(
            f"speaker model {model} is missing; start the stack with --profile whisper "
            "once, it downloads the model")
    import sherpa_onnx

    extractor = sherpa_onnx.SpeakerEmbeddingExtractor(
        sherpa_onnx.SpeakerEmbeddingExtractorConfig(model=str(model), num_threads=1))

    def embed(audio: np.ndarray) -> np.ndarray:
        stream = extractor.create_stream()
        stream.accept_waveform(RATE, audio)
        stream.input_finished()
        return np.asarray(extractor.compute(stream), dtype=np.float32)

    return VoiceBook(embed)
```

- [ ] **Step 4: Connect it**

```diff
--- a/stt/fundusapps/stt_server/args.py
+++ b/stt/fundusapps/stt_server/args.py
@@ -205,6 +205,10 @@
                         help='Speech PROBABILITY at or above which a 32 ms '
                              'window counts as speech. Only used with '
                              '--vad silero; /vad_threshold does not move it.')
+sp_whisper.add_argument('--remote-speaker-model', dest='remote_speaker_model', default='',
+                        help='sherpa-onnx speaker embedding model (.onnx). When set, lines of '
+                             'the remote channel are labelled remote:1, remote:2, ... by voice. '
+                             'Empty: the whole channel is one speaker, remote.')
 
 sp_ws = subparsers.add_parser('whisper-streaming', help='Streaming faster-whisper with LocalAgreement-2 partials',
                                parents=[_channel_parent])
```

```diff
--- a/stt/fundusapps/stt_server/backends/whisper_backend.py
+++ b/stt/fundusapps/stt_server/backends/whisper_backend.py
@@ -7,7 +7,7 @@
 import queue
 import wave
 from pathlib import Path
-from typing import Iterator, Optional
+from typing import Callable, Iterator, Optional
 import numpy as np
 
 
@@ -45,6 +45,7 @@
 
 from fundusapps.stt_server.events import EventBus, TranscriptionEvent
 from fundusapps.stt_server.backends.base import RecognizerBackend
+from fundusapps.stt_server.remote_speakers import load_voice_book
 from fundusapps.stt_server.whisper_segments import segment_events
 
 
@@ -67,8 +68,11 @@
         compute_type: str = "float16",
         language: str = "de",
         debug_audio_folder: Optional[Path] = None,
+        remote_label: Optional[Callable[[np.ndarray], str]] = None,
     ):
         super().__init__(event_bus)
+        # Called on the worker thread only, one chunk at a time.
+        self._remote_label = remote_label
         self._debug_folder = Path(debug_audio_folder) if debug_audio_folder else None
         if self._debug_folder is not None:
             self._debug_folder.mkdir(parents=True, exist_ok=True)
@@ -93,6 +97,7 @@
     @classmethod
     def from_args(cls, event_bus: EventBus, args) -> "WhisperBackend":
         debug_folder = Path("audio/stt_rec") if getattr(args, "debug_audio", False) else None
+        speaker_model = getattr(args, "remote_speaker_model", "")
         return cls(
             event_bus=event_bus,
             model_name=args.model,
@@ -100,6 +105,7 @@
             compute_type=args.compute_type,
             language=args.language,
             debug_audio_folder=debug_folder,
+            remote_label=load_voice_book(speaker_model).label if speaker_model else None,
         )
 
     def process_chunk(
@@ -144,7 +150,8 @@
                 )
                 segments_list = list(segments)
                 texts = [s.text.strip() for s in segments_list if (s.text or "").strip()]
-                for ev in segment_events(segments_list, audio_f32, recognizer_id, turn_id):
+                for ev in segment_events(segments_list, audio_f32, recognizer_id, turn_id,
+                                         self._remote_label):
                     self._bus.publish(ev)
                 if chunk_path is not None:
                     duration = len(audio_f32) / WHISPER_RATE
```

- [ ] **Step 5: Run the tests**

Run: `cd stt && python3 -m pytest -q fundusapps/stt_server/tests/test_remote_speakers.py fundusapps/stt_server/tests/test_call_channels.py fundusapps/stt_server/tests/test_args_config.py`
Expected: all pass

- [ ] **Step 6: Commit**

```bash
git add stt/fundusapps/stt_server
git commit -s -m "feat(stt): whisper-local numbers the remote voices of a captured call"
```

### Task C4.2: Ship the model with the stack

**Files:**
- Modify: `deploy/stt_engine.py`, `deploy/requirements-whisper.txt`, `compose.capture.yaml`, `THIRD_PARTY.md`, `.github/workflows/compose.yml`
- Test: `tests/test_deploy_stt_engine.py`, `tests/test_compose_capture.py` (append)

**Interfaces:**
- Consumes: `--remote-speaker-model` (C4.1), `capture_command` (C2.3).
- Produces: `SPEAKER_MODEL: Path`; `fetch_speaker_model(path, *, fetch, sha256)`; `prefetch(environ, *, download, capture, speaker_model, has_module)`; `python -m deploy.stt_engine --prefetch --capture`.

- [ ] **Step 1: Append the failing tests**

```diff
--- a/tests/test_deploy_stt_engine.py
+++ b/tests/test_deploy_stt_engine.py
@@ -164,3 +164,38 @@
     assert code == 2 and calls == []
     err = capsys.readouterr().err
     assert "STT_ENGINE=replay" in err and "speechmatics-eu or whisper-local" in err
+
+
+def test_only_whisper_local_needs_a_speaker_model_for_the_remote_voices():
+    _, [(argv, _, _)] = _started({"STT_ENGINE": "whisper-local"}, argv=["--capture"])
+    assert argv[argv.index("--remote-speaker-model") + 1] == str(stt_engine.SPEAKER_MODEL)
+    _, [(argv, _, _)] = _started({"STT_ENGINE": "speechmatics-eu", "SPEECHMATICS_API_KEY": SENTINEL},
+                                 argv=["--capture"])
+    assert "--remote-speaker-model" not in argv
+
+
+def test_prefetch_gets_the_speaker_model_only_for_a_captured_call():
+    got = []
+    kw = dict(download=got.append, has_module=lambda m: True,
+              speaker_model=lambda: got.append("speaker model"))
+    prefetch({"STT_ENGINE": "whisper-local", "WHISPER_MODEL": "tiny"}, **kw)
+    assert got == ["tiny"]
+    prefetch({"STT_ENGINE": "whisper-local", "WHISPER_MODEL": "tiny"}, capture=True, **kw)
+    assert got == ["tiny", "tiny", "speaker model"]
+
+
+def test_the_speaker_model_is_kept_only_with_the_right_checksum(tmp_path):
+    import hashlib
+    path, calls = tmp_path / "speaker" / "m.onnx", []
+
+    def fetch(url, to):
+        calls.append(url)
+        to.write_bytes(b"model")
+
+    good = hashlib.sha256(b"model").hexdigest()
+    with pytest.raises(EngineRefused, match="wrong checksum"):
+        stt_engine.fetch_speaker_model(path, fetch=fetch, sha256="0" * 64)
+    assert not path.exists() and list(path.parent.iterdir()) == []
+    stt_engine.fetch_speaker_model(path, fetch=fetch, sha256=good)
+    stt_engine.fetch_speaker_model(path, fetch=fetch, sha256=good)
+    assert path.read_bytes() == b"model" and len(calls) == 2
```

```diff
--- a/tests/test_compose_capture.py
+++ b/tests/test_compose_capture.py
@@ -32,3 +32,8 @@
 def test_the_overlay_reads_no_variable_and_pulls_no_image():
     assert cc.interpolations(TEXT) == {}
     assert all("image" not in s and "build" not in s for s in OVERLAY["services"].values())
+
+
+def test_the_whisper_profile_also_fetches_the_speaker_model():
+    assert OVERLAY["services"]["whisper-models"] == {
+        "command": ["python", "-m", "deploy.stt_engine", "--prefetch", "--capture"]}
```

- [ ] **Step 2: Run them**

Run: `python3 -m pytest -q tests/test_deploy_stt_engine.py tests/test_compose_capture.py`
Expected: FAIL, among others `AttributeError: module 'deploy.stt_engine' has no attribute 'fetch_speaker_model'`

- [ ] **Step 3: Apply these changes**

```diff
--- a/deploy/stt_engine.py
+++ b/deploy/stt_engine.py
@@ -19,9 +19,11 @@
 from __future__ import annotations
 
 import argparse
+import hashlib
 import importlib.util
 import os
 import sys
+import urllib.request
 from dataclasses import dataclass
 from pathlib import Path
 from typing import Callable, Mapping
@@ -40,6 +42,12 @@
 # captured on the host. They listen on every address of the container; the
 # compose file publishes them on the host's loopback only.
 CAPTURE_INPUTS = {"local": "tcp:0.0.0.0:5055", "remote": "tcp:0.0.0.0:5056"}
+# whisper-local tells the remote voices of a captured call apart with this model
+# (WeSpeaker ResNet34-LM, CC-BY-4.0, THIRD_PARTY.md), fetched once by --prefetch --capture.
+SPEAKER_MODEL = Path("/models/speaker/wespeaker_en_voxceleb_resnet34_LM.onnx")
+SPEAKER_MODEL_URL = ("https://github.com/k2-fsa/sherpa-onnx/releases/download/"
+                     "speaker-recongition-models/wespeaker_en_voxceleb_resnet34_LM.onnx")
+SPEAKER_MODEL_SHA256 = "ce2c5db3fb2c438f1d58de35577c951bc27ea0d41ef74968de4a480a1a59e39b"  # pragma: allowlist secret
 
 
 class EngineRefused(Exception):
@@ -56,6 +64,7 @@
     note: str
     needs_modules: tuple[str, ...] = ()
     captures: bool = False      # serves --capture (the engine hears real audio)
+    capture_args: tuple[str, ...] = ()
 
 
 ENGINES: dict[str, Engine] = {}
@@ -106,7 +115,8 @@
     name="whisper-local", required=STT_ENGINE_REQUIRED["whisper-local"],
     command=_whisper_command, cwd="stt",
     note="audio stays on this machine; the model is downloaded once",
-    needs_modules=STT_SERVER_MODULES + ("faster_whisper",), captures=True))
+    needs_modules=STT_SERVER_MODULES + ("faster_whisper", "sherpa_onnx"), captures=True,
+    capture_args=("--remote-speaker-model", str(SPEAKER_MODEL))))
 
 
 def select(environ: Mapping[str, str], *,
@@ -142,7 +152,7 @@
             ".env. Nothing was started and no other engine is tried.")
     at = argv.index("fundusapps.stt_server") + 1
     return [*argv[:at], "--pcm-allow-nonloopback", *argv[at:],
-            "--channels", *CAPTURE_INPUTS]
+            *engine.capture_args, "--channels", *CAPTURE_INPUTS]
 
 
 def process_env(environ: Mapping[str, str], host: str, port: int,
@@ -167,7 +177,30 @@
     download_model(model)
 
 
+def _fetch(url: str, to: Path) -> None:                    # pragma: no cover - network
+    urllib.request.urlretrieve(url, to)
+
+
+def fetch_speaker_model(path: Path = SPEAKER_MODEL, *, fetch: Callable[[str, Path], None] = _fetch,
+                        sha256: str = SPEAKER_MODEL_SHA256) -> None:
+    """Download the speaker model once; a file with another checksum is never used."""
+    def ok(p: Path) -> bool:
+        return p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest() == sha256
+
+    if ok(path):
+        return
+    path.parent.mkdir(parents=True, exist_ok=True)
+    part = path.with_suffix(".part")
+    fetch(SPEAKER_MODEL_URL, part)
+    if not ok(part):
+        part.unlink(missing_ok=True)
+        raise EngineRefused(f"the downloaded speaker model {path.name} has the wrong checksum; "
+                            "it was deleted. Nothing was started.")
+    part.replace(path)
+
+
 def prefetch(environ: Mapping[str, str], *, download: Callable[[str], None] = _download,
+             capture: bool = False, speaker_model: Callable[[], None] = fetch_speaker_model,
              has_module: Callable[[str], bool] = lambda m: importlib.util.find_spec(m) is not None,
              ) -> str:
     """The whisper profile's one-shot model download. Returns what it did."""
@@ -176,6 +209,9 @@
     select(environ, has_module=has_module)
     model = _value(environ, "WHISPER_MODEL", DEFAULT_WHISPER_MODEL)
     download(model)
+    if capture:
+        speaker_model()
+        return f"whisper model {model} and the speaker model are ready"
     return f"whisper model {model} is ready"
 
 
@@ -195,7 +231,7 @@
     environ = os.environ if environ is None else environ
     try:
         if a.prefetch:
-            print(f"stt: {prefetch(environ, download=download, has_module=has_module)}", flush=True)
+            print(f"stt: {prefetch(environ, download=download, has_module=has_module, capture=a.capture)}", flush=True)
             return 0
         engine = select(environ, has_module=has_module)
         command = engine.command(environ, a.host, a.port)
```

```diff
--- a/deploy/requirements-whisper.txt
+++ b/deploy/requirements-whisper.txt
@@ -1,2 +1,4 @@
 # STT_ENGINE=whisper-local: the stt image's local Whisper (CPU, int8).
 faster-whisper==1.2.1
+# compose.capture.yaml: tells the remote voices of a captured call apart (CPU).
+sherpa-onnx==2.0.4
```

```diff
--- a/compose.capture.yaml
+++ b/compose.capture.yaml
@@ -12,3 +12,7 @@
     ports:
       - "127.0.0.1:5055:5055"
       - "127.0.0.1:5056:5056"
+
+  # With --profile whisper: also fetch the model that tells remote voices apart.
+  whisper-models:
+    command: ["python", "-m", "deploy.stt_engine", "--prefetch", "--capture"]
```

```diff
--- a/THIRD_PARTY.md
+++ b/THIRD_PARTY.md
@@ -27,6 +27,12 @@
 Each licence file above travels with its material and is the
 authoritative text; this table is an index, not a copy.
 
+## Models downloaded at run time (not in this repository)
+
+| File | What | Licence | Upstream |
+|---|---|---|---|
+| `wespeaker_en_voxceleb_resnet34_LM.onnx` | speaker embedding, fetched by `deploy/stt_engine.py --prefetch --capture` | CC-BY-4.0 (follows the VoxCeleb data set), WeSpeaker project | https://github.com/wenet-e2e/wespeaker |
+
 ## Speech clips for the acceptance run
 
 | Path | What | Licence | Upstream |
```

```diff
--- a/.github/workflows/compose.yml
+++ b/.github/workflows/compose.yml
@@ -117,7 +117,7 @@
       - name: the STT server packages import
         run: |
           docker run --rm cothinker-stt:speechmatics-eu python -c "import flask, numpy, samplerate, vosk, websockets"
-          docker run --rm cothinker-stt:whisper-local python -c "import faster_whisper"
+          docker run --rm cothinker-stt:whisper-local python -c "import faster_whisper, sherpa_onnx"
       - name: the engines are configured with their variables
         env:
           CI_DUMMY_KEY: ci-dummy  # pragma: allowlist secret
```

- [ ] **Step 4: Run the tests**

Run: `python3 -m pytest -q tests/test_deploy_stt_engine.py tests/test_compose_capture.py tests/test_compose_file.py tests/test_deploy_ci.py`
Expected: all pass

- [ ] **Step 5: Commit**

```bash
git add deploy/stt_engine.py deploy/requirements-whisper.txt compose.capture.yaml THIRD_PARTY.md .github/workflows/compose.yml tests/test_deploy_stt_engine.py tests/test_compose_capture.py
git commit -s -m "feat(deploy): fetch the speaker model once, with a checksum"
```

### Task C4.3: The whole Linux path with real models

**Files:**
- Create: `deploy/ci/capture_acceptance.py`, `.github/workflows/capture-acceptance.yml`
- Test: `tests/test_capture_acceptance.py`

**Interfaces:**
- Consumes: the fixture (C3.1), the stack in capture mode (C2.3, C4.2).
- Produces: `label_table(finals, meeting) -> list[tuple[str, str]]`, `problems(table) -> list[str]`; workflow `capture-acceptance`.

- [ ] **Step 1: Write the failing test** `tests/test_capture_acceptance.py`

```python
"""The judge of the capture acceptance run fails on every way it can go wrong."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from deploy.ci.capture_acceptance import label_table, main, problems

MEETING = json.loads((Path(__file__).parent / "fixtures" / "call" / "meeting.json").read_text())
GOOD = {"local": "local", "remote-a": "remote:1", "remote-b": "remote:2"}


def _finals(labels=GOOD):
    return [{"channel": m["channel"], "speaker": labels[m["voice"]], "text": m["text"],
             "t_start": m["t_start"], "t_end": m["t_end"]} for m in MEETING]


def test_the_fixture_has_a_local_and_two_remote_voices_that_each_speak_twice():
    voices = [m["voice"] for m in MEETING]
    assert set(voices) == set(GOOD) and min(voices.count(v) for v in GOOD) >= 2


def test_one_label_per_voice_passes(tmp_path, capsys):
    path = tmp_path / "finals.jsonl"
    path.write_text("\n".join(json.dumps(f) for f in _finals()))
    fixture = Path(__file__).parent / "fixtures" / "call" / "meeting.json"
    assert main(["check", str(path), str(fixture)]) == 0
    assert "PASS 8 lines, 3 speakers" in capsys.readouterr().out


@pytest.mark.parametrize("labels, why", [
    ({**GOOD, "remote-b": "remote:1"}, "not told apart"),
    ({**GOOD, "remote-a": "remote", "remote-b": "remote"}, "not told apart"),
    ({**GOOD, "local": "S1"}, "not `local`"),
])
def test_wrong_labels_fail(labels, why):
    assert any(why in p for p in problems(label_table(_finals(labels), MEETING)))


def test_a_voice_that_changes_its_label_fails():
    finals = _finals()
    finals[-1]["speaker"] = "remote:3"
    assert any("remote-a has the labels" in p for p in problems(label_table(finals, MEETING)))


def test_a_missing_or_garbled_line_fails():
    assert problems(label_table(_finals()[1:], MEETING))
    garbled = _finals()
    garbled[2]["text"] = "something else entirely"
    assert problems(label_table(garbled, MEETING))
```

- [ ] **Step 2: Run it**

Run: `python3 -m pytest -q tests/test_capture_acceptance.py`
Expected: FAIL at collection, `ModuleNotFoundError: No module named 'deploy.ci.capture_acceptance'`

- [ ] **Step 3: Write** `deploy/ci/capture_acceptance.py`

```python
"""The synthetic call through a running STT server with a real engine: do the
lines carry `local` and one stable label per remote voice?

    python deploy/ci/capture_acceptance.py listen --seconds 90 > finals.jsonl
    python deploy/ci/capture_acceptance.py check finals.jsonl tests/fixtures/call/meeting.json

`listen` runs where the STT API is reachable (inside the stt container: its
port is not published) and prints every `final` as one JSON line until
`--idle` seconds pass without a new one. `check` compares them with the
fixture's plan. Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request
from collections import Counter

MIN_WORDS_HIT = 0.5


def listen(url: str, seconds: float, idle: float) -> int:
    end, last = time.monotonic() + seconds, None
    with urllib.request.urlopen(f"{url.rstrip('/')}/events", timeout=seconds) as r:
        print("listening", file=sys.stderr, flush=True)
        for raw in r:                            # keepalive comments arrive too
            now = time.monotonic()
            if raw.startswith(b"data:"):
                event = json.loads(raw[5:])
                if event.get("type") == "final":
                    print(json.dumps(event), flush=True)
                    last = now
            if now > end or (last is not None and now - last > idle):
                return 0
    return 0


def _words(text: str) -> set[str]:
    return {w.strip(".,!?").lower() for w in text.split()}


def label_table(finals: list[dict], meeting: list[dict]) -> list[tuple[str, str]]:
    """(voice, label) per line of the plan: the finals of that channel that
    overlap the line in time vote with their length of text."""
    out = []
    for line in meeting:
        votes: Counter = Counter()
        heard: set[str] = set()
        for f in finals:
            if f.get("channel") != line["channel"] or f.get("t_start") is None:
                continue
            if min(f["t_end"], line["t_end"]) - max(f["t_start"], line["t_start"]) > 0.3:
                votes[f["speaker"]] += len(f["text"])
                heard |= _words(f["text"])
        want = _words(line["text"])
        hit = len(want & heard) / len(want)
        out.append((line["voice"], votes.most_common(1)[0][0] if votes and hit >= MIN_WORDS_HIT
                    else "(missing)"))
    return out


def problems(table: list[tuple[str, str]]) -> list[str]:
    labels: dict[str, set[str]] = {}
    for voice, label in table:
        labels.setdefault(voice, set()).add(label)
    out = [f"{v} has the labels {sorted(ls)}" for v, ls in labels.items() if len(ls) != 1]
    if labels.get("local") != {"local"}:
        out.append("the microphone channel is not `local`")
    remote = [label for voice, ls in labels.items() if voice != "local" for label in ls]
    if len(set(remote)) != len(remote) or not all(x.startswith("remote:") for x in remote):
        out.append(f"the remote voices are not told apart: {sorted(remote)}")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    li = sub.add_parser("listen")
    li.add_argument("--stt", default="http://127.0.0.1:5051")
    li.add_argument("--seconds", type=float, default=90.0)
    li.add_argument("--idle", type=float, default=20.0)
    ch = sub.add_parser("check")
    ch.add_argument("finals")
    ch.add_argument("meeting")
    a = ap.parse_args(argv)
    if a.cmd == "listen":
        return listen(a.stt, a.seconds, a.idle)
    with open(a.finals, encoding="utf-8") as f:
        finals = [json.loads(x) for x in f if x.strip()]
    with open(a.meeting, encoding="utf-8") as f:
        table = label_table(finals, json.load(f))
    for voice, label in table:
        print(f"{voice:10} -> {label}")
    bad = problems(table)
    for b in bad:
        print(f"FAIL {b}")
    print("FAIL" if bad else f"PASS {len(table)} lines, {len({x for _, x in table})} speakers")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Run the test**

Run: `python3 -m pytest -q tests/test_capture_acceptance.py`
Expected: all pass

- [ ] **Step 5: Write** `.github/workflows/capture-acceptance.yml`

```yaml
name: capture-acceptance
# The synthetic call into the real stack: published ports, whisper-local and
# the speaker model, no stand-in (deploy/ci/capture_acceptance.py).
on:
  workflow_dispatch:
  pull_request:
    branches: [main]
    paths:
      - .github/workflows/capture-acceptance.yml
      - compose.yaml
      - compose.capture.yaml
      - deploy/Dockerfile
      - deploy/requirements-whisper.txt
      - deploy/stt_engine.py
      - deploy/ci/capture_acceptance.py
      - stt/fundusapps/stt_server/**
      - tests/fixtures/call/**

permissions:
  contents: read

env:
  COMPOSE_FILE: compose.yaml:compose.capture.yaml
  STT_ENGINE: whisper-local
  WHISPER_MODEL: tiny

jobs:
  call:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    steps:
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683 # v4.2.2
      - name: the demo engine refuses a captured call
        run: |
          STT_ENGINE=replay docker compose build stt
          set +e
          STT_ENGINE=replay docker compose run --rm --no-deps stt python -m deploy.stt_engine --capture
          test $? -eq 2
      - name: start the stt service in capture mode
        run: docker compose --profile whisper up -d --wait stt
      - name: the inputs are published on loopback only
        run: |
          docker compose port stt 5055 | grep -qx '127.0.0.1:5055'
          docker compose port stt 5056 | grep -qx '127.0.0.1:5056'
      - name: play the call into both inputs
        working-directory: stt
        run: |
          docker compose -f ../compose.yaml -f ../compose.capture.yaml exec -T stt \
            python deploy/ci/capture_acceptance.py listen --seconds 180 --idle 40 > ../finals.jsonl &
          listener=$!
          sleep 3
          python3 -m fundusapps.bbb_tap.feed_wav ../tests/fixtures/call/local.wav --pcm tcp:127.0.0.1:5055 --lead-silence 0 &
          python3 -m fundusapps.bbb_tap.feed_wav ../tests/fixtures/call/remote.wav --pcm tcp:127.0.0.1:5056 --lead-silence 0
          wait "$listener"
      - name: one label per voice
        run: python3 deploy/ci/capture_acceptance.py check finals.jsonl tests/fixtures/call/meeting.json
      - name: logs
        if: always()
        run: docker compose logs --no-color stt whisper-models
      - run: docker compose --profile whisper down -v
        if: always()
```

- [ ] **Step 6: Commit**

```bash
git add deploy/ci/capture_acceptance.py tests/test_capture_acceptance.py .github/workflows/capture-acceptance.yml
git commit -s -m "ci: the synthetic call through the real stack with local models"
```

- [ ] **Step 7 [push lane]: Push and wait for the workflow**

Run: `gh run watch <run id of capture-acceptance> --exit-status`
Expected: the step "one label per voice" ends with `PASS 8 lines, 3 speakers`. The scratch run without Docker gave exactly this.

If a voice has two labels or two voices share one: download the log, put the label table into the PR, and do not change `SAME_VOICE` to make this one file pass without saying so in the PR.

---

# Chain C5 — The capture program for macOS and Windows

**Issue title:** Capture program: microphone and call sound on macOS and Windows
**Size:** L · **Depends on:** C1 (its result), C4
**Issue text:**

> Part of #374. A small Python program that runs in a terminal on the user's computer. It records the microphone and everything the computer plays, separately and on one clock, and sends both to the running stack. `check` tests both and names the setting to change when one is silent; `run` captures until Ctrl-C. It follows a change of headset, and it silences the microphone while it only hears the call from the loudspeaker. Nothing to install in the system, no driver, no signed app. CI runs the real program on hosted macOS and Windows and checks that it records what the system plays.

**Test command:** `cd stt && python3 -m pytest -q fundusapps/call_capture/tests` and `python3 -m pytest -q tests/test_call_capture_check.py`, then the workflow run `call-capture`.

Read C1's result on its sub-issue first. If it says "stop before C5", do not start.

### Task C5.1: Clock and echo gate

**Files:**
- Create: `stt/fundusapps/call_capture/__init__.py`, `requirements.txt`, `timeline.py`, `echo_gate.py`, `bridge.py`, `mac_tap.py`, `devices.py`, `__main__.py` (all under `stt/fundusapps/call_capture/`)
- Create: `stt/fundusapps/call_capture/tests/__init__.py` (empty)
- Modify: `stt/pytest.ini`
- Test: `stt/fundusapps/call_capture/tests/test_call_capture.py`

**Interfaces:**
- Consumes: `PcmSink(device).send(bytes) -> bool` and `.close()` (`fundusapps/bbb_tap/pcm.py`, exists); the WAV files of C3.1.
- Produces:
  - `timeline`: `RATE = 16000`, `BLOCK = 2048`, `Frame(t, local, remote)`, `Timeline().push(name, samples)`, `.frame() -> Frame`, `.stats(name)`, `to_pcm(data) -> np.ndarray`
  - `echo_gate.EchoGate(threshold=0.4)(local, remote) -> np.ndarray`
  - `bridge.Source(name, device, open, timeline)`, `bridge.Bridge(sources, sinks, timeline, gate)`, `.step()`, `.run(stop)`
  - `devices.microphone()`, `devices.call_sound()`, each `-> (device name function, open function)`; `devices.check_platform()`
  - `mac_tap.SystemTap` (context manager -> Core Audio device id), `mac_tap.check_version(version)`
  - `python -m fundusapps.call_capture check|run [--no-echo-gate]`

The test file covers the whole program, so this task's files are written in order and the tests turn green part by part.

- [ ] **Step 1: Write the failing test** `stt/fundusapps/call_capture/tests/test_call_capture.py`, and an empty `tests/__init__.py`

```python
"""The capture bridge without a sound card: clock, echo gate, device changes.

The operating system's side (devices.py, mac_tap.py) runs in the
`call-capture` workflow on macOS and Windows.
"""
import contextlib
import threading
import time
import wave
from pathlib import Path

import numpy as np
import pytest

from fundusapps.call_capture import __main__ as cli
from fundusapps.call_capture import bridge as bridge_mod
from fundusapps.call_capture.bridge import Bridge, Source
from fundusapps.call_capture.devices import check_platform
from fundusapps.call_capture.echo_gate import EchoGate
from fundusapps.call_capture.mac_tap import check_version
from fundusapps.call_capture.timeline import BLOCK, RATE, Timeline, to_pcm

CALL = Path(__file__).resolve().parents[4] / "tests" / "fixtures" / "call"


def _ones(blocks, value=1):
    return np.full(int(blocks * BLOCK), value, dtype=np.int16)


# ------------------------------------------------------------------ timeline
def test_both_channels_always_have_the_same_length():
    tl = Timeline()
    tl.push("local", _ones(3))
    frames = [tl.frame() for _ in range(4)]
    assert all(len(f.local) == len(f.remote) == BLOCK for f in frames)
    assert [f.local.any() for f in frames] == [True, True, True, False]
    assert not any(f.remote.any() for f in frames)
    assert [round(f.t, 3) for f in frames] == [0.0, 0.128, 0.256, 0.384]


def test_a_channel_that_ran_dry_collects_a_reserve_before_it_plays_again():
    tl = Timeline()
    tl.push("local", _ones(2))
    [tl.frame() for _ in range(3)]
    tl.push("local", _ones(1))
    assert not tl.frame().local.any()
    tl.push("local", _ones(1))
    assert tl.frame().local.all()


def test_a_device_clock_that_runs_fast_cannot_pile_up_delay():
    tl = Timeline()
    tl.push("remote", _ones(2))
    for _ in range(5000):                       # 0.2 % fast, about 11 minutes
        tl.push("remote", _ones(1.002))
        tl.frame()
    filled, dropped = tl.stats("remote")
    assert filled == 0 and dropped > 0
    assert len(tl._channels["remote"].samples) <= bridge_mod.BLOCK * 5


def test_recorder_frames_become_mono_int16():
    assert to_pcm(np.array([[1.0, 0.0], [-2.0, -2.0]])).tolist() == [16383, -32767]
    assert len(to_pcm(None)) == 0


# ----------------------------------------------------------------- echo gate
def _wav(name):
    with wave.open(str(CALL / f"{name}.wav")) as w:
        return np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float) / 32768


def _room(x):
    """The call from a loudspeaker: 40 ms late, with 0.4 s of reverberation."""
    rng = np.random.default_rng(1)
    n = int(0.3 * RATE)
    tail = rng.normal(size=n) * np.exp(-6.9 * np.arange(n) / (0.4 * RATE))
    tail[0] = 6
    ir = np.concatenate([np.zeros(int(0.04 * RATE)), tail])
    ir /= np.sqrt((ir ** 2).sum())
    size = 1 << 20
    return np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(ir, size), size)[:len(x)]


def _gated(mic, call):
    """(blocks of microphone speech, of them silenced)"""
    gate, loud, silenced = EchoGate(), 0, 0
    for i in range(0, len(mic) - BLOCK, BLOCK):
        m, c = to_pcm(mic[i:i + BLOCK]), to_pcm(call[i:i + BLOCK])
        out = gate(m, c)
        assert len(out) == BLOCK
        if np.sqrt(np.mean((m / 32768.0) ** 2)) > 0.005:
            loud += 1
            silenced += not out.any()
    return loud, silenced


@pytest.mark.parametrize("loudness", [0.1, 0.3, 0.8])
def test_the_call_from_the_loudspeaker_is_silenced_in_the_microphone(loudness):
    call = _wav("remote")
    loud, silenced = _gated(loudness * _room(call), call)
    assert loud > 50 and silenced / loud > 0.85


@pytest.mark.parametrize("loudness", [1.0, 0.2])
def test_a_person_is_never_silenced_however_quiet_the_microphone(loudness):
    loud, silenced = _gated(loudness * _wav("local"), _wav("remote"))
    assert loud > 20 and silenced == 0


def test_a_person_speaking_over_the_call_with_a_headset_is_kept():
    call = _wav("remote")
    mic = np.roll(_wav("local"), 4 * RATE)      # now talks while the call talks
    loud, silenced = _gated(0.2 * mic, call)
    assert loud > 20 and silenced / loud < 0.1


def test_a_hum_on_a_quiet_call_does_not_silence_the_person():
    speech = 0.05 * _wav("local")
    hum = np.sqrt(2) * np.sin(2 * np.pi * 50 * np.arange(len(speech)) / RATE)     # RMS 1
    mic = speech + 0.01 * hum
    assert _gated(mic, 0.02 * hum)[1] > 0       # the same hum, loud: taken for an echo
    loud, silenced = _gated(mic, 0.002 * hum)   # nobody speaks on the call
    assert loud > 20 and silenced == 0


# -------------------------------------------------------------------- bridge
class FakeRecorder:
    def __init__(self, value=0.5, error=None, block=None):
        self.value, self.error, self.block = value, error, block

    def record(self, frames):
        if self.block is not None:
            self.block.wait()
        if self.error:
            raise self.error
        time.sleep(0.002)
        return np.full((frames, 2), self.value)


class FakeSink:
    def __init__(self, ok=True):
        self.ok, self.data, self.closed = ok, [], False

    def send(self, pcm):
        self.data.append(pcm)
        return self.ok

    def close(self):
        self.closed = True


def _wait(cond, timeout=5.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.005)
    return False


def _source(recorders, device=lambda: "a", tl=None, **kw):
    it = iter(recorders)

    @contextlib.contextmanager
    def open_():
        yield next(it)

    return Source("local", device, open_, tl or Timeline(), **kw)


def test_a_new_default_device_is_opened_without_a_restart(monkeypatch):
    monkeypatch.setattr(bridge_mod, "CHECK_DEVICE_S", 0.01)
    current = ["built-in"]
    s = _source([FakeRecorder(), FakeRecorder()], device=lambda: current[0])
    s.start()
    assert _wait(lambda: s.opened == 1)
    current[0] = "headset"
    assert _wait(lambda: s.opened == 2)
    s.stop()


def test_a_driver_error_is_retried(monkeypatch):
    monkeypatch.setattr(bridge_mod, "RETRY_S", 0.01)
    s = _source([FakeRecorder(error=RuntimeError("device lost")), FakeRecorder()])
    s.start()
    assert _wait(lambda: s.opened == 2 and s.peak > 0)
    s.stop()


def test_a_recorder_that_blocks_for_ever_is_replaced():
    now = [0.0]
    never = threading.Event()
    s = _source([FakeRecorder(block=never), FakeRecorder()], clock=lambda: now[0])
    s.start()
    assert _wait(lambda: s.opened == 1)
    assert s.restart_if_stalled() is False
    now[0] = 6.0
    assert s.restart_if_stalled() is True
    assert _wait(lambda: s.opened == 2 and s.peak > 0)
    s.stop()
    never.set()


def _bridge(gate=None, clock=time.monotonic, **sinks):
    tl = Timeline()
    sources = {n: Source(n, lambda: "a", lambda: None, tl, clock=clock) for n in ("local", "remote")}
    sinks = {"local": FakeSink(), "remote": FakeSink(), **sinks}
    return Bridge(sources, sinks, tl, gate=gate, clock=clock), tl, sinks


def test_each_channel_goes_to_its_own_sink_and_the_gate_sees_both():
    seen = []

    def gate(local, remote):
        seen.append((int(local[0]), int(remote[0])))
        return np.zeros_like(local)

    b, tl, sinks = _bridge(gate=gate)
    tl.push("local", _ones(2, 7))
    tl.push("remote", _ones(2, 9))
    b.step()
    assert seen == [(7, 9)]
    assert sinks["local"].data == [b"\x00\x00" * BLOCK]
    assert sinks["remote"].data == [b"\x09\x00" * BLOCK]


def test_a_stack_that_is_not_there_is_reported_once(caplog):
    caplog.set_level("INFO")
    b, _, _ = _bridge(remote=FakeSink(ok=False))
    for _ in range(3):
        b.step()
    assert [r.getMessage() for r in caplog.records] == [
        "remote: the stack is not reachable, trying again"]


def test_a_channel_with_only_silence_points_to_the_check(caplog):
    now = [0.0]
    b, _, _ = _bridge(clock=lambda: now[0])
    b.step()
    for s in b.sources.values():
        s.last_audio = 60.0
    b.sources["local"].peak = 5
    now[0] = 60.0
    b.step()
    messages = [r.getMessage() for r in caplog.records]
    assert len(messages) == 1 and messages[0].startswith("remote: only silence")
    assert "call_capture check" in messages[0]


def test_the_loop_runs_in_real_time_and_closes_its_sinks():
    stop = threading.Event()
    tl = Timeline()
    sources = {n: _source([FakeRecorder()], tl=tl) for n in ("local", "remote")}
    sinks = {"local": FakeSink(), "remote": FakeSink()}
    t = threading.Thread(target=Bridge(sources, sinks, tl).run, args=(stop,))
    t0 = time.monotonic()
    t.start()
    assert _wait(lambda: len(sinks["remote"].data) >= 5)
    assert time.monotonic() - t0 > 0.45         # five blocks of 128 ms, the first at once
    stop.set()
    t.join(5)
    assert sinks["local"].closed and sinks["remote"].closed


# ------------------------------------------------------- platform and check
def test_unsupported_systems_are_refused_in_plain_words():
    check_platform("darwin", "arm64")
    check_platform("win32", "AMD64")
    with pytest.raises(RuntimeError, match="macOS and Windows only"):
        check_platform("linux", "x86_64")
    with pytest.raises(RuntimeError, match="x64"):
        check_platform("win32", "ARM64")
    check_version("14.2")
    check_version("26.1.1")
    with pytest.raises(RuntimeError, match="14.2 or later"):
        check_version("14.1")


def test_the_check_names_the_setting_when_a_channel_is_silent(capsys):
    assert cli.report({"local": 0.02, "remote": 0.0}, "darwin") == 1
    out = capsys.readouterr().out
    assert "OK   microphone" in out and "FAIL call sound" in out
    assert "System Audio Recording" in out
    assert cli.report({"local": 0.02, "remote": 0.03}, "win32") == 0


def test_the_check_survives_a_failing_device():
    @contextlib.contextmanager
    def good():
        yield FakeRecorder()

    def broken():
        raise RuntimeError("no device")

    levels = cli.measure({"local": good, "remote": broken}, seconds=0.3)
    assert levels["local"] == pytest.approx(0.5, abs=0.01)
    assert levels["remote"] == "RuntimeError: no device"
```

- [ ] **Step 2: Add the test folder** to `stt/pytest.ini`

```diff
--- a/stt/pytest.ini
+++ b/stt/pytest.ini
@@ -6,6 +6,7 @@
     fundusapps/stt_server/tests
     fundusapps/common/tests
     fundusapps/bbb_tap/tests
+    fundusapps/call_capture/tests
 python_files = test_*.py
 python_classes = Test*
 python_functions = test_*
```

- [ ] **Step 3: Run it**

Run: `cd stt && python3 -m pytest -q fundusapps/call_capture/tests`
Expected: FAIL at collection, `ImportError: cannot import name '__main__' from 'fundusapps.call_capture'`

- [ ] **Step 4: Write** `stt/fundusapps/call_capture/__init__.py`

```python
"""Capture any online call on macOS or Windows: microphone and call sound as
two separate channels. Runs on the computer, not in the container."""
```

- [ ] **Step 5: Write** `stt/fundusapps/call_capture/timeline.py`

```python
"""Two sound cards, one clock.

The microphone and the call's sound come from two devices whose clocks drift
apart. `Timeline` cuts both into blocks of equal length on this computer's
monotonic clock: a channel that is late is filled with silence, a channel that
runs ahead loses its oldest surplus. Both outputs therefore always have the
same length, and a block's number is its time.
"""
from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Optional

import numpy as np

RATE = 16000
BLOCK = 2048                        # 128 ms, what the STT input's other feeders send
CHANNELS = ("local", "remote")
START_BLOCKS = 2                    # audio kept in hand against jitter
MAX_BLOCKS = 5                      # more than this is drift: back to START_BLOCKS


@dataclass(frozen=True)
class Frame:
    """What the bridge hands on: both channels for the same 128 ms."""
    t: float                        # seconds since the start
    local: np.ndarray               # int16, BLOCK samples
    remote: np.ndarray


class _Channel:
    def __init__(self) -> None:
        self.samples = np.zeros(0, dtype=np.int16)
        self.flowing = False
        self.filled = 0             # blocks of silence put in
        self.dropped = 0            # samples thrown away


class Timeline:
    def __init__(self) -> None:
        self._channels = {name: _Channel() for name in CHANNELS}
        self._lock = threading.Lock()
        self._frames = 0

    def push(self, name: str, samples: np.ndarray) -> None:
        """Any number of int16 samples, from the channel's own thread."""
        with self._lock:
            c = self._channels[name]
            c.samples = np.concatenate([c.samples, samples])
            if len(c.samples) > MAX_BLOCKS * BLOCK:
                keep = START_BLOCKS * BLOCK
                c.dropped += len(c.samples) - keep
                c.samples = c.samples[-keep:]

    def _take(self, c: _Channel) -> np.ndarray:
        if not c.flowing and len(c.samples) >= START_BLOCKS * BLOCK:
            c.flowing = True
        if c.flowing and len(c.samples) >= BLOCK:
            out, c.samples = c.samples[:BLOCK], c.samples[BLOCK:]
            return out
        c.flowing = False           # ran dry: collect START_BLOCKS again first
        c.filled += 1
        return np.zeros(BLOCK, dtype=np.int16)

    def frame(self) -> Frame:
        """The next 128 ms of both channels. Call once per block of real time."""
        with self._lock:
            t = self._frames * BLOCK / RATE
            self._frames += 1
            return Frame(t, *(self._take(self._channels[n]) for n in CHANNELS))

    def stats(self, name: str) -> tuple[int, int]:
        """(blocks of silence put in, samples thrown away)"""
        with self._lock:
            c = self._channels[name]
            return c.filled, c.dropped


def to_pcm(data: Optional[np.ndarray]) -> np.ndarray:
    """A recorder's float frames x channels -> mono int16."""
    if data is None or len(data) == 0:
        return np.zeros(0, dtype=np.int16)
    mono = data if data.ndim == 1 else data.mean(axis=1)
    return (np.clip(mono, -1.0, 1.0) * 32767).astype(np.int16)
```

- [ ] **Step 6: Write** `stt/fundusapps/call_capture/echo_gate.py`

```python
"""Without a headset the microphone also hears the call from the loudspeakers,
and every remote line would appear a second time as `local`. The gate silences
the microphone while what it hears is the call's own sound, delayed.

It compares waveforms, not loudness: an echo correlates with the remote
channel at some delay, a person speaking does not, however quiet the
microphone is. Silenced blocks become zeros, so both channels keep the same
length.
"""
from __future__ import annotations

import numpy as np

from fundusapps.call_capture.timeline import BLOCK, RATE

WINDOW = 4 * BLOCK                  # 0.5 s of microphone
MAX_DELAY = int(0.3 * RATE)         # loudspeaker, room and driver buffers
#: Correlation above which the microphone hears the call (0..1). Simulated
#: room: 0.4 silenced 93..100 % of the echo and no speech of a lone speaker.
ECHO = 0.4
REMOTE_ACTIVE_RMS = 0.003
_FFT = 1 << 15
assert _FFT >= 2 * WINDOW + MAX_DELAY


class EchoGate:
    def __init__(self, threshold: float = ECHO):
        self.threshold = threshold
        self._mic = np.zeros(WINDOW)
        self._call = np.zeros(WINDOW + MAX_DELAY)
        self.silenced_blocks = 0

    def likeness(self) -> float:
        """Largest normalised correlation of the microphone window with the
        call at any delay up to MAX_DELAY."""
        mic, call = self._mic, self._call
        cross = np.fft.irfft(np.fft.rfft(call, _FFT) * np.conj(np.fft.rfft(mic, _FFT)),
                             _FFT)[:MAX_DELAY + 1]
        energy = np.concatenate([[0.0], np.cumsum(call * call)])
        call_energy = energy[WINDOW:] - energy[:MAX_DELAY + 1]
        scale = np.sqrt(np.maximum(call_energy, 0.0) * (mic @ mic) + 1e-9)
        return float(np.max(np.abs(cross) / scale))

    def __call__(self, local: np.ndarray, remote: np.ndarray) -> np.ndarray:
        """One BLOCK of each channel (int16); the local block, or zeros."""
        self._mic = np.concatenate([self._mic[len(local):], local / 32768.0])
        self._call = np.concatenate([self._call[len(remote):], remote / 32768.0])
        if np.sqrt(np.mean(self._call * self._call)) < REMOTE_ACTIVE_RMS:
            return local
        if self.likeness() <= self.threshold:
            return local
        self.silenced_blocks += 1
        return np.zeros_like(local)
```

- [ ] **Step 7: Write** `stt/fundusapps/call_capture/bridge.py`

```python
"""The capture loop: two recorders -> one timeline -> echo gate -> two sinks."""
from __future__ import annotations

import logging
import threading
import time
from typing import Callable, ContextManager, Dict, Optional

import numpy as np

from fundusapps.call_capture.timeline import BLOCK, CHANNELS, RATE, Timeline, to_pcm

#: A device that delivers nothing for this long is opened again. A recorder
#: can block forever when its device disappears, so its thread is abandoned.
STALLED_S = 5.0
CHECK_DEVICE_S = 1.0
RETRY_S = 1.0
SILENT_WARNING_S = 60.0


class Source:
    """One channel's recorder on its own thread.

    `device()` names the device that should be open now; when the name
    changes (headset plugged in), the recorder is opened again. `open()`
    gives a context manager with `record(frames) -> float array`.
    """

    def __init__(self, name: str, device: Callable[[], object],
                 open: Callable[[], ContextManager], timeline: Timeline,
                 clock: Callable[[], float] = time.monotonic):
        self.name, self.device, self.open = name, device, open
        self.timeline, self.clock = timeline, clock
        self.last_audio = clock()
        self.peak = 0
        self.opened = 0
        self._turn = 0                          # a thread with an old number stops

    def start(self) -> None:
        self._turn += 1
        self.last_audio = self.clock()
        threading.Thread(target=self._run, args=(self._turn,), daemon=True,
                         name=f"capture-{self.name}-{self._turn}").start()

    def stop(self) -> None:
        self._turn += 1

    def restart_if_stalled(self) -> bool:
        if self.clock() - self.last_audio < STALLED_S:
            return False
        logging.warning("%s: no audio for %.0f s, opening the device again", self.name, STALLED_S)
        self.start()
        return True

    def _run(self, turn: int) -> None:
        while turn == self._turn:
            try:
                device = self.device()
                with self.open() as recorder:
                    self.opened += 1
                    logging.info("%s: recording", self.name)
                    checked = self.clock()
                    while turn == self._turn:
                        pcm = to_pcm(recorder.record(BLOCK))
                        if turn != self._turn:
                            return
                        self.last_audio = self.clock()
                        self.peak = max(self.peak, int(np.abs(pcm.astype(np.int32)).max(initial=0)))
                        self.timeline.push(self.name, pcm)
                        if self.last_audio - checked >= CHECK_DEVICE_S:
                            checked = self.last_audio
                            if self.device() != device:
                                logging.info("%s: the default device changed", self.name)
                                break
            except Exception as e:  # noqa: BLE001 -- any driver error: say so and try again
                logging.warning("%s: %s: %s", self.name, type(e).__name__, e)
                time.sleep(RETRY_S)


class Bridge:
    def __init__(self, sources: Dict[str, Source], sinks: Dict[str, object], timeline: Timeline,
                 gate: Optional[Callable[[np.ndarray, np.ndarray], np.ndarray]] = None,
                 clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep):
        self.sources, self.sinks, self.timeline, self.gate = sources, sinks, timeline, gate
        self.clock, self.sleep = clock, sleep
        self._silent_since = {n: clock() for n in CHANNELS}
        self._connected = {n: True for n in CHANNELS}

    def step(self) -> None:
        """Hand on one frame and look after the devices."""
        frame = self.timeline.frame()
        local = self.gate(frame.local, frame.remote) if self.gate else frame.local
        for name, pcm in (("local", local), ("remote", frame.remote)):
            sent = self.sinks[name].send(pcm.astype("<i2").tobytes())
            if sent != self._connected[name]:
                self._connected[name] = sent
                logging.info("%s: %s", name, "connected to the stack" if sent
                             else "the stack is not reachable, trying again")
        for name, source in self.sources.items():
            source.restart_if_stalled()
            self._warn_when_silent(name, source)

    def _warn_when_silent(self, name: str, source: Source) -> None:
        now = self.clock()
        if source.peak > 0:
            source.peak, self._silent_since[name] = 0, now
        elif now - self._silent_since[name] >= SILENT_WARNING_S:
            self._silent_since[name] = now
            logging.warning("%s: only silence for %.0f s. If somebody was speaking, run "
                            "`python -m fundusapps.call_capture check`.", name, SILENT_WARNING_S)

    def run(self, stop: threading.Event) -> None:
        for source in self.sources.values():
            source.start()
        start, n = self.clock(), 0
        try:
            while not stop.is_set():
                self.step()
                n += 1
                late = self.clock() - (start + n * BLOCK / RATE)
                if late > 2.0:                  # the computer slept: do not race to catch up
                    start, n = self.clock(), 0
                elif late < 0:
                    self.sleep(-late)
        finally:
            for source in self.sources.values():
                source.stop()
            for sink in self.sinks.values():
                sink.close()
```

- [ ] **Step 8: Write** `stt/fundusapps/call_capture/mac_tap.py`. Set `"tapautostart"` as C1 decided.

```python
"""macOS: everything the computer plays, as an input device.

A Core Audio process tap (public API, macOS 14.2 or later) on all processes,
wrapped in a private aggregate device that SoundCard can read like a
microphone. Nothing is installed; the device is visible to this process only
and disappears with it. macOS asks the user once, for the terminal that runs
this program, to allow recording the system's audio. When the answer was no,
the device delivers silence and no error.
"""
from __future__ import annotations

import platform
import uuid

MINIMUM = (14, 2)


def check_version(version: str) -> None:
    parts = tuple(int(x) for x in version.split(".")[:2])
    if parts < MINIMUM:
        raise RuntimeError(f"macOS {version} cannot capture the call's sound; "
                           "this needs macOS 14.2 or later")


class SystemTap:
    """Context manager; the value is the Core Audio id of the input device."""

    def __enter__(self) -> int:
        check_version(platform.mac_ver()[0])
        import CoreAudio

        self._ca = CoreAudio
        description = CoreAudio.CATapDescription.alloc().initStereoGlobalTapButExcludeProcesses_([])
        description.setName_("CoThinker call capture")
        description.setPrivate_(True)
        status, self._tap = CoreAudio.AudioHardwareCreateProcessTap(description, None)
        if status != 0:
            raise RuntimeError(f"macOS refused the system audio tap (status {status})")
        status, self._device = CoreAudio.AudioHardwareCreateAggregateDevice({
            "name": "CoThinker call capture",
            "uid": str(uuid.uuid4()),
            "private": True,
            "tapautostart": True,
            "taps": [{"uid": str(description.UUID().UUIDString()), "drift": True}],
        }, None)
        if status != 0:
            CoreAudio.AudioHardwareDestroyProcessTap(self._tap)
            raise RuntimeError(f"macOS refused the capture device (status {status})")
        return int(self._device)

    def __exit__(self, *exc) -> None:
        self._ca.AudioHardwareDestroyAggregateDevice(self._device)
        self._ca.AudioHardwareDestroyProcessTap(self._tap)
```

- [ ] **Step 9: Write** `stt/fundusapps/call_capture/devices.py`

```python
"""The computer's microphone and the call's sound, through SoundCard.

`microphone()` and `call_sound()` return (device name function, open function)
for bridge.Source. SoundCard converts every device to 16 kHz.
"""
from __future__ import annotations

import contextlib
import platform
import sys
from typing import Callable, ContextManager, Tuple

from fundusapps.call_capture.timeline import RATE

Opener = Tuple[Callable[[], object], Callable[[], ContextManager]]


def check_platform(system: str = sys.platform, machine: str = "") -> None:
    machine = (machine or platform.machine()).lower()
    if system not in ("darwin", "win32"):
        raise RuntimeError("call capture runs on macOS and Windows only")
    if system == "win32" and machine in ("arm64", "aarch64"):
        raise RuntimeError("the sound library crashes under ARM64 Python on Windows; "
                           "install the 64-bit Intel (x64) Python instead")


def microphone() -> Opener:
    import soundcard as sc

    return (lambda: sc.default_microphone().id,
            lambda: sc.default_microphone().recorder(samplerate=RATE, channels=1))


def call_sound() -> Opener:
    import soundcard as sc

    if sys.platform == "darwin":
        from fundusapps.call_capture.mac_tap import SystemTap

        @contextlib.contextmanager
        def open_tap():
            with SystemTap() as device:
                with sc.get_microphone(device).recorder(samplerate=RATE) as recorder:
                    yield recorder

        # The tap follows all programs, whichever output they play to.
        return (lambda: "system audio"), open_tap

    def loopback():
        speaker = sc.default_speaker()
        return sc.get_microphone(speaker.id, include_loopback=True).recorder(samplerate=RATE)

    return (lambda: sc.default_speaker().id), loopback
```

- [ ] **Step 10: Write** `stt/fundusapps/call_capture/__main__.py`

```python
"""Send the microphone and the call's sound to the CoThinker stack.

    cd stt
    python -m fundusapps.call_capture check     # does this computer allow both?
    python -m fundusapps.call_capture run       # capture until Ctrl-C

`check` plays a short tone through the loudspeaker or headset, records both
channels for a few seconds and says for each whether it heard anything.
Nothing is saved or sent. `run` sends both channels to the stack started with
compose.capture.yaml, on this computer only.
"""
from __future__ import annotations

import argparse
import logging
import subprocess
import sys
import threading
import time
from typing import Callable, Dict, Optional

import numpy as np

from fundusapps.call_capture.timeline import BLOCK, RATE, to_pcm

LOCAL_PORT, REMOTE_PORT = 5055, 5056
CHECK_S = 4.0
HEARD_RMS = 0.001
_TONE = ("import numpy as n, soundcard as s;"
         "r = 48000; t = n.arange(3 * r) / r;"
         "s.default_speaker().play(0.2 * n.sin(2 * n.pi * 1000 * t), r)")
HELP = {
    ("darwin", "local"): "Allow your terminal under System Settings > Privacy & Security > "
                         "Microphone, then start the terminal again.",
    ("darwin", "remote"): "Allow your terminal under System Settings > Privacy & Security > "
                          "Screen & System Audio Recording (System Audio Recording Only), then "
                          "start the terminal again.",
    ("win32", "local"): "Allow desktop apps under Settings > Privacy & security > Microphone, "
                        "and check that the right microphone is the default input.",
    ("win32", "remote"): "Check that the headset or loudspeaker you hear is the default output.",
}


def record_rms(open_recorder: Callable, seconds: float) -> float:
    with open_recorder() as recorder:
        blocks = [to_pcm(recorder.record(BLOCK)) for _ in range(int(seconds * RATE / BLOCK))]
    x = np.concatenate(blocks) / 32768.0
    return float(np.sqrt(np.mean(x * x)))


def measure(openers: Dict[str, Callable], seconds: float = CHECK_S,
            play: Optional[Callable[[], object]] = None) -> Dict[str, object]:
    """RMS per channel, or the error text. A recorder that never returns
    counts as an error, it must not hang the check."""
    result: Dict[str, object] = {n: "the device delivered nothing" for n in openers}

    def one(name: str) -> None:
        try:
            result[name] = record_rms(openers[name], seconds)
        except Exception as e:  # noqa: BLE001 -- the check reports every failure
            result[name] = f"{type(e).__name__}: {e}"

    threads = [threading.Thread(target=one, args=(n,), daemon=True) for n in openers]
    for t in threads:
        t.start()
    if play is not None:
        play()
    end = time.monotonic() + seconds + 6.0
    for t in threads:
        t.join(timeout=max(0.0, end - time.monotonic()))
    return dict(result)


def report(levels: Dict[str, object], system: str = sys.platform) -> int:
    names = {"local": "microphone", "remote": "call sound"}
    bad = 0
    for name, level in levels.items():
        heard = isinstance(level, float) and level >= HEARD_RMS
        shown = f"level {level:.4f}" if isinstance(level, float) else level
        print(f"{'OK  ' if heard else 'FAIL'} {names[name]}: {shown}")
        if not heard:
            bad += 1
            print(f"     {HELP.get((system, name), '')}")
    return 1 if bad else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m fundusapps.call_capture",
                                 description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("command", choices=["check", "run"])
    ap.add_argument("--no-echo-gate", action="store_true",
                    help="never silence the microphone while the call is heard in it")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")

    from fundusapps.call_capture import devices

    try:
        devices.check_platform()
    except RuntimeError as e:
        print(e, file=sys.stderr)
        return 2
    openers = {"local": devices.microphone(), "remote": devices.call_sound()}
    if a.command == "check":
        print("Say something while the tone plays.", flush=True)
        # A program of its own plays the tone, like a real call does.
        return report(measure({n: o[1] for n, o in openers.items()},
                              play=lambda: subprocess.Popen([sys.executable, "-c", _TONE])))

    from fundusapps.bbb_tap.pcm import PcmSink
    from fundusapps.call_capture.bridge import Bridge, Source
    from fundusapps.call_capture.echo_gate import EchoGate
    from fundusapps.call_capture.timeline import Timeline

    timeline = Timeline()
    bridge = Bridge(
        {n: Source(n, device, open_, timeline) for n, (device, open_) in openers.items()},
        {"local": PcmSink(f"tcp:127.0.0.1:{LOCAL_PORT}"),
         "remote": PcmSink(f"tcp:127.0.0.1:{REMOTE_PORT}")},
        timeline, gate=None if a.no_echo_gate else EchoGate())
    print("Capturing. Everyone in the call must know it. Stop with Ctrl-C.", flush=True)
    stop = threading.Event()
    try:
        bridge.run(stop)
    except KeyboardInterrupt:
        print("Stopped.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 11: Write** `stt/fundusapps/call_capture/requirements.txt`

```text
# The capture bridge, installed on macOS or Windows (docs/call-capture.md).
numpy
SoundCard==0.4.6
pyobjc-framework-CoreAudio==13.1; sys_platform == "darwin"
```

- [ ] **Step 12: Run the tests**

Run: `cd stt && python3 -m pytest -q fundusapps/call_capture/tests`
Expected: `21 passed`

- [ ] **Step 13: See the refusal on Linux**

Run: `cd stt && python3 -m fundusapps.call_capture check`
Expected: `call capture runs on macOS and Windows only`, exit code 2

- [ ] **Step 14: Commit**

```bash
git add stt/fundusapps/call_capture stt/pytest.ini
git commit -s -m "feat(capture): record microphone and call sound on macOS and Windows"
```

### Task C5.2: The real program on real systems

**Files:**
- Create: `deploy/ci/call_capture_check.py`, `.github/workflows/call-capture.yml`
- Delete: `tools/ci/audio_probe.py`, `.github/workflows/audio-probe.yml`, `tests/test_audio_probe.py`
- Test: `tests/test_call_capture_check.py`

**Interfaces:**
- Consumes: the program of C5.1, `remote.wav` (C3.1), C1's decision.
- Produces: `likeness(heard, played) -> float`, `judge(heard, played, required) -> list[str]`; workflow `call-capture`.

- [ ] **Step 1: Write the failing test** `tests/test_call_capture_check.py`

```python
"""The judge of the per-OS capture run: silence, noise and another sound are
not the played call."""
from __future__ import annotations

import wave

import numpy as np
import pytest

from deploy.ci.call_capture_check import CALL_WAV, RATE, judge, likeness


@pytest.fixture(scope="module")
def played():
    with wave.open(str(CALL_WAV)) as w:
        return np.frombuffer(w.readframes(w.getnframes()), "<i2") / 32768


def test_the_played_call_is_found_when_it_arrives_late_and_quiet(played):
    noise = np.random.default_rng(1).normal(size=20 * RATE) * 0.001
    heard = noise + np.concatenate([np.zeros(3 * RATE), 0.2 * played])[:20 * RATE]
    assert likeness(heard, played) > 0.8
    assert judge({"remote": heard, "local": heard}, played, ["remote", "local"]) == []


@pytest.mark.parametrize("make", [
    lambda n: np.zeros(n), lambda n: np.zeros(0),
    lambda n: np.random.default_rng(2).normal(size=n) * 0.1,
    lambda n: 0.3 * np.sin(2 * np.pi * 440 * np.arange(n) / RATE),
])
def test_anything_else_on_the_remote_channel_fails(played, make):
    assert judge({"remote": make(20 * RATE)}, played, ["remote"]) == ["remote"]


def test_a_silent_microphone_fails_only_where_one_is_required(played):
    silent = {"local": np.zeros(RATE)}
    assert judge(silent, played, ["local"]) == ["local"]
    assert judge(silent, played, []) == []
```

- [ ] **Step 2: Run it**

Run: `python3 -m pytest -q tests/test_call_capture_check.py`
Expected: FAIL at collection, `ModuleNotFoundError: No module named 'deploy.ci.call_capture_check'`

- [ ] **Step 3: Write** `deploy/ci/call_capture_check.py`

```python
"""The real capture bridge on a real macOS or Windows: play the fixture's
remote voices through the system output and check what arrives on the two
ports the stack would listen on.

    python deploy/ci/call_capture_check.py --require remote local

`remote` must contain the played voices (waveform correlation), `local` must
not be silent. A channel that is not required is reported only.
"""
from __future__ import annotations

import argparse
import os
import socket
import subprocess
import sys
import threading
import time
import wave
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
CALL_WAV = REPO / "tests" / "fixtures" / "call" / "remote.wav"
PORTS = {"local": 5055, "remote": 5056}
RATE = 16000
PLAY = ("import sys, wave, numpy as n, soundcard as s; w = wave.open(sys.argv[1]);"
        "x = n.frombuffer(w.readframes(w.getnframes()), '<i2') / 32768;"
        "s.default_speaker().play(3 * x, w.getframerate())")


def likeness(heard: np.ndarray, played: np.ndarray) -> float:
    """Best normalised correlation of any 2 s of the played file with what was heard."""
    best, step = 0.0, 2 * RATE
    size = 1 << int(np.ceil(np.log2(len(heard) + step)))
    spectrum = np.fft.rfft(heard, size)
    energy = np.concatenate([[0.0], np.cumsum(heard * heard)])
    if len(heard) < step:
        return 0.0
    window = np.sqrt(np.maximum(energy[step:] - energy[:-step], 0) + 1e-6)
    for at in range(0, len(played) - step, step):
        x = played[at:at + step]
        norm = np.sqrt(x @ x)
        if norm < 1.0:                              # nobody speaks here
            continue
        cross = np.fft.irfft(spectrum * np.conj(np.fft.rfft(x, size)), size)[:len(window)]
        best = max(best, float(np.max(np.abs(cross) / (window * norm))))
    return best


def judge(heard: dict[str, np.ndarray], played: np.ndarray, required: list[str]) -> list[str]:
    bad = []
    for name, x in heard.items():
        rms = float(np.sqrt(np.mean(x * x))) if len(x) else 0.0
        like = likeness(x, played)
        ok = like >= 0.5 if name == "remote" else rms >= 0.001
        print(f"{name}: {len(x) / RATE:.1f} s, level {rms:.4f}, likeness to the played call {like:.2f}"
              f" -> {'captured' if ok else 'NOT captured'}")
        if name in required and not ok:
            bad.append(name)
    return bad


def receive(port: int, chunks: list[bytes], stop: threading.Event) -> None:
    with socket.create_server(("127.0.0.1", port)) as server:
        server.settimeout(0.5)
        while not stop.is_set():
            try:
                conn, _ = server.accept()
            except TimeoutError:
                continue
            with conn:
                conn.settimeout(0.5)
                while not stop.is_set():
                    try:
                        data = conn.recv(65536)
                    except TimeoutError:
                        continue
                    if not data:
                        break
                    chunks.append(data)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--require", nargs="*", choices=list(PORTS), default=["remote"])
    ap.add_argument("--seconds", type=float, default=25.0)
    a = ap.parse_args(argv)
    stop, chunks = threading.Event(), {n: [] for n in PORTS}
    threads = [threading.Thread(target=receive, args=(p, chunks[n], stop)) for n, p in PORTS.items()]
    for t in threads:
        t.start()
    bridge = subprocess.Popen([sys.executable, "-m", "fundusapps.call_capture", "run", "--no-echo-gate"],
                              cwd=REPO / "stt", env=dict(os.environ, PYTHONUNBUFFERED="1"))
    time.sleep(3)
    player = subprocess.Popen([sys.executable, "-c", PLAY, str(CALL_WAV)])
    try:
        time.sleep(a.seconds)
        alive = bridge.poll() is None
    finally:
        player.kill()
        bridge.kill()
        stop.set()
        for t in threads:
            t.join()
    with wave.open(str(CALL_WAV)) as w:
        played = np.frombuffer(w.readframes(w.getnframes()), "<i2") / 32768
    heard = {n: np.frombuffer(b"".join(c)[: sum(map(len, c)) // 2 * 2], "<i2") / 32768
             for n, c in chunks.items()}
    bad = judge(heard, played, a.require)
    if not alive:
        bad.append("the bridge stopped by itself")
    print(f"FAIL {bad}" if bad else "PASS")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Run the test**

Run: `python3 -m pytest -q tests/test_call_capture_check.py`
Expected: `6 passed`

- [ ] **Step 5: Write** `.github/workflows/call-capture.yml`. Set `require` per system from C1's table: a channel is required exactly when C1 heard it in the `prepared` state.

```yaml
name: call-capture
# The capture bridge on the systems it is made for
# (stt/fundusapps/call_capture, docs/call-capture.md).
on:
  workflow_dispatch:
  pull_request:
    branches: [main]
    paths:
      - .github/workflows/call-capture.yml
      - deploy/ci/call_capture_check.py
      - stt/fundusapps/call_capture/**
      - stt/fundusapps/bbb_tap/pcm.py
      - tests/fixtures/call/**

permissions:
  contents: read

jobs:
  bridge:
    strategy:
      fail-fast: false
      matrix:
        include:
          - os: windows-2025
            require: remote local
          - os: macos-15
            require: remote
    runs-on: ${{ matrix.os }}
    timeout-minutes: 20
    defaults:
      run:
        shell: bash
    steps:
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683 # v4.2.2
      - uses: actions/setup-python@0b93645e9fea7318ecaed2b359559ac225c90a2b # v5.3.0
        with:
          python-version: "3.13"
      - run: python -m pip install pytest -r stt/fundusapps/call_capture/requirements.txt
      - name: unit tests on this system
        run: cd stt && python -m pytest -q fundusapps/call_capture/tests
      - name: a virtual sound card (Windows)
        if: runner.os == 'Windows'
        uses: LABSN/sound-ci-helpers@55846af113d30a2e6aa99be178b41a59ea92c759
      - name: allow system audio recording for this throwaway runner (macOS)
        if: runner.os == 'macOS'
        run: |
          for client in /opt/hca/hosted-compute-agent /bin/bash "$(python -c 'import os, sys; print(os.path.realpath(sys.executable))')"; do
            row="'kTCCServiceAudioCapture','$client',1,2,4,1,NULL,NULL,NULL,'UNUSED',NULL,NULL,1736467200,NULL,NULL,'UNUSED',1736467200"
            sudo sqlite3 "/Library/Application Support/com.apple.TCC/TCC.db" "INSERT OR REPLACE INTO access VALUES($row);" || echo "system row refused: $client"
            sqlite3 "$HOME/Library/Application Support/com.apple.TCC/TCC.db" "INSERT OR REPLACE INTO access VALUES($row);" || echo "user row refused: $client"
          done
      - name: the bridge captures what the system plays
        run: python deploy/ci/call_capture_check.py --require ${{ matrix.require }}
```

- [ ] **Step 6: Remove the probe**; this workflow replaces it

```bash
git rm tools/ci/audio_probe.py .github/workflows/audio-probe.yml tests/test_audio_probe.py
```

- [ ] **Step 7: Commit**

```bash
git add deploy/ci/call_capture_check.py tests/test_call_capture_check.py .github/workflows/call-capture.yml
git commit -s -m "ci: the capture program records what macOS and Windows play"
```

- [ ] **Step 8 [push lane]: Push and wait for the workflow**

Run: `gh run watch <run id of call-capture> --exit-status`
Expected on windows-2025: `remote: ... -> captured`, `local: ... -> captured`, `PASS`. On macos-15: `remote: ... -> captured`, `PASS`, if C1 heard the tap.

If macOS is not required, the line `remote: ... -> NOT captured` stays visible in the log, and the PR body must say: "The macOS capture is not proven in CI; a person proves it in the last step of #374."

---

# Chain C6 — The setup guide

**Issue title:** Guide: use CoThinker in any online call on Mac and Windows
**Size:** S · **Depends on:** C4, C5
**Issue text:**

> Part of #374. `docs/call-capture.md` takes someone from nothing to a running transcript of their own call in eight steps, once for the Mac and once for Windows, with consent and the path of the sound explained before the first step, help for the usual problems, and an honest list of limits. A test counts the steps and checks that the files and settings it names exist. The guide for the first real meeting points to it.

**Test command:** `python3 -m pytest -q tests/test_call_capture_guide.py tests/test_first_real_meeting_guide.py tests/test_doc_links.py tests/test_language_guard.py`

### Task C6.1: Guide and test

**Files:**
- Create: `docs/call-capture.md`
- Modify: `docs/first-real-meeting.md`
- Test: `tests/test_call_capture_guide.py`

**Interfaces:**
- Consumes: `check` and `run` (C5.1), `compose.capture.yaml` (C2.3, C4.2), `ENGINES` (exists).
- Produces: the guide C7 follows word by word.

- [ ] **Step 1: Write the failing test** `tests/test_call_capture_guide.py`

```python
"""docs/call-capture.md: under ten steps per system, and every command, port
and setting it names exists."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from deploy.stt_engine import ENGINES

REPO = Path(__file__).resolve().parents[1]
GUIDE = (REPO / "docs" / "call-capture.md").read_text(encoding="utf-8")


def section(title: str) -> str:
    return re.search(rf"^## {title}\n(.*?)(?=^## |\Z)", GUIDE, re.M | re.S).group(1)


def steps(text: str) -> list[int]:
    return [int(n) for n in re.findall(r"^(\d+)\. ", text, re.M)]


@pytest.mark.parametrize("system", ["On a Mac", "On Windows"])
def test_the_setup_takes_fewer_than_ten_steps(system):
    numbers = steps(section(system))
    assert numbers == list(range(1, len(numbers) + 1))
    assert 5 <= len(numbers) < 10


@pytest.mark.parametrize("system", ["On a Mac", "On Windows"])
def test_each_system_goes_from_the_stack_to_the_transcript(system):
    text = section(system)
    order = [text.index(x) for x in (
        "compose.capture.yaml", "requirements.txt", "call_capture check", "call_capture run",
        "Join your call", "remote:1")]
    assert order == sorted(order)


def test_every_file_and_engine_it_names_exists():
    for rel in ("compose.capture.yaml", ".env.example",
                "stt/fundusapps/call_capture/requirements.txt"):
        assert rel in GUIDE and (REPO / rel).is_file(), rel
    assert (REPO / "stt/fundusapps/call_capture/__main__.py").is_file()
    named = set(re.findall(r"`(?:STT_ENGINE=)?(replay|whisper-local|speechmatics-eu)`", GUIDE))
    assert named == set(ENGINES)


def test_consent_and_the_path_of_the_sound_come_before_the_first_step():
    head = GUIDE.split("## On a Mac")[0]
    for needle in ("consent", "stays on this computer", "EU endpoint", "never saved"):
        assert needle in head, needle


def test_the_limits_are_named():
    limits = section("What it cannot do yet")
    for needle in ("#11", "Everything the computer plays", "5055", "5056", "--profile jitsi"):
        assert needle in limits, needle


def test_the_first_meeting_guide_points_here():
    assert "call-capture.md" in (REPO / "docs" / "first-real-meeting.md").read_text(encoding="utf-8")


def test_a_tenth_step_would_fail():
    assert len(steps("".join(f"{i}. x\n" for i in range(1, 11)))) == 10
```

- [ ] **Step 2: Run it**

Run: `python3 -m pytest -q tests/test_call_capture_guide.py`
Expected: FAIL at collection, `FileNotFoundError: ... docs/call-capture.md`

- [ ] **Step 3: Write** `docs/call-capture.md`

````markdown
# Use CoThinker in any online call (Mac and Windows)

Works with Zoom, Google Meet, Microsoft Teams, Jitsi and any other call, in
the browser or as an app: a small program on your computer listens to your
microphone and to the sound of the call, and sends both to the CoThinker
stack on the same computer. You appear in the transcript as `local`, the
other people as `remote:1`, `remote:2`, and so on.

**Before you start**

- Tell everyone in the call that it is transcribed, and get their consent.
- macOS 14.2 or later, or Windows 10 or 11 on an Intel/AMD processor.
- [Docker Desktop](https://www.docker.com/products/docker-desktop/),
  [Python](https://www.python.org/downloads/) 3.11 or later (on Windows the
  64-bit version) and a copy of this repository.
- A headset. Without one your microphone also hears the others; CoThinker
  filters that out, but not perfectly.

**Where the sound goes.** With `whisper-local` it stays on this computer. With
`speechmatics-eu` it goes to Speechmatics' EU endpoint, as two separate
streams (see [self-hosting](self-hosting.md)). To tell the other voices apart,
`whisper-local` computes a voice profile per speaker. It is kept in memory
until the stack stops and is never saved.

## On a Mac

1. Start Docker Desktop.
2. In the repository folder, run `cp .env.example .env`. In `.env`, set
   `STT_ENGINE=whisper-local` and `STT_LANGUAGE` to the language of the call
   (`en`, `de`, ...).
3. Start the stack; the first time takes several minutes:

   ```bash
   docker compose -f compose.yaml -f compose.capture.yaml --profile whisper up -d
   ```

4. Install the capture program:

   ```bash
   python3 -m venv ~/cothinker-capture
   ~/cothinker-capture/bin/pip install -r stt/fundusapps/call_capture/requirements.txt
   ```

5. Plug in your headset. Run the check, say a few words while the tone plays,
   and allow your terminal to use the microphone and to record system audio
   when macOS asks. Repeat it until both lines say `OK`:

   ```bash
   cd stt
   ~/cothinker-capture/bin/python -m fundusapps.call_capture check
   ```

6. Start capturing:

   ```bash
   ~/cothinker-capture/bin/python -m fundusapps.call_capture run
   ```

7. Join your call as usual.
8. In a second terminal, in the repository folder, run
   `docker compose logs stage` and open the link it prints. Your words appear
   as `local`, the others' as `remote:1`, `remote:2`.

## On Windows

Use PowerShell for all commands.

1. Start Docker Desktop.
2. In the repository folder, run `copy .env.example .env`. In `.env`, set
   `STT_ENGINE=whisper-local` and `STT_LANGUAGE` to the language of the call
   (`en`, `de`, ...).
3. Start the stack; the first time takes several minutes:

   ```powershell
   docker compose -f compose.yaml -f compose.capture.yaml --profile whisper up -d
   ```

4. Install the capture program:

   ```powershell
   py -m venv $HOME\cothinker-capture
   & $HOME\cothinker-capture\Scripts\pip install -r stt\fundusapps\call_capture\requirements.txt
   ```

5. Plug in your headset and make it the default output and input in the sound
   settings. Run the check and say a few words while the tone plays. Repeat it
   until both lines say `OK`:

   ```powershell
   cd stt
   & $HOME\cothinker-capture\Scripts\python -m fundusapps.call_capture check
   ```

6. Start capturing:

   ```powershell
   & $HOME\cothinker-capture\Scripts\python -m fundusapps.call_capture run
   ```

7. Join your call as usual, with the headset as its speaker.
8. In a second PowerShell, in the repository folder, run
   `docker compose logs stage` and open the link it prints. Your words appear
   as `local`, the others' as `remote:1`, `remote:2`.

## After the call

Press Ctrl-C in the capture window, then run
`docker compose -f compose.yaml -f compose.capture.yaml down` in the
repository folder.

## If something is missing

- **The check says `FAIL`.** The line below it names the setting to change.
  macOS gives silence instead of an error when a permission is missing, and a
  terminal that was already open has to be started again after you allow it.
- **The program says the stack is not reachable.** Run
  `docker compose logs stt`. The demo engine (`STT_ENGINE=replay`) refuses to
  start here, because it hears no audio.
- **Your words appear twice, or the others appear as `local`.** Your
  microphone hears the loudspeaker. Use a headset.

## What it cannot do yet

- **Everything the computer plays is part of the call.** Music, a video or a
  notification sound is transcribed too. Close what you do not want in the
  transcript.
- **Names.** Speakers are numbered, not named. Several people at your own
  microphone count as one (`local`), see
  [issue #11](https://github.com/birkschmithuesen/cothinker/issues/11).
- **Very short answers** ("Okay.") from someone who has not spoken before
  appear as `remote` without a number. Two people speaking at once share one
  line, and more than eight remote voices are not told apart.
- **The port is open to this computer.** While the stack runs in this mode,
  any program on this computer can send sound to ports 5055 and 5056 and have
  it transcribed. Nothing outside the computer can.
- **The Jitsi call of this repository** (`--profile jitsi`) has its own
  capture; the two do not work at the same time.
````

- [ ] **Step 4: Point to it from the first-meeting guide**

```diff
--- a/docs/first-real-meeting.md
+++ b/docs/first-real-meeting.md
@@ -6,12 +6,11 @@
 and command below is the one in `.env.example`, `compose.yaml` and
 [`docs/self-hosting.md`](self-hosting.md).
 
-**Read this first:** the only call this repository can capture is the
-self-hosted Jitsi it ships (profile `jitsi`). A call on Zoom, Google Meet or
-Teams is **not supported** by the shipped capture path, and the Jitsi route
-needs a public DNS name, a TLS front proxy, a public IP and UDP port 10000
-(step 2). If your meeting is on an external call service, stop here: the
-steps below will not capture it. See also "What does not work today".
+**Read this first:** if your meeting is on Zoom, Google Meet, Teams or any
+other call service, follow [Use CoThinker in any online call](call-capture.md)
+instead. This page is for the self-hosted Jitsi call this repository ships
+(profile `jitsi`), which needs a public DNS name, a TLS front proxy, a public
+IP and UDP port 10000 (step 2).
 
 ## 0. What you need
 
@@ -80,13 +79,9 @@
 `JITSI_PUBLIC_URL`, so that name must resolve and its certificate must be
 valid from this Mac as well.
 
-The repository does not ship a capture of an external call service
-(Zoom, Teams, Meet) or of a Mac's system audio. The STT server itself can
-read sound devices (`--audio_devices`, matched by device-name substring;
-`python -c "import sounddevice as sd; print(sd.query_devices())"` lists
-them, see `stt/fundusapps/stt_server/README.md`), but routing a call's
-output into such a device is your own audio setup and outside this
-repository. The Docker stack does not use that path.
+A call on an external service (Zoom, Teams, Meet) is captured on your own
+computer instead, see [Use CoThinker in any online call](call-capture.md).
+The two ways do not run at the same time.
 
 ## 3. Start
 
@@ -141,8 +136,6 @@
   item 2; the paths are in
   [ADR 0020](adr/0020-host-names-and-paths-of-a-deployment.md)). This guide
   does not walk through that.
-- **External call services and system audio** (Zoom, Meet, Teams): see the
-  note at the top and the end of step 2.
 
 ## 5. End the meeting
 
```

- [ ] **Step 5: Run the tests**

Run: `python3 -m pytest -q tests/test_call_capture_guide.py tests/test_first_real_meeting_guide.py tests/test_doc_links.py tests/test_language_guard.py tests/test_public_text_hygiene.py`
Expected: all pass

- [ ] **Step 6: Commit**

```bash
git add docs/call-capture.md docs/first-real-meeting.md tests/test_call_capture_guide.py
git commit -s -m "docs: use CoThinker in any online call on Mac and Windows"
```

---

# Chain C7 — Real calls, then the check mark

**Issue title:** Human acceptance: two real calls on a Mac and two on Windows
**Size:** M, mostly a person's time · **Depends on:** C6 · **Label:** `needs-human`
**Issue text:**

> Part of #374, its last step. A person follows `docs/call-capture.md` on a real Mac and a real Windows computer and holds a short call on two different platforms on each. The results go into `docs/evidence/call-capture.json`: counts only, no names and no words from the call. A test refuses the status "works" for row 1 of ROADMAP.md until these calls are there. Everyone in the calls agrees to the transcript beforehand.

**Test command:** `python3 -m pytest -q tests/test_call_capture_evidence.py`

### Task C7.1: The evidence file and its rule (agent)

**Files:**
- Create: `docs/evidence/call-capture.json`
- Test: `tests/test_call_capture_evidence.py`

**Interfaces:**
- Consumes: `ROADMAP.md` row 1.
- Produces: `missing(evidence) -> list[str]`, `malformed(call) -> list[str]`; the entry format for C7.2.

- [ ] **Step 1: Write the failing test** `tests/test_call_capture_evidence.py`

```python
"""ROADMAP row 1 (#374) gets its check mark only with real calls behind it:
on macOS and on Windows, two platforms each, lines from both sides."""
from __future__ import annotations

import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
FIELDS = {"date": str, "system": str, "system_version": str, "platform": str, "client": str,
          "engine": str, "commit": str, "headset": bool, "local_lines": int, "remote_lines": int,
          "remote_people": int, "remote_labels": int}
SYSTEMS = ("macOS", "Windows")


def calls() -> list[dict]:
    return json.loads((REPO / "docs/evidence/call-capture.json").read_text(encoding="utf-8"))["calls"]


def malformed(call: dict) -> list[str]:
    bad = [k for k in call if k not in FIELDS]
    bad += [k for k, kind in FIELDS.items() if type(call.get(k)) is not kind]
    if call.get("system") not in SYSTEMS:
        bad.append("system")
    if call.get("client") not in ("browser", "app"):
        bad.append("client")
    return bad


def missing(evidence: list[dict]) -> list[str]:
    out = []
    for system in SYSTEMS:
        good = {c["platform"] for c in evidence if c["system"] == system
                and c["local_lines"] > 0 and c["remote_lines"] > 0}
        if len(good) < 2:
            out.append(f"{system}: {len(good)} of 2 platforms")
    if not any(c["remote_people"] >= 2 and c["remote_labels"] >= 2 for c in evidence):
        out.append("no call with two remote people told apart")
    return out


def status(roadmap: str) -> str:
    row = next(x for x in roadmap.splitlines() if re.match(r"\| 1 \|", x))
    assert "/issues/374" in row
    return row.split("|")[3].strip()


def test_every_entry_has_exactly_the_agreed_fields():
    assert {i: malformed(c) for i, c in enumerate(calls()) if malformed(c)} == {}


def test_the_check_mark_needs_the_calls():
    if status((REPO / "ROADMAP.md").read_text(encoding="utf-8")) == "works":
        assert missing(calls()) == []


def _call(**changes) -> dict:
    return {"date": "2027-02-01", "system": "macOS", "system_version": "15.2", "platform": "Jitsi",
            "client": "browser", "engine": "whisper-local", "commit": "0123abc", "headset": True,
            "local_lines": 9, "remote_lines": 14, "remote_people": 2, "remote_labels": 2, **changes}


def test_the_rule_itself():
    full = [_call(system=s, platform=p) for s in SYSTEMS for p in ("Jitsi", "Teams")]
    assert missing(full) == [] and not any(map(malformed, full))
    assert missing([]) != []
    assert missing(full[:3]) == ["Windows: 1 of 2 platforms"]
    assert missing([*full[:3], _call(system="Windows", platform="Teams", remote_lines=0)]) != []
    assert missing([{**c, "remote_labels": 1} for c in full]) != []
    assert malformed(_call(transcript="a word of the call")) == ["transcript"]
    assert malformed(_call(local_lines="many")) == ["local_lines"]
    assert status("| 1 | Audio | open | [#374](https://x/issues/374) | proof |") == "open"
```

- [ ] **Step 2: Run it**

Run: `python3 -m pytest -q tests/test_call_capture_evidence.py`
Expected: FAIL, `FileNotFoundError: ... docs/evidence/call-capture.json`

- [ ] **Step 3: Write** `docs/evidence/call-capture.json`

```json
{
  "about": "Real calls captured with docs/call-capture.md. One entry per call; counts only, never a name, a link or a word of the call.",
  "calls": []
}
```

- [ ] **Step 4: Run the test**

Run: `python3 -m pytest -q tests/test_call_capture_evidence.py`
Expected: `3 passed`

- [ ] **Step 5: Commit**

```bash
git add docs/evidence/call-capture.json tests/test_call_capture_evidence.py
git commit -s -m "test(roadmap): row 1 needs real calls on both systems"
```

### Task C7.2: The calls (a person)

Needed: one Mac (macOS 14.2 or later), one Windows 10/11 computer (Intel/AMD), two headsets or one that fits both, and **two other people** who join from their own computers and agree to the transcript. Plan about an hour per computer `ANNAHME:` (first start downloads and builds several gigabytes).

Do this list once per computer, with two different platforms, for example Jitsi in the browser and the Teams or Zoom app. Use one browser call and one app call on each computer.

| # | Do | You should see | If not |
|---|---|---|---|
| 1 | Follow `docs/call-capture.md` up to the check | the check prints `OK   microphone` and `OK   call sound`; on the Mac two permission dialogs appeared | note what was printed and which dialog was missing, in the issue; stop here for this computer |
| 2 | Start `run`, join the first call, open the transcript | `local: recording`, `remote: recording`, no "not reachable" line | `docker compose logs stt`, into the issue |
| 3 | Say three sentences, while the others are quiet | three lines as `local`, none as `remote` | note it |
| 4 | Each of the two others says three sentences, taking turns | lines as `remote:1` and `remote:2`, the same person always the same number | count how often the number was wrong |
| 5 | Unplug the headset, wait five seconds, talk; then plug it in again and talk | "the default device changed"; lines continue both times | note it |
| 6 | Without the headset, the others say three sentences | no second copy of them as `local` | count the copies; this tests the echo gate |
| 7 | Everyone talks normally for three minutes | lines appear within about ten seconds `ANNAHME:` | note the delay |
| 8 | Leave the call and repeat steps 2 to 4 on the second platform | the same | the same |

- [ ] **Step 1: Write one entry per call** into `docs/evidence/call-capture.json`, under `calls`. Count the lines in the transcript. An example with invented numbers:

```json
{"date": "2027-02-01", "system": "macOS", "system_version": "15.2", "platform": "Jitsi",
 "client": "browser", "engine": "whisper-local", "commit": "0123abc", "headset": true,
 "local_lines": 9, "remote_lines": 14, "remote_people": 2, "remote_labels": 2}
```

`commit` is the output of `git rev-parse --short HEAD`. `remote_labels` counts the different `remote:N` in the transcript. Do not write names, links or anything that was said.

- [ ] **Step 2: Post the observations** from steps 4 to 7 as a comment on the issue, in numbers: wrong labels, copied lines, delay.

Problems found here become their own issues. They block the check mark only if a call has no line from one side, or if no call told two remote people apart.

### Task C7.3: The check mark (agent, after C7.2)

**Files:**
- Modify: `docs/evidence/call-capture.json` (the person's entries), `ROADMAP.md` (row 1)

**Interfaces:** Consumes: four entries from C7.2. Produces: row 1 = **works**.

- [ ] **Step 1: Check the entries.** Run `python3 -m pytest -q tests/test_call_capture_evidence.py`. Expected: pass.
- [ ] **Step 2: Change row 1** of `ROADMAP.md`: status `open` -> `works`, and the proof column to

```markdown
`tests/test_call_capture_evidence.py` (real calls on two platforms per system, `docs/evidence/call-capture.json`), `tests/test_meet_dev_call_capture.py`, CI `capture-acceptance` and `call-capture`
```

- [ ] **Step 3: Run the test again.** Now the rule is active. Expected: pass. If it fails, it names what is missing; put the status back to `open`.
- [ ] **Step 4: Commit**

```bash
git add ROADMAP.md docs/evidence/call-capture.json
git commit -s -m "docs(roadmap): audio capture from any meeting platform works"
```

- [ ] **Step 5 [push lane]: Open the pull request** with `Closes #<sub-issue>` and `Closes #374`.

---

# Coverage of the issue

| Acceptance | Where |
|---|---|
| Mac and Windows, two platforms, lines from both sides | C7.2, guarded by C7.1 |
| Several remote voices recognised | C2 (Speechmatics), C4 (local), C7.2 |
| Guide in under ten steps | C6 |
| Check mark in ROADMAP.md | C7.3 |

# Chains

One GitHub sub-issue and one pull request per row, except the ADR of C2, which has its own pull request.

| Id | Title | Size | Depends on | Owned files | Test command |
|---|---|---|---|---|---|
| C1 | CI probe: which sound can hosted macOS and Windows runners capture? | S | none | `tools/ci/audio_probe.py`, `.github/workflows/audio-probe.yml`, `tests/test_audio_probe.py` | `python3 -m pytest -q tests/test_audio_probe.py`; workflow `audio-probe` |
| C2 | STT: accept a captured call as two channels, `local` and `remote` | M | none | `docs/adr/` (new ADR, index), `stt/fundusapps/stt_server/channel_speakers.py`, `stt/fundusapps/stt_server/whisper_segments.py`, `stt/fundusapps/stt_server/args.py`, `stt/fundusapps/stt_server/pcm_source.py`, `stt/fundusapps/stt_server/sr.py`, `stt/fundusapps/stt_server/backends/speechmatics_rt_backend.py`, `stt/fundusapps/stt_server/backends/whisper_backend.py`, `stt/fundusapps/stt_server/tests/test_call_channels.py`, `deploy/stt_engine.py`, `compose.capture.yaml`, `tests/test_compose_capture.py`, `tests/test_deploy_stt_engine.py` | `python3 -m pytest -q tests/test_compose_capture.py tests/test_deploy_stt_engine.py tests/test_compose_file.py`; `cd stt && python3 -m pytest -q fundusapps/stt_server/tests/test_call_channels.py fundusapps/stt_server/tests/test_speechmatics_rt_backend.py fundusapps/stt_server/tests/test_args_config.py` |
| C3 | Synthetic three-person call as a test fixture, replayed through both channels | S | C2 | `tools/call_fixture.py`, `tests/fixtures/call/`, `publish/binaries-checked.txt`, `THIRD_PARTY.md`, `stt/fundusapps/stt_server/tests/test_call_channels_e2e.py`, `tests/test_meet_dev_call_capture.py`, `tests/meet_dev_gate.txt` (only if on main) | `python3 -m pytest -q tests/test_meet_dev_call_capture.py`; `cd stt && python3 -m pytest -q fundusapps/stt_server/tests/test_call_channels_e2e.py` |
| C4 | whisper-local: tell the voices of a call's remote channel apart | M | C2, C3 | `stt/fundusapps/stt_server/remote_speakers.py`, `stt/fundusapps/stt_server/tests/test_remote_speakers.py`, `stt/fundusapps/stt_server/args.py`, `stt/fundusapps/stt_server/backends/whisper_backend.py`, `deploy/stt_engine.py`, `deploy/requirements-whisper.txt`, `compose.capture.yaml`, `THIRD_PARTY.md`, `.github/workflows/compose.yml`, `tests/test_deploy_stt_engine.py`, `tests/test_compose_capture.py`, `deploy/ci/capture_acceptance.py`, `tests/test_capture_acceptance.py`, `.github/workflows/capture-acceptance.yml` | `python3 -m pytest -q tests/test_deploy_stt_engine.py tests/test_compose_capture.py tests/test_capture_acceptance.py`; `cd stt && python3 -m pytest -q fundusapps/stt_server/tests/test_remote_speakers.py fundusapps/stt_server/tests/test_call_channels.py`; workflow `capture-acceptance` |
| C5 | Capture program: microphone and call sound on macOS and Windows | L | C1, C4 | `stt/fundusapps/call_capture/`, `stt/pytest.ini`, `deploy/ci/call_capture_check.py`, `tests/test_call_capture_check.py`, `.github/workflows/call-capture.yml`; deletes C1's three files | `cd stt && python3 -m pytest -q fundusapps/call_capture/tests`; `python3 -m pytest -q tests/test_call_capture_check.py`; workflow `call-capture` |
| C6 | Guide: use CoThinker in any online call on Mac and Windows | S | C4, C5 | `docs/call-capture.md`, `docs/first-real-meeting.md`, `tests/test_call_capture_guide.py` | `python3 -m pytest -q tests/test_call_capture_guide.py tests/test_first_real_meeting_guide.py tests/test_doc_links.py tests/test_language_guard.py` |
| C7 | Human acceptance: two real calls on a Mac and two on Windows | M | C6 | `docs/evidence/call-capture.json`, `tests/test_call_capture_evidence.py`, `ROADMAP.md` | `python3 -m pytest -q tests/test_call_capture_evidence.py`; the checklist in C7.2 |

# Planner check

An independent replay of this plan, taken from the plan text onto a fresh clone of `main` at c7b5dd27b, matched every `Run:`/`Expected:` pair from C1 to C7 (23 of 23). Twenty-one shape mutants were applied to the replayed tree, one at a time, against the chains' own test commands. They covered the loopback guard and its flag default, the `local`/`remote` label rules, the voice book's threshold, minimum length, voice limit and running mean, the echo gate's threshold, its quiet-call branch and its silencing, the timeline's drift cut and refill, the host port binding, the engine's non-loopback flag, and the three rules of the evidence test. After review round 1 all 21 are killed. Three had survived the first version: the remote-label pattern, the running voice mean and the quiet-call branch.
