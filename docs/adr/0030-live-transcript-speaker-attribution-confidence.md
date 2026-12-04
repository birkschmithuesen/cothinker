# ADR 0030: Live transcript carries the speaker-attribution confidence of each line

- **Status:** proposed
- **Date:** 2026-12-05

## Context

Source: issue #313. A transcript line with a speaker name looks equally certain whether the voice matched clearly or
barely; a wrong attribution stays invisible unless you know the voices. Two measurements exist in the pipeline today:

- The embedding cosine against the enrolled voices (`SpeakerEnrollment.resolve`, `DEFAULT_THRESHOLD = 0.35`). The
  score is computed, compared with the threshold, and thrown away; only the name (or `unbekannt`) leaves.
- The LLM verdict's `confidence` (`apply_llm_verdict`). It is the words `high`, `medium` or `low`, it belongs to a
  whole diarization label rather than a line, and only `high` is applied.

The live-transcript block (issue #181) builds `TranscriptLine` and the in-progress partial from the `utterance` and
`partial` events, which carry a speaker name and no measurement.

## Decision

1. `TranscriptLine` and `TranscriptPartialSnapshot` (and the `transcript:partial` intent) gain two optional,
   additive fields: `speaker_confidence: float | None` and `speaker_source: "embedding" | "label" | None`.
2. `speaker_confidence` carries the embedding cosine of the line's own audio against the best-matching enrolled
   voice, exactly as measured, unrounded and not rescaled. It is `None` whenever no cosine was measured for that
   line: no enrollment, no audio span, no embedding answer, a line split into several speaker turns, a name from a
   diarization label or a rule, and every in-progress partial. A value is never guessed or filled with a default.
3. `speaker_source` says where the name came from: `embedding` (a name chosen by voice similarity), `label` (a
   diarization-label or LLM attribution), `None` (no attribution). A line below the threshold carries its measured
   cosine and the name `unbekannt`.
4. The LLM verdict's confidence is not mapped onto the float. `high`/`medium`/`low` cannot be turned into a cosine
   without inventing numbers; a `label` line says so through `speaker_source` and keeps `speaker_confidence: None`.
5. The pipeline passes the score on: `resolve_scored` returns `(name, score)`; `resolve` keeps its signature. The
   consumer hands both to the `utterance` event, and the block copies them onto the line.
6. Surfaces ignore both fields until they choose to show them; no existing surface changes.

## Consequences

- A dev view can mark lines whose cosine is near the threshold and show the value on hover.
- The LLM verdict's categorical confidence stays out of the contract until a surface needs it; adding it later is a
  further optional field.
- Lines split into several speaker turns show no value, because the split decides on window scores, not one cosine.
- Contract files (OpenAPI, AsyncAPI) and fixtures change additively.

## Rejected options

- Mapping `high`/`medium`/`low` to 0.9/0.6/0.3: invented numbers presented as measurements.
- One field that carries either number: a cosine and a verdict word are not comparable on one scale.
- Rounding the cosine in the block: the surface decides how to display it.
