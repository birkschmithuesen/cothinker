# Audio capture on macOS and Windows (#374) — measurements

Numbers and quotes only; measured 2027-01-02 on `origin/main` c7b5dd27b unless a line names another
source. Every external source is pinned to the commit or page read. Anything not listed here is not
measured and must be written as `ANNAHME:` in the spec/plan.

## M1 — Today's STT input (this repository)

- M1.1 `stt/fundusapps/stt_server/pcm_source.py:1-12`: `PcmTcpSource` takes raw little-endian int16 PCM
  at the configured rate over TCP, "Selected with `--audio_devices tcp:127.0.0.1:5053`. Loopback only".
  `parse_tcp_device` raises for any host outside `{"127.0.0.1", "localhost", "::1"}` (`:21`, `:33-34`).
- M1.2 `pcm_source.py` `start()` calls `srv.listen(1)`: one client at a time; a new client bumps
  `epoch_generation` (the recognizer re-anchors its clock); a partial block at disconnect is dropped.
- M1.3 `stt/fundusapps/stt_server/args.py:76`: `--audio_devices` takes `nargs='+'`; `sr.py:540-562` groups
  recognizers by (device, sample rate) and opens one source per group; `recognizer_id = channel if
  channel else str(j)`. So two `tcp:` devices give two sources and two recognizers (ids `0`, `1`).
  `--channels` choices are only `left right regie audience` (`args.py:115-118`).
- M1.4 `deploy/stt_engine.py:36-38`: `PCM_INPUT = "tcp:127.0.0.1:5053"` — the Docker stack's STT service
  listens on the CONTAINER's loopback. `compose.yaml` `stt:` service (`:44-64`) publishes no port.
  Consequence: a native capture helper on the host (macOS/Windows) cannot reach this input without a
  change to the stack (port publish + non-loopback bind, or another ingress).
- M1.5 `stt/fundusapps/bbb_tap/feed_wav.py:1-30`: streams a 16 kHz mono 16-bit WAV into `tcp:` in real
  time (`--speed` for tests, `--lead-silence`). This is the existing fixture-replay path.
- M1.6 `stt/fundusapps/bbb_tap/speaker_attribution.py:1-20`: per-track energy attribution exists for the
  Jitsi/BBB tap only (every participant on its own track). Speechmatics diarization labels ride in
  `recognizer_id` (`stt/fundusapps/stt_server/backends/speechmatics_rt_backend.py:16`).
- M1.7 `docs/first-real-meeting.md:83-88`: "The repository does not ship a capture of an external call
  service (Zoom, Teams, Meet) or of a Mac's system audio. ... routing a call's output into such a device
  is your own audio setup and outside this repository."
- M1.8 `stt/requirements-vserver.txt:8` lists `sounddevice`; `sr.py:11` imports it (PortAudio).
- M1.9 ADR 0028 (`docs/adr/0028-open-stt-engine-seam.md:29-30`): shipped engines `replay` (default),
  `speechmatics-eu` (realtime, EU endpoint), `whisper-local`.
