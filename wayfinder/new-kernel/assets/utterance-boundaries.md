# Utterance boundaries: research

Date: 2026-12-28. Six research agents gathered the findings. This file judges and combines them.

## What was decided

Decided on 2026-12-28, after this research. Where this file says otherwise, this section wins.

- One line per sentence. An unfinished line closes after 3 seconds of silence. Last-resort split at 30 seconds.
- A new optional field `continues` names an earlier line that stopped mid-sentence. This goes beyond the recommendation below, which needed no new field.
- Turn detection waits.

## Read this first: how strong the evidence is

- **No web page was read.** The network blocked github.com, arxiv.org, huggingface.co and most docs sites. Every web fact here comes from a search result summary. Numbers may be wrong or out of date.
- Four claims were searched a second time. That is still summary-level evidence.
- Only the old repository (`reference/cothinker`) was read directly.
- Tags: **[R]** read in local code. **[S]** search summary only. **[S2]** search summary, seen in two separate searches. **[I]** inferred by us.
- Check every number in its source before it becomes a default.

## The question

The speech layer turns audio into lines. Each line has `item`, `status` (`open`, `final`, `cut`), `text`, `t_start`, `t_end`, optional `language`, optional `speaker`. Several lines may be open at once. Plugins see text only.

Two things are open:

1. What unit do we stream while someone speaks?
2. When does a line end?

The constraints: word by word flickers. Whole sentences are slow. A 0.5 s pause is too short to end a line. A fixed 20 s maximum was rejected. Pause length does not show a speaker change. People get talked over and stop mid-sentence.

Already decided, not reopened here: the speech layer only makes lines and later tells voices apart. Naming people, grouping lines into blocks, and the request after the wake phrase belong to plugins.

## What others do

| System | What it streams | How text becomes fixed | When a unit ends | Overlap | Level |
|---|---|---|---|---|---|
| Old speech service, Speechmatics backend | `partial` with the whole text of the turn so far | Vendor finals of a few words, merged | 0.5 s silence, speaker label change, or 20 s | One label per fragment | R |
| Old speech service, Whisper backends | `whisper`: nothing until the end. `whisper-streaming`: agreed words only | Agreement of two passes | 0.5 s or 0.7 s silence | None | R |
| Speechmatics realtime | Replaceable partials, plus finals of a few words | Finals never change. `max_delay` bounds the wait | Silence trigger 0 to 2 s, or the client forces it | Labels or channels; overlap rule not found | S |
| Deepgram Nova-3 | Interim results | `is_final` per stretch of audio | Separate `speech_final` on a pause | Not found | S |
| Deepgram Flux | Updates about every 0.25 s | At end of turn | Model score 0.7, timeout 5 s. An early end can be withdrawn | Not found | S |
| AssemblyAI | One turn, resent whole | Words become fixed inside the open turn | Sentence end plus short silence, else a longer silence. Defaults disagree across pages | One speaker per turn | S2 |
| Soniox | Tokens | Each token has its own final flag | Model emits an end marker; maximum wait 2 s | Speaker per token | S |
| OpenAI Realtime | Deltas, then completed | On completion | Silence 0.5 s, or a model with a maximum wait of 2 to 8 s | Not found | S |
| Gladia | Partials, off by default | Per utterance | Silence 0.05 s, forced end after 5 to 60 s | Not found | S |
| Azure Speech | Changing text, then recognized | A word must recur N times (sample uses 3) | Silence 0.1 to 5 s, or sentence punctuation. Maximum 30 s; the needed silence shrinks near it | "Unknown" speaker at first | S |
| Gemini Live API | Speculative text, then final | On pause or turn end | Configurable silence. Docs warn that low values split natural pauses | No speakers | S |
| Recall.ai, Fireflies, Zoom | One unit per participant, updated under one id | Final replaces partial | "Utterance" not defined publicly | Per participant | S |
| Vexa (open source) | Draft and confirmed segments per speaker | Two matching passes, about every 2 s | Idle 15 s, forced at 30 s | One buffer per speaker | S |
| Attendee, Meetily (open source) | One finished utterance at a time | Not applicable | Silence 3 s and 0.5 s | Per participant; none on mixed | S |
| Jitsi Jigasi with Skynet | Interims and finals per speaker | Rule not found | About one final per 10 s in one log | Per speaker | S |
| whisper_streaming, WhisperLive | Agreed prefix | Common prefix of two passes, or N equal repeats | Buffer trimmed at about 15 s | None | S |

