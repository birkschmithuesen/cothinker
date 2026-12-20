# Speech-to-text (Speechmatics realtime)

This page records the measured defaults of the Speechmatics realtime path
(`shared/speechmatics.py`, `shared/stt.py`, and the `speechmatics-rt` server in
`stt/fundusapps/stt_server`) and why they are what they are.

## Speechmatics defaults

| Setting | Default | Why |
|---|---|---|
| `max_delay` | 2.0 s | On the 26.10. meeting audio, 2.0 s cut the word error rate against batch transcription from 0.098 to 0.076. |
| `max_speakers` | 10 | With `prefer_current_speaker` off, name attribution rose from 0.943 to 0.971. |
| `prefer_current_speaker` | off | Fewer speaker confusions on meeting audio (0.037 to 0.021). |
| end-of-utterance silence (`eou_silence`) | 1.0 s | See below. |

The same values apply on every path: `--max-delay` / `--eou-silence` of the
server, the `SpeechmaticsStream` constructor, and `SttConfig`.

## End-of-utterance silence: 1.0 s

`eou_silence` is the Speechmatics `end_of_utterance_silence_trigger`: how long
the speaker must be silent before the utterance is closed and the collected
final is released. Too short cuts a sentence at a hesitation; too long merges
sentences and delays the final.

Measured on real German meeting speech over a self-hosted Jitsi (one speaker,
about 5 minutes of content, 92 in-sentence pauses, 22 sentence ends; word
timings from an offline Whisper model):

| eou_silence | in-sentence cuts | sentence ends merged | median latency after sentence end |
|---|---|---|---|
| 0.5 s (former default) | 15/92 (16 %) | 0/22 | 0.5 s |
| 0.8 s | 5/92 (5 %) | 2/22 | 0.8 s |
| 1.0 s | 2/92 (2 %) | 6/22 | 1.0 s |
| 2.0 s | 0/92 | 10/22 | 2.0 s (mean 7 s) |

1.0 s is the best trade-off: it removes almost all in-sentence cuts at a
latency of one second.

The segmentation baseline in `demo/acceptance/baseline.yaml`
(`seg-baseline-2026-11-28`) agrees: of eou 0.5, 1.0 and 2.0 s, with
`max_delay` 2.0 s and two repeats, it chose `eou=1.0` and records it as
`stt.eou_silence`. At 0.5 s the boundary error exceeded the accepted bound.

## Utterance hold after an end of utterance

Call audio per track can carry zero-sample runs inside speech (no packets):
on one measured track 12 per voiced minute, p50 0.58 s, p90 1.90 s
(`gap_profiles` in `demo/acceptance/baseline.yaml`). A run of `eou_silence`
or more fires an `EndOfUtterance` in the middle of a sentence. So
`shared/utterance.py` does not flush on an end of utterance whose text lacks
sentence punctuation (`. ? ! …`): it holds it for `DEFAULT_HOLD_S` = 1.9 s
(constructor argument `hold_s`; 0 restores flush-on-every-EOU) and merges a
continuation from the same speaker. A speaker change, the timeout, or a close
or stream end flushes the held text; a sentence-final utterance flushes at
once. The cost: a finished utterance without final punctuation appears up to
1.9 s later. The 1.9 s is the p90 gap, which covers the 0.9 s of that gap
left after a 1.0 s EOU plus about a second of confirmation latency.

## Refusal rule: eou_silence must be shorter than max_delay

At eou = `max_delay` = 2.0 s no final was triggered by an end of utterance at
all in the measurement above. Finals arrived only through the 20 s
max-utterance flush, one of them 290 s late. The cause is not proven, but the
configuration is useless, so it is refused:

- `python -m fundusapps.stt_server ... speechmatics-rt` exits with a usage
  error when `--eou-silence >= --max-delay`.
- `SpeechmaticsRtBackend`, `SpeechmaticsStream`, `sm_config` and
  `open_stt` (in-process transport) raise `ValueError` for the same
  condition. Equality is refused too.

## Debug log

Every `EndOfUtterance` message from Speechmatics is logged at debug level by
the `shared.speechmatics` logger, with a UTC timestamp and the span Speechmatics
reports:

```
EndOfUtterance at 2026-12-20T10:15:42.123+00:00: start_time=12.4 end_time=13.4
```

Enable it with debug logging for that logger to see whether and when end of
utterance fires during a measurement.
