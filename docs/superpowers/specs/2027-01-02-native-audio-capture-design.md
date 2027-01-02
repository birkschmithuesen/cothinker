# Audio capture from any online call on Mac and Windows (#374) — design

Status: for review. Numbers such as M7.4 point to
[the measurements](2027-01-02-native-audio-capture-measurements.md). `ANNAHME:` marks a claim nobody has
verified yet, with what has to be checked. The plan is
[here](../plans/2027-01-02-native-audio-capture.md).

## What we build

A person joins any call (Zoom, Meet, Teams, Jitsi; browser or app) on their own Mac or Windows computer. A
small Python program on that computer, the **capture bridge**, records two things separately: the microphone
and everything the computer plays. It sends them as two channels, `local` and `remote`, to the CoThinker stack
in Docker on the same computer. The transcript shows the person as `local` and the other people as
`remote:1`, `remote:2`, and so on.

```
microphone ──► capture bridge ──► 127.0.0.1:5055 ─► stt service, channel local  ─► local
call sound ──► (one clock,    ──► 127.0.0.1:5056 ─► stt service, channel remote ─► remote:1, remote:2 …
                echo gate)
```

Done means, from the issue: "on a Mac and on Windows, a call on two different platforms produces transcript
lines from both the local speaker and a remote speaker; a guide in the docs describes the setup in under ten
steps; the module gets its check mark in ROADMAP.md."