## What they have in common

1. **"This text is fixed" and "this unit is over" are two separate signals.** Almost every realtime API fixes words long before the turn ends. [S]
2. **One unit under one id, resent or replaced, then a final.** This matches our `item` with `open` and `final`. [S]
3. **Silence alone is seen as too blunt.** Newer products add a text or audio judgement. The pattern is: text looks complete, so a short silence is enough; text looks unfinished, so wait longer. [S2 for AssemblyAI, S for the rest]
4. **Everyone keeps a length limit**, usually soft or far away: 30 s, or a silence need that shrinks. Nobody found runs without one. [S]
5. **Speaker change comes from separate tracks where they exist.** No public product or project showed a working answer for overlap in mixed audio. [S, I]
6. **Nobody documents the talked-over, abandoned sentence.** No system has a status like our `cut` for it. [S]
7. **Turn detectors are built for one person talking to one bot.** Their published German numbers disagree widely. [S]

Conversation research agrees with the concern about pauses. Gaps between speakers are often near zero or negative. Pauses inside one person's speech are about as long as gaps between people. In meetings, about half of all speech stretches touch an overlap. About 7 % of segments in one meeting corpus were interrupted, and most of those had no overlap at the break. [S]

## What the old speech service can deliver today [R]

This matters because the test build takes live speech from it.

- **Speechmatics backend.** `partial`: the whole text of the turn so far, with `turn_id` and `partial_seq`. `final`: one merged utterance. It flushes on 0.5 s silence (`--eou-silence`), on a speaker label change, or after 20 s (`--max-utt`). It gives `t_start` and `t_end` on the audio clock. Punctuation is in the text. One fixed language per run (`de` by default). `max_delay` is 2.0 s; a code comment says this was measured to lower the error rate.
- The partial does not mark where fixed words end and the changing tail begins.
- Fragments are joined with a plain space. A full stop can arrive as its own message, so text like `Satz .` is possible.
- **Whisper backends.** `whisper` sends only finals, cut at 0.5 s silence. `whisper-streaming` sends the agreed words as partials and a final after 0.7 s silence. Speech times were only seen in the Speechmatics backend.
- An optional `thought_end` event scores each final with an audio model. It only logs. The benchmark report the code names (`docs/bench-thought-end.md`) is **not in the submodule**, so there are no local accuracy numbers.

So the service already ends its finals on exactly the two rules that were rejected: 0.5 s and 20 s. The new speech layer must not take those finals as line ends. It can take them as "this piece of text is now fixed".

## Options

**A. Pause lines.** A line ends after a fixed silence. This is what the old service does.
- Simple, and works with any backend.
- Short silence cuts thinking pauses. Long silence makes every `final` late. A monologue never ends without a cap.

**B. Sentence lines with a pause check.** A line is about one sentence of one voice. A confirmed sentence end makes it `final`. A pause only starts a check.
- Needs only text, so it also works for played-back text.
- Depends on the punctuation of the speech recognition. German quality is not measured.

**C. B plus a turn detection model.** At the pause check, an audio model says whether the speaker sounds finished.
- May shorten the wait and catch unfinished sentences that happen to carry a full stop.
- A new model to run. German accuracy is disputed. Not built for meetings. Cannot run on played-back text.

**D. Let the vendor decide.** Use the semantic end-of-turn of one speech API.
- Least work.
- Ties the meaning of a line to one vendor. Not available for Whisper or played-back text. Tuned for bots. One vendor is reported to be removing such modes. [S]

