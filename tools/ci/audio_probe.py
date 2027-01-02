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