- M1.10 `ROADMAP.md` Milestone 1 row 1 (#374, open) proof: "transcript lines from a local and a remote
  speaker on two platforms"; row 2 (#11, partial) "Speaker names out of the box (voice print /
  per-participant tracks)". Issue #11 says diarization "needs more compute than is currently budgeted".
- M1.11 Issue #374 maintainer comment 2027-01-02: "Speaker recognition for the remote channel is part of
  the scope (the call mix carries several remote voices)."
- M1.12 `git ls-files | grep -E '\.(wav|flac)$' | wc -l` = 0: the repository tracks no audio fixture.
  Binary files are gated by `publish/binaries-checked.txt`; any recorded fixture needs a licence/consent
  line (invented or synthetic voices only, AGENTS.md rule 7).

## M2 — Kernel fork (branch `kernel-fork` @ 4cb8c369a, orphan snapshot)

- M2.1 `GLOSSARY.md:85-87` "Speech layer: The program beside the kernel that turns sound into utterances
  before any plugin sees them. It alone touches sound, and only the kernel can pause it. _Avoid_: STT
  module". `:89-91` "Meeting audio" (saved by the speech layer on request). `:93-95` "Utterance: One
  stretch of speech by one voice, as text".
- M2.2 `speech/playback/plugin.json`: reference shape. Output `utterance` = object with required
  `text, t_start, t_end`, optional `language` (enum de/en), `speaker` ("Opaque ID of the voice, never a
  name"), `continues`. `inputs: []`, `needs_time: true`, `permissions: []`, `configuration.file`.
- M2.3 `speech/playback/src/playback/messages.py`: kernel->program messages `start, rejected, time,
  ended, stop, pause, resume` (pydantic `TypedDict`s, `extra="forbid"`).
- M2.4 PR #483 (open) = ADR 0039 "the kernel lives in this repository and changes only with the kernel
  maintainer's approval" (files `docs/adr/0039-...md`, `docs/adr/README.md`). PR #484 (open) = CI job
  `meet-dev`, rule 14, `tests/meet_dev_gate.txt` (the file is NOT on main yet).

## M3 — Platform APIs (primary docs)

- M3.1 Windows WASAPI loopback: MicrosoftDocs/win32 `desktop-src/CoreAudio/loopback-recording.md`
  (ms.date 04/16/2025): capture from a RENDER endpoint with `AUDCLNT_STREAMFLAGS_LOOPBACK`; shared mode
  only; event-driven loopback supported from Windows 10 1703.
- M3.2 Windows process loopback: MicrosoftDocs/sdk-api `ne-audioclientactivationparams-audioclient_
  activation_type.md`: `AUDIOCLIENT_ACTIVATION_TYPE_PROCESS_LOOPBACK` includes or excludes one process
  tree; `req.target-min-winverclnt: Windows 10 Build 20348`. Sample: microsoft/Windows-classic-samples
  `Samples/ApplicationLoopback/README.md` ("capturing all system audio *except* those from the specified
  process").
- M3.3 macOS Core Audio process taps (macOS 14.4+): insidegui/AudioCap @ 6f609e8 README:7-37
  (`CATapDescription`, `AudioHardwareCreateProcessTap`, aggregate device with `kAudioAggregateDeviceTapListKey`,
  `NSAudioCaptureUsageDescription`; ":25 There's no public API to request audio recording permission or
  to check if the app has that permission"). Apple doc pages could not be fetched from this host
  (egress); cite them by name, mark URLs as not re-fetched.

## M4 — OSS candidates (GitHub API, 2027-01-02)

| Repo | Licence | Last push | Stars | Pinned ref | Relevant fact |
|---|---|---|---|---|---|
| RustAudio/cpal | Apache-2.0 | 2027-01-02 | 4082 | f17bff0e | CHANGELOG:12 `build_loopback_stream()` (Unreleased); :441 (0.17.0, 2025-12-20) "CoreAudio: Support for loopback recording ... on macOS > 14.6"; `src/host/coreaudio/macos/loopback.rs` uses `CATapDescription` + `AudioHardwareCreateProcessTap` (:14-16, :94-113); WASAPI loopback :98 |
| doom-fish/screencapturekit-rs | Apache-2.0 | 2026-12-28 | 252 | — | ScreenCaptureKit bindings incl. audio |
| bastibe/SoundCard (PyPI soundcard 0.4.6) | BSD-3-Clause | 2026-06-17 | 770 | a5cc7156 | README.rst: Windows loopback since 2018-07-17; macOS = CoreAudio devices, no tap |
| s0d3s/PyAudioWPatch 0.2.12 (fourth version part: 9) | Apache-2.0 | 2026-11-26 | 252 | de70a7f0 | "Windows WASAPI loopback fork of PyAudio/PortAudio" |
| spatialaudio/python-sounddevice 0.5.6 | MIT | 2026-12-26 | 1297 | — | already a dependency (M1.8) |
| pyobjc-framework-CoreAudio 13.1 | MIT (PyPI) | 2027-01-01 | — | c6ef727c | `_metadata.py` names `AudioHardwareCreateProcessTap` (1x), `CATapDescription` (10x) |
| ExistentialAudio/BlackHole | GPL-3.0 (+ §13 AGPL combination clause) | 2026-12-15 | 20256 | fd80bb03 | virtual driver, installer/brew; README:129 "A license is required for all non-GPLv3 projects" |
| mackron/miniaudio | Unlicense OR MIT-0 | 2026-11-24 | 7865 | — | C single file |
| PortAudio/portaudio | MIT-style | 2026-12-10 | 2167 | — | underlies sounddevice |
| insidegui/AudioCap | BSD-2-Clause | 2025-08-07 | 517 | 6f609e8 | sample code, private TCC API |
| Zackriya-Solutions/meetily | MIT | 2026-12-30 | 33970 | 7591fb68 | Tauri app; `frontend/src-tauri/src/audio/capture/core_audio.rs:17,91` uses `cidre` `TapDesc::with_mono_global_tap_excluding_processes` |
| fastrepl/anarlog (ex hyprnote) | MIT | 2027-01-02 | 15609 | 625e966d | `crates/audio-actual/Cargo.toml`: `cpal`, `cidre` (macOS), `wasapi` (Windows) |
| obsproject/obs-studio | GPL-2.0 | 2027-01-01 | 82229 | — | GPL-2.0-only is not AGPL-3.0 compatible ANNAHME: check whether "or later" applies |
| makeusabrew/audiotee | MIT (README:175-177; GitHub API reports no licence file) | 2026-03-31 | 96 | 56ac9543 | Swift CLI, Core Audio taps, raw PCM to stdout for a parent process (README:13-17, :31); "macOS 14.2 or later" (:25); permission prompt on first record, iTerm may not prompt (:161) |
| Mnpn/Azayaka | no licence | 2025-08-26 | 770 | — | no licence = not usable |
| pyannote/pyannote-audio 4.2.0 | MIT | 2026-12-03 | 10947 | 8edacbbf | diarization; models on HF |
| k2-fsa/sherpa-onnx 2.0.4 | Apache-2.0 | 2027-01-02 | 17100 | d653c6fe | offline diarization, `python-api-examples/offline-speaker-diarization.py:10-21` (pyannote segmentation 3.0 ONNX + embedding model) |
| juanmc2005/diart | MIT | 2026-06-19 | 2053 | — | streaming diarization on pyannote |

## M5 — CI runners (actions/runner-images @ 3d847565)

- M5.1 `images/macos/scripts/build/configure-tccdb-macos.sh` (sha ff6c2dec): pre-grants
  `kTCCServiceMicrophone` and `kTCCServiceScreenCapture` to runner binaries (`:30-39`, `:78-88`);
  `grep -c -i audiocapture` = 0, i.e. no pre-grant for the audio-capture (process tap) permission.
- M5.2 `images/macos/macos-15-arm64-Readme.md`: macOS 15.8.3, image 20261215.0602.1.
  `images/windows/Windows2025-Readme.md`: 10.0.26100, image 20261213.363.1. Neither readme lists an
  audio/virtual sound device (grep `audio|sound` = 0 hits). ANNAHME: hosted Windows runners have no render
  endpoint, so WASAPI loopback cannot open there without a virtual device — a CI probe must measure it.

## M6 — This host

- M6.1 No `cargo`, `rustc`, `swift` on this planning host (`which` empty). No macOS/Windows. Everything native is
  built and run only on GitHub-hosted runners or a human's laptop.

## M7 — macOS capture from Python (read 2027-01-02)

- M7.1 ronaldoussoren/pyobjc @ c6ef727c, `pyobjc-framework-CoreAudio/PyObjCTest/test_audiohardwaretapping.py`:
  `@min_os_level("14.2")` for `AudioHardwareCreateProcessTap` (second argument is an out parameter) and
  `AudioHardwareDestroyProcessTap`. `Lib/CoreAudio/_metadata.py:252-256, 375-380` also lists
  `AudioHardwareCreateAggregateDevice` and its destroy call. PyPI 13.1: Python >= 3.11, wheels cp311-cp315
  universal2.
- M7.2 Minimum macOS, three sources: pyobjc 14.2 (M7.1); makeusabrew/audiotee @ 56ac9543 README:25 "macOS
  14.2 or later"; cpal @ f17bff0e CHANGELOG:441 "macOS > 14.6". M3.3 (AudioCap) says 14.4.
- M7.3 cpal @ f17bff0e `src/host/coreaudio/macos/loopback.rs`: global tap plus a private aggregate device with
  tap list, drift compensation and auto-start; CHANGELOG:332-335 fixes "loopback capture returning silence due
  to disabled tap auto-start".
- M7.4 bastibe/SoundCard PR #196 (open, head 3e95bc69, updated 2026-11-25): the same construction (global
  stereo tap, empty exclude list, private aggregate device without a sub-device) in Python, read through
  SoundCard's ordinary recorder; public calls only; gate `mac_ver >= (14, 2)`; sets tap auto-start to NO.
- M7.5 Permission: audiotee README:161: a terminal prompts on first use, iTerm may not; without the
  permission it "runs but never records anything" (silence, no error). AudioCap @ 6f609e8
  `AudioRecordingPermission.swift`: asking or reading that permission needs private API behind a build flag;
  capturing does not.
- M7.6 m96-chan/ProcTap @ 69c7ea7a (MIT) says unsigned programs are blocked and ships a signed helper. The
  error it quotes, 2003332927, is 0x77686F3F = `'who?'` (unknown property), not a permission error. It also
  reports problems with PyObjC IOProc callbacks.
- M7.7 SoundCard @ a5cc7156 `soundcard/coreaudio.py`: devices are listed live from Core Audio and matched by
  `AudioObjectID` (`:75-105`); the recorder uses an AudioUnit input callback and its own resampler
  (`:775-857`); `record()` waits without a time limit when no callback arrives (`:850-852`).

## M8 — Windows capture from Python

- M8.1 SoundCard 0.4.6 (BSD-3-Clause), one `py3-none-any` wheel. `mediafoundation.py` `_record_chunk`:
  returns zeros for the time in which a loopback device sends no packets. Issue #168 (open): loopback zeros on
  one laptop with 0.4.2.
- M8.2 PyAudioWPatch 0.2.12 (fourth version part: 9) (Apache-2.0): one wheel per CPython cp39-cp315, win32 and win_amd64, no arm64.
- M8.3 LABSN/sound-ci-helpers @ 55846af113d30a2e6aa99be178b41a59ea92c759 (BSD-3-Clause, push 2026-12-29)
  installs VB-CABLE on Windows runners. Its own test workflow records a played tone through SoundCard loopback
  and asserts a level > 0.01 on windows-2025 and windows-2022 x64, and through the default input. Comment there:
  "Not on ARM64, where soundcard crashes". For macOS it lists recording as not set up.
- M8.4 MicrosoftDocs/win32 `loopback-recording.md`: loopback is the mix of everything on the render endpoint.
- M8.5 MicrosoftDocs/sdk-api `nn-audioclient-iacousticechocancellationcontrol.md`: control over the echo
  cancellation reference from Windows build 22621; depends on the endpoint (`E_NOINTERFACE`).

## M9 — Hosted runners, permissions (actions/runner-images @ 3d847565)

- M9.1 macOS images: macos-15 and macos-26; none with macOS 14.
- M9.2 `images/macos/scripts/build/configure-tccdb-macos.sh` inserts permission rows with sqlite into the
  system and the user TCC database; the responsible process on a hosted runner is
  `/opt/hca/hosted-compute-agent`. Microphone and screen capture are granted to it; there is no
  `kTCCServiceAudioCapture` row (M5.1).

## M10 — Telling remote voices apart on the CPU

- M10.1 sherpa-onnx 2.0.4 (PyPI, built from b8291d8e, 2026-12-09) has `OfflineSpeakerDiarization` and
  `SpeakerEmbeddingExtractor`; wheels cp311-cp315 for manylinux x86_64/aarch64, macOS, win_amd64, win_arm64. It
  does NOT have `OnlineSpeakerDiarization`: that class came with PR #4561 on 2026-12-21 and is in no release or
  published Python wheel (nightly archives hold C++ libraries only).
- M10.2 Models: `wespeaker_en_voxceleb_resnet34_LM.onnx`, 26,530,589 bytes, release tag
  `speaker-recongition-models` (spelled so), sha256 as published by GitHub and as downloaded:
  `ce2c5db3fb2c438f1d58de35577c951bc27ea0d41ef74968de4a480a1a59e39b`; licence CC-BY-4.0 (follows VoxCeleb).
  `sherpa-onnx-pyannote-segmentation-3-0/model.onnx` (MIT). No access request or token needed for either.
- M10.3 Accuracy, clean synthetic voices (Kokoro), eight lines per case, four cases (female+male, two female,
  two male, three voices). One embedding per line, matched with the voices so far: 32 of 32 lines right at
  similarity 0.5 and at 0.6; all four cases collapse into one voice at 0.3, two of four at 0.4. Same voice
  >= 0.73, different voices <= 0.51 (lines of at least 1 s). Offline diarization (pyannote + the same
  embedding, cluster threshold 0.5) over the whole case: all lines right in one of four cases.
- M10.4 Cost: 0.10-0.12 CPU seconds per second of speech for the embedding, 2 threads, on a busy 8-core x86 host.
- M10.5 The planned code, run in a scratch copy: real STT server, faster-whisper `tiny` int8 on the CPU, the
  model of M10.2, both channels of the synthetic call over two `tcp:` inputs in real time: 8 of 8 lines
  transcribed, labels `local`, `remote:1`, `remote:2`, each voice one label throughout.
- M10.6 Streaming alternative: Nemotron-3 diarization int8 ONNX, 67,813,246 bytes, licence tag `openmdw-1.1`
  (text not read), at most 8 speakers. Not measured (M10.1).

## M11 — Echo: call sound from the loudspeaker in the microphone

Simulated room (40 ms delay, 0.4 s reverberation), 24 s, blocks of 128 ms. "Echo" = share of echo-only blocks
silenced; "alone"/"both" = share of blocks with the local person kept while speaking alone / over the call.

| Case | Energy gate, mic < 0.5 x call | Correlation gate, threshold 0.4 |
|---|---|---|
| Loudspeaker, normal microphone | echo 1.00, alone 1.00, both 0.71 | echo 0.93, alone 1.00, both 1.00 |
| Loudspeaker, loud echo | echo 0.41, alone 1.00, both 0.95 | echo 1.00, alone 1.00, both 0.78 |
| Loudspeaker, quiet microphone | echo 1.00, alone 0.95, both 0.00 | echo 0.96, alone 1.00, both 1.00 |
| Headset, quiet microphone | alone 0.95, both 0.00 | alone 1.00, both 1.00 |

Cost of the correlation gate: 0.010-0.012 CPU seconds per second of audio (numpy).

## M12 — This repository, further facts

- M12.1 `stt/fundusapps/stt_server/sr.py:21, 536-563`: a channel name outside `_CHANNEL_IDX` gives a mono source
  and becomes the `recognizer_id`; only the `--channels` choices keep `local`/`remote` out.
- M12.2 `backends/speechmatics_rt_backend.py:138-167`: the session's label (`S1`) replaces the channel in
  `recognizer_id` and `speaker`. Two sessions both begin at `S1`, so two channels would share one speaker.
- M12.3 `gateway/consumer.py:3112-3117` `final_speaker`: `ev.speaker or ev.recognizer_id`.
- M12.4 Compose profiles switch services on and off, not the ports of a service that always runs; a container in
  another service's network namespace (`network_mode: service:stt`) cannot publish ports. Precedent for an
  overlay file: `deploy/ci/compose.fake-llm.yml`.
- M12.5 `modules/` holds agent modules with a `module.toml` (`shared/modules.py`); the existing meeting tap lives
  in `stt/fundusapps/bbb_tap`.
- M12.6 `git show origin/main:tests/meet_dev_gate.txt`: does not exist. PR #484: open.