## Recommendation: B now, C later as an extra signal

### The rules

1. **Stream the open line whole.** Its text is a fixed front part plus a tail that may still change. The front part is what the recogniser has fixed: vendor finals, or words that two passes agree on.
2. **A sentence end makes a line `final`.** When the fixed text holds a sentence-ending mark and a few more fixed words follow it, the text up to the mark becomes `final`. The rest moves to a new open line.
3. **A pause only starts a check.** If the fixed text ends with a sentence mark, a short further silence makes it `final`. If not, the line stays open.
4. **A long silence ends an unfinished line.** It becomes `final` with the text as spoken. No punctuation is added.
5. **Other voices never close a line.** With one track per person, each track has its own open line. Overlap is two open lines.
6. **A soft limit catches lines with no sentence mark.** Past a target length, a comma or a short pause is enough to split. A far last resort splits at a word boundary. Both produce `final`.

### Judgement of the four ideas

- **A thinking pause only triggers a check.** Adopt. Three vendors do this in some form. It is the only rule found that keeps thinking pauses and still ends finished sentences fast.
- **Another person's speech never closes a line on a separate track.** Adopt. It removes overlap detection for the first audio source. It fails if tracks leak into each other; that is untested.
- **In a monologue, finished sentences become final one by one.** Adopt. One paper reports better segmentation from this than from pause-based cuts, for dictation. [S] It is why no short maximum is needed.
- **Early stable words with a replaceable tail.** Adopt as behaviour. Do not add a field for it in the first build.

### Simple rule or turn detection

The simple rule is enough for the first test build:

- It works on text. The test build also runs on played-back text, where an audio model cannot work.
- The published German numbers for the best-known open audio model conflict: about 96 % accuracy in its own report, against a much worse score in a competitor's benchmark. [S]
- These models answer "may the bot speak now". We ask "is this line over". A wrong answer costs us little: a line splits early or closes late. The words stay right.

Add turn detection later, and only as one more input to the pause check. First measure it on our own German meeting audio.

### Do the fields or statuses change?

**No field changes. No new status.** Three readings need to be agreed:

- **`open`**: resent whole. Text may change, mostly at the end. The text can also get **shorter** in the last version, because rule 2 moves the rest to a new item. `speaker` and `language` may be filled in while open.
- **`final`**: the line is over and the text is the full record of what was heard. "Complete" describes our output, not the speaker's grammar. A sentence that a person broke off is `final`.
- **`cut`**: only when the speech layer itself stopped before it could finish the line: service stopped, connection lost, track gone with an unfixed tail. This keeps today's meaning, including reopening after a restart. Pausing the transcript is not a `cut`: the open line closes as `final` with what was heard.

**Talked over and stopped mid-sentence is `final`, not `cut`.** Four of the six agents proposed `cut`. We reject that:

- The sender did not stop incomplete. The person did. Nothing more will come for this item, and nothing can be reopened.
- "Unfinished" would be a guess from text. A status should not rest on a guess.
- Plugins can already see it: the text has no closing mark and a gap follows.

One possible later addition, not needed now and needing approval: a count of leading characters that will not change while the line is open.

### Starting numbers

| Setting | Start | Basis |
|---|---|---|
| Pause that starts a check | 0.5 s | Existing vendor trigger in the old service [R]. As a trigger only |
| Extra silence after a sentence mark | 0.7 s | Guess. Old Whisper path uses 0.7 s [R] |
| Fixed words needed after a sentence mark | 3 | Measured elsewhere: a punctuation study used 3 to 4 words of lookahead [S] |
| Silence that ends an unfinished line | 3.0 s | Guess. Same as fallback defaults of two bot frameworks [S]. One study merged turns best at 1.5 s, offline, English [S2] |
| Soft length target | 15 s | Guess |
| Last-resort split | 30 s | Guess. Two systems use 30 s [S] |
| Resend rate of an open line | at most 4 per second | Old practice [R] |
| Tail counts as fixed | unchanged in 2 updates | Measured elsewhere as a method (two-pass agreement) [S] |
| Vendor `max_delay` | 2.0 s | Measured in the old project, per code comment [R] |

