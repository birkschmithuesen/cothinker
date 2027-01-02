# pegeltest — phone mic level and room-layout test pages

Static pages and audio worklets (no dependencies) used to test a phone's microphone input level
(dBFS) and the "move closer to the mouth" rule, plus two room-layout test screens.

- `worklet.js` — mic level test: capture worklet (audio thread). It posts raw input buffers to the
  main thread; all analysis happens there.
- `closer-warning.js` — the "move closer" hint rule: a pure module that decides from the speech
  level, the noise floor and the speaking state whether the hint would fire (thresholds SNR /
  hold / hide). It takes its speaking state from the energy VAD in
  `surfaces/inscribe_workshop/static/vad.js`.
- `warn-worklet.js` — capture worklet for re-testing that rule: it posts a level message about every
  100 ms (`{db, floor, speaking, dtMs}`) for `closer-warning.js` to consume. It imports `./vad.js`,
  which is not shipped in this folder; serve a copy of
  `surfaces/inscribe_workshop/static/vad.js` next to it.
- `room.html` and `room-test-cross.html` — room test screens ("room - one screen" and "Room test:
  one screen"), one static page each.
- `scripts/pegeltest-replay.py` replays a recorded WAV through a Python port of the
  `closer-warning.js` rule (`--closer-snr-db`, `--closer-hold-s`).
- Capture constraints for a level test should match the table mic page
  (`surfaces/inscribe_workshop/static/table.js`): echoCancellation, noiseSuppression and
  autoGainControl all `false`. These are requests only; record what the browser reports, because
  Safari/iOS does not support `autoGainControl` (MDN).
- Mic sensitivity differs per phone model: measure each model in use, or set the threshold relative
  to the phone's own near-mouth level.

Serve over https (getUserMedia needs a secure origin). Anything recorded this way is measurement
data of a person's voice: record only voices that agreed to it, and delete it with the server wipe.