Out of scope: names instead of numbers, several people at one microphone (#11), Linux desktops, capture of a
single application, code for the later speech layer.

## Proposals and verdicts

| | Proposal | Verdict | Deciding fact |
|---|---|---|---|
| R1 | Python bridge, no signed program | confirmed, library changed | Both systems work with public calls from Python (M7.1, M7.4, M8.3). One library, SoundCard, covers microphone, Windows loopback and reading the Mac tap, so sounddevice and PyAudioWPatch are not needed |
| R1 | Exclude the bridge's own sound from the tap | dropped | The bridge plays nothing, and a silent process has no audio object to exclude (audiotee README) |
| R2 | Two `tcp:` inputs named `local`, `remote` | confirmed, one bug found | With Speechmatics both channels would appear as the same speaker `S1` (M12.2) |
| R3 | Publish ports through a compose profile | changed to an overlay file | A profile cannot add ports to a service that always runs (M12.4) |
| R4 | Energy gate against echo | overturned: correlation gate | With a quiet microphone the energy gate drops everything said while others talk (0.00 kept), and it misses loud echo (0.41). The correlation gate kept 1.00 and silenced 1.00 in those cases (M11) |
| R5 | Diarize the remote channel only, locally with sherpa-onnx | confirmed, method changed | One voice embedding per line was right on 32 of 32 lines; the library's offline diarization was fully right in one of four cases; its streaming one is in no release (M10.1, M10.3) |
| R6 | Two named PCM channels on one clock | confirmed | see "Later: the speech layer" |
| R7 | Proof in three parts | confirmed | see "Proof" |
| R8 | Guide with at most 9 steps | confirmed: 8 per system | see "Setup guide" |

## Existing components compared

Licence and last push are from M4 unless another number is given.

| Candidate | Licence | Maintained | Covers | API | Cost for us | Source |
|---|---|---|---|---|---|---|
| **SoundCard 0.4.6 (chosen)** | BSD-3 | yes, 2026-06 | mic on both, Windows loopback, reads the Mac tap device | WASAPI, Core Audio | one pure wheel; no ARM64 Python on Windows | M7.7, M8.1, M8.3 |
| **pyobjc CoreAudio 13.1 (chosen)** | MIT | yes, 2027-01 | creates the Mac tap | process taps | about 30 lines; Python >= 3.11 | M7.1 |
| sounddevice / PortAudio | MIT | yes, 2026-12 | mic on both, no loopback | PortAudio | a second library beside one for loopback | M4 |
| PyAudioWPatch | Apache-2.0 | yes, 2026-11 | Windows loopback | WASAPI | Windows only, wheel per Python version, stays silent instead of sending zeros `ANNAHME:` (read its callback behaviour if it is ever needed) | M8.2 |
| cpal | Apache-2.0 | yes, 2027-01 | all of it | both | Rust program built and signed per system; macOS > 14.6 | M7.2, M7.3 |
| miniaudio | public domain / MIT-0 | yes, 2026-11 | mic, Windows loopback | both | own C program, no Mac tap `ANNAHME:` (search its source for process taps) | M4 |
| audiotee | MIT in README | push 2026-03 | Mac call sound only | process taps | Swift program to build and ship. **First fallback on Mac** | M4, M7.5 |
| BlackHole | GPL-3.0 | yes, 2026-12 | Mac call sound | virtual driver | user installs a driver and reroutes sound by hand. **Last fallback, documented only** | M4 |
| ScreenCaptureKit (screencapturekit-rs) | Apache-2.0 | yes, 2026-12 | Mac call sound | ScreenCaptureKit | asks for permission to record the screen, far more than needed | M4 |
| AudioCap | BSD-2 | no, 2025-08 | sample code | process taps | reference only | M3.3 |
| ProcTap | MIT | yes, 2026-11 | both | taps, process loopback | ships a signed helper; its claim that signing is required rests on a misread error code | M7.6 |
| meetily, anarlog | MIT | yes, 2026-12 / 2027-01 | whole desktop apps | taps, WASAPI | would replace our stack; useful as references | M4 |
| Azayaka, OBS | none / GPL-2.0 | | | | not usable: no licence; licence combination unclear | M4 |

**Process taps instead of ScreenCaptureKit or BlackHole:** smallest permission ("System Audio Recording Only"
`ANNAHME:` exact wording on macOS 15 and 26, human step) and nothing to install.

**Whole-system loopback instead of per-process loopback on Windows:** per-process capture needs build 20348 or
later (M3.2) and the user would have to pick the right browser process. The price: every sound the computer
plays is transcribed. The guide says so.

## The bridge

`stt/fundusapps/call_capture/`, next to the existing Jitsi tap, because it is the same kind of program: its
own process that feeds the STT server's PCM input. `modules/` is for agent modules (M12.5).

| File | Job |
|---|---|
| `timeline.py` | cuts both channels into 128 ms blocks on one clock |
| `echo_gate.py` | silences the microphone while it hears the call |
| `bridge.py` | recorder threads, device changes, warnings, sending |
| `devices.py`, `mac_tap.py` | the only code that touches the operating system |
| `__main__.py` | `check` and `run` |

**macOS.** A global process tap inside a private aggregate device, read by SoundCard like a microphone. Nothing
is installed and the device disappears with the program. Supported from macOS 14.2: pyobjc's own test, audiotee
and the open SoundCard change all say 14.2 (M7.1, M7.2, M7.4); cpal's "> 14.6" and AudioCap's 14.4 are those
projects' own limits. Earlier
versions are refused with a message. Hosted runners start at macOS 15 (M9.1), so 14.x stays
`ANNAHME:` until someone runs `check` on it.
We do not use a Python audio callback for the tap, because one project reports problems with that (M7.6);
SoundCard's own callback does the work. `ANNAHME:` this combination delivers sound; the first chain measures
it, with tap auto-start on and off, because the sources disagree on that flag (M7.3, M7.4).

**Windows.** SoundCard opens the default output in loopback mode. When nothing plays, it delivers zeros, so the
stream never stalls. ARM64 Python is refused with a hint to install the x64 version; `ANNAHME:` that works
under emulation.

**No code signing.** The bridge is Python source started from a terminal, so macOS asks for the terminal's
permission. If the first chain shows that the tap does not open from Python, the fallback is audiotee built
in CI. An unsigned download would then be blocked by Gatekeeper, so this needs an Apple developer account or a
local build, and the maintainer has to decide that.

**Device changes.** The bridge looks at the default device every second and reopens it when it changed, for
example when a headset is plugged in. A device that delivers nothing for 5 s is opened again on a new thread,
because a recorder can wait for ever (M7.7).

**Silence is ambiguous.** macOS delivers silence when the permission is missing (M7.5). So `check` plays a tone,
records both channels and names the setting to change, and `run` warns after 60 s of pure silence.

## Channels and clock

A block is 2048 samples of 16 kHz mono int16 for both channels at once, numbered from the start. Two sound
cards never run at exactly the same speed. The bridge therefore takes one block per channel every 128 ms of
the computer's own clock: a late channel is filled with silence, a channel that has collected more than five
blocks is cut back to two. Both outputs always have the same length, and delay cannot build up over a long
meeting.

While the stack is unreachable, sound is dropped, not stored, as the existing tap does.

## Echo

Without a headset the microphone hears the others, and their lines would appear twice. The guide asks for a
headset, and the bridge has a gate: it compares the last 0.5 s of the microphone with the call at every delay
up to 0.3 s and silences the microphone block when the waveforms match (correlation above 0.4). Silenced
blocks become zeros, so the channels stay aligned. It does not touch a microphone that hears only its owner,
and costs about 1 % of one core (M11). `--no-echo-gate` turns it off.

| Option | Why not |
|---|---|
| Energy gate | fails with quiet microphones and loud echo (M11) |
| Echo cancellation of the operating system | Windows: only some devices (M8.5). macOS voice processing: `ANNAHME:` Apple's documentation could not be read from here, and it would change how the microphone is opened |
| Machine-learning echo canceller | another model and dependency for a case a headset solves |

`ANNAHME:` the threshold holds in real rooms. It was measured in a simulation; the human acceptance includes one
call without a headset.

## Who speaks on the remote channel

Capture at system level gets one mix of all remote people. Tracks per participant exist only inside each call
service, so they are out of reach; the voices have to be told apart by sound.

- **`local`** is always one person. No voice is analysed there.
- **`speechmatics-eu`** already numbers voices. Its labels become `remote:1`, `remote:2`. An unknown voice
  becomes `remote`. After a lost connection Speechmatics starts counting again, so numbers can shift.
- **`whisper-local`** computes one voice embedding per transcribed line on the CPU and compares it with the
  voices heard so far: similarity of at least 0.6 is a known voice, otherwise a new number. A line under 1 s never opens a
  new voice. At most eight voices.
- **`replay`** plays an invented meeting and hears nothing. It refuses capture mode instead of pretending.

Model: WeSpeaker ResNet34-LM, 27 MB, CC-BY-4.0, no account needed, downloaded once with a checksum (M10.2).
Cost: about 0.11 CPU seconds per second of speech (M10.4), on top of Whisper.

**Data protection.** A voice embedding is biometric data. It stays in the memory of the STT process, is never
written, logged or sent, and is gone when the stack stops. Labels are numbers, never names.

Limits: two people inside one Whisper segment share a label. `ANNAHME:` accuracy on real calls (compressed
sound, German, similar voices); measured so far only on clean synthetic English (M10.3). If it is too low,
the next step is sherpa-onnx's streaming diarization once it is released (M10.6); it would replace
`remote_speakers.py` only.

## Into today's stack

`docker compose -f compose.yaml -f compose.capture.yaml up`. The overlay starts the STT service with
`--capture` and publishes ports 5055 (`local`) and 5056 (`remote`) on `127.0.0.1`. `compose.yaml`, `.env` and the
default demo stay as they are.

Inside the container the server must listen on all addresses, or Docker cannot forward to it. It refuses that
unless `--pcm-allow-nonloopback` is given, and only `--capture` gives it.

**Security.** Anything on the computer that can connect to the two ports is transcribed as meeting audio, and so
can any other container of this stack. Nothing outside the computer can connect. This matches today's rule for
port 5053, and the guide says it.

Capture mode and the Jitsi tap exclude each other, because the tap's port is closed in this mode.

With `speechmatics-eu`, two channels are two sessions. `ANNAHME:` they are billed separately.
With `whisper-local`, both channels share one worker, so long simultaneous speech can delay lines.

## Later: the speech layer

The new kernel's speech layer "alone touches sound" (M2.1). This design does not touch `kernel/`, `protocol/`
or `speech/`.

| Part | When `speech/` exists |
|---|---|
| `call_capture` (bridge) | stays; a native speech-layer program can also import `Timeline` and `EchoGate` and read `Frame`s directly |
| PCM ports, `compose.capture.yaml` | go, if the speech layer runs on the computer itself; stay, if it runs in a container |
| `channel_speakers.py`, `remote_speakers.py` | move into the speech layer |
| `local`, `remote:N` | unchanged |

| Bridge / STT today | `utterance` (M2.2) |
|---|---|
| `text` | `text` |
| `t_start`, `t_end`: seconds on the channel's audio clock | `t_start`, `t_end`: seconds on the kernel's clock; the program converts |
| `speaker`: `local`, `remote:N`, `remote` | `speaker`: same opaque id |
| language from `STT_LANGUAGE` | `language`, if it is `de` or `en` |
| not available | `continues` |
| kernel sends `pause` | the program stops reading frames; the bridge has no switch of its own |

## Proof

| | What | Where | When it is red or missing |
|---|---|---|---|
| a | Synthetic call, one local and two remote voices, through both inputs: lines labelled `local` and two different `remote:N` | Linux CI: with a stand-in recogniser in the stt suite, with real models in Docker in `capture-acceptance` | chain not merged |
| a | The same call through the Meet Dev template | root suite, candidate for the Meet Dev gate | chain not merged |
| b | The real bridge records what the system plays | hosted `windows-2025` and `macos-15` | see the table in chain C5 of the plan |
| c | Two platforms on each system, by a person | real laptops | ROADMAP stays open |

The synthetic voices were made with Kokoro-82M (Apache-2.0); text invented, no person recorded.
The run of (a) with real models has been done once in a scratch copy: 8 of 8 lines, three stable labels (M10.5).

**What cannot be tested where**

| | This planning host | Hosted runners | Only a person |
|---|---|---|---|
| Bridge logic, echo gate, labels | yes | yes | |
| Windows loopback | no | yes, with a virtual sound card (M8.3) | real sound hardware |
| macOS tap | no | `ANNAHME:` measured by chain C1 | the permission dialog, always |
| macOS 14.x | no | no (M9.1) | yes |
| Windows on ARM | no | not planned (M8.3) | yes |
| Plugging in a headset during a call | simulated | no | yes |
| A real call service, compressed voices, real rooms | no | no | yes |

If the hosted Mac does not allow the tap, its CI job only reports, and the proof for the Mac moves to (c). It is
never made green by leaving out the check silently: the workflow prints "NOT captured".

`docs/evidence/call-capture.json` holds the results of (c): counts per call, never words or names. A test
refuses the status "works" in ROADMAP row 1 until the file shows two platforms on each system and two remote
people told apart.

## Setup guide

`docs/call-capture.md`, eight steps per system: start Docker; choose engine and language; start the stack;
install the program; check microphone and call sound; start capturing; join the call; open the transcript. A test counts
the steps and checks the files and settings it names. `docs/first-real-meeting.md` points to it.

## Risks

| Risk | Answer |
|---|---|
| The Mac tap does not open from Python | measured first (C1), before any bridge code; fallback audiotee |
| SoundCard is maintained by few people | it is called in `devices.py` only, about 50 lines |
| Voices confused in real calls | threshold is one constant; human acceptance measures it; streaming diarization later |
| Whisper too slow for two channels on a laptop | `WHISPER_MODEL` is configurable; `ANNAHME:` `small` keeps up on current laptops, human acceptance notes the delay |
| People are recorded without knowing | the guide puts consent first; the program prints a reminder at every start |

## ADR needed

One ADR, in its own pull request, as the first task of chain C2. Its number is chosen when it is opened (0039 is
taken by an open pull request). Draft:

> **A call on any platform is captured on the user's computer as two channels.** Context: calls on services we do
> not host cannot be joined by our tap, and a container cannot reach the computer's sound. Decision: a program on
> the computer records the microphone and the system's sound separately and sends them to the STT service
> over two loopback ports opened only by `compose.capture.yaml`. The microphone is the speaker `local`; voices on
> the other channel are numbered `remote:1`, `remote:2` by the configured engine, or for `whisper-local` by
> comparing voice embeddings that stay in memory. Consequences: works with every call service; every sound the
> computer plays is transcribed; no names; two engine sessions. Rejected: a bot joining each service (one
> integration per service, needs the host's consent), a virtual audio driver (installation and manual routing), a
> signed desktop app (developer accounts and an installer), one mixed channel (the own voice could not be told
> apart reliably).