The last-resort split is a length limit. A fixed 20 s rule was rejected, so this needs a human decision. It differs in that it is far away and fires only when no sentence mark, comma or pause appears at all.

### What the test build needs

- An adapter that reads the old service's `final` as fixed text and its `partial` as the tail, and then applies the rules above.
- Either raise `--max-utt` out of the way, or have the adapter ignore the service's utterance borders.
- Tolerance for a space before a full stop.
- The fixed front part must be worked out by comparing successive partials, since the service does not mark it.

## The six cases

| Case | One track per person | Mixed recording |
|---|---|---|
| Thinking pause of 2 s | No sentence mark: the line stays open and goes on. With a sentence mark: that sentence is `final` after 0.7 s and the rest is a new line | Same |
| Long monologue without a pause | Each sentence becomes `final` a few words after its end. Only the current sentence is open | Same |
| B talks over A, A stops mid-sentence | Two open lines. A's line ends as `final` after 3 s of A's silence, text as spoken. If A resumes sooner, the same line goes on | Recognisers tend to keep one voice and drop words [S]. The voice change closes A's line as `final` |
| Short "mhm" during A's speech | Its own short line on B's track. A's line is untouched. Lines can finish out of `t_start` order | May be lost or glued into A's text. Untested |
| One voice changes | Does not happen | When the voice id of fixed words changes, the line becomes `final` and a new one opens. The id may come late, so a line may be open without it. A `final` line without an id is better than one with a wrong id |
| "Hey Robo", pause, request | Short pause and no full stop: one line. Otherwise two lines. The plugin keeps its own window open after the wake phrase and must accept both | Same |

Note on the wake phrase: the plugin can react to an `open` line. It should wait until the phrase has survived two updates.

## What remains unknown, and how to test it

| Unknown | Test |
|---|---|
| Does the recogniser put a full stop before thinking pauses in German? This would split lines early | Play recorded German meetings through the old service. Mark 50 pauses over 1 s by hand. Count false sentence ends |
| How late is `final`? | Same replay. Measure time from the last word of a sentence to its `final`. Compare with the 1 s display budget and plugin needs |
| How often does the fixed front part still change? | Count changes behind the front part per 100 lines |
| Is 3.0 s right for unfinished lines? | Replay with 1.5, 2, 3 and 4 s. Count lines that end mid-thought and lines that stay open too long |
| How often does the soft limit fire? | Count per hour of meeting. If it is rare, the last resort is harmless |
| Do Jitsi tracks leak into each other? Does silence suppression break pause timing? | Record a real call with two people talking at once. Check each track's lines |
| German and English in one meeting | The old service runs one fixed language. Test a mixed recording. Per-line `language` may stay empty at first |
| Any turn detector on German meetings | Find the missing benchmark report. Otherwise score recorded pauses with the model and compare with the hand marks |
| Mixed recording: voice ids, overlap, "mhm" | Later, with a streaming voice separation model. Published error rates are 16 to 22 % on English meetings [S] |

Contradictions between sources that we could not settle:

- Speechmatics `max_delay` default: 4 s or 1.0 s. Its silence trigger default: off or on.
- AssemblyAI confidence default: 0.4 or 0.7. Maximum silence: 1000, 1280 or 1536 ms.
- Azure silence default: 500, 650 or 700 ms. German support for its punctuation mode: not confirmed.
- Smart Turn in German: very good or poor, depending on who measured.
- Pauses inside one speaker's talk: longer or shorter than gaps between speakers.
- Silero VAD licence: MIT or non-commercial.

## Sources

Read in local code [R], paths under `reference/cothinker`:

- `shared/utterance.py`, `shared/speechmatics.py`
- `stt/fundusapps/stt_server/events.py`, `args.py`, `backends/speechmatics_rt_backend.py`, `backends/whisper_backend.py`, `backends/whisper_streaming_backend.py`
- `gateway/segmenter.py`, `gateway/thought_end*.py`

Search summary, seen twice [S2]:

- Speechmatics sentence-end flag on punctuation; punctuation can arrive one message late: https://docs.speechmatics.com/rt-api-ref , https://gitlab.freedesktop.org/gstreamer/gst-plugins-rs/-/merge_requests/1909
- AssemblyAI turn detection: https://www.assemblyai.com/docs/streaming/turn-detection
- Turn merging across pauses up to 1.5 s: https://www.nature.com/articles/s41598-025-24381-1
- Azure segmentation strategy values: https://learn.microsoft.com/en-us/azure/ai-services/speech-service/how-to-recognize-speech

Search summary only [S]:

- Speechmatics: https://docs.speechmatics.com/speech-to-text/realtime/output , https://docs.speechmatics.com/speech-to-text/realtime/turn-detection , https://docs.speechmatics.com/speech-to-text/realtime/realtime-diarization
- Deepgram: https://developers.deepgram.com/docs/understand-endpointing-interim-results , https://developers.deepgram.com/docs/flux/configuration
- Soniox: https://soniox.com/docs/stt/rt/endpoint-detection
- OpenAI: https://developers.openai.com/api/docs/guides/realtime-vad
- Gladia: https://docs.gladia.io/chapters/live-stt/features/endpointing
- Azure: https://learn.microsoft.com/en-us/azure/ai-services/speech-service/captioning-concepts , https://docs.azure.cn/en-us/ai-services/speech-service/known-issues
- Gemini: https://ai.google.dev/gemini-api/docs/live-api/live-transcribe
- Recall.ai, Fireflies, Zoom: https://docs.recall.ai/docs/bot-real-time-transcription , https://docs.fireflies.ai/realtime-api/event-schema , https://developers.zoom.us/docs/rtms/event-reference/
- Vexa: https://docs.vexa.ai/configuration , https://github.com/Vexa-ai/vexa/issues/1782
- Attendee, Meetily: https://docs.attendee.dev/guides/transcription , https://github.com/Zackriya-Solutions/meetily/pull/836
- Jitsi: https://github.com/jitsi/skynet/blob/master/docs/streaming_whisper_module.md , https://github.com/jitsi/jigasi/pull/650
- Two-pass agreement: https://arxiv.org/pdf/2307.14743 , https://github.com/ufal/whisper_streaming , https://github.com/collabora/WhisperLive/blob/main/whisper_live/server.py
- Sentence-wise emission: https://arxiv.org/pdf/2301.03819
- Punctuation lookahead: https://www.isca-archive.org/interspeech_2023/polacek23_interspeech.pdf
- Caption stability study: https://research.google/blog/modeling-and-improving-text-stability-in-live-captions/
- Turn detectors: https://huggingface.co/pipecat-ai/smart-turn-v3 , https://docs.pipecat.ai/server/utilities/smart-turn , https://docs.livekit.io/agents/logic/turns/turn-detector/ , https://livekit.com/benchmarks/eot-bench , https://arxiv.org/pdf/2610.20172
- Conversation research: https://www.diva-portal.org/smash/get/diva2:388247/FULLTEXT01.pdf , https://www.science.org/doi/10.1126/sciadv.adf3197 , https://www.isca-archive.org/eurospeech_2001/shriberg01_eurospeech.pdf , https://www.isca-archive.org/interspeech_2016/eecke16_interspeech.pdf
- Mixed audio and voice separation: https://arxiv.org/pdf/2603.22709 , https://huggingface.co/nvidia/diar_streaming_sortformer_4spk-v2 , https://arxiv.org/pdf/2611.12246 , https://diart.readthedocs.io/en/stable/autoapi/diart/index.html

Inferred [I]: the recommendation itself, the reading of `final` and `cut`, all rows marked "Guess", and the mixed-recording column of the case table.
