# ADR 0028: Open STT engine seam, chosen by configuration, never by fallback

- **Status:** proposed
- **Date:** 2026-12-02

## Context

Source: issue #267, scope 4 (the product owner's decision to open the speech-to-text seam). Supersedes ADR 0003.

ADR 0003 limited speech recognition to two engines, Speechmatics EU and local Whisper, and rejected an open
registry because "every engine is a data-protection review and a test surface". Issue #267 asks for a
self-hostable stack in which a new contributor runs `docker compose up` without any key, and in which an operator
picks the speech-to-text engine that fits their data-protection situation: a cloud engine with a contract, an
engine on their own machine, or none at all for a demo. With two fixed engines the zero-key demo cannot exist
(both need audio, one needs a key), and every further engine would need a new ADR before anyone could try it.

What ADR 0003 protected still holds: speech recognition must never switch to another service silently, and the
operator must be able to see what each engine does with the audio.

## Decision

Any engine that serves the STT API (`GET /events` with the transcript event wire of `shared/stt.py`,
`GET /status`; the level-2 contract in `tests/contract/stt/`) can be CoThinker's speech recognition. The
deployment chooses exactly one with `STT_ENGINE`; an engine registers with its name, the variables it needs and
the command that serves the API. An unknown name, a missing variable or a missing package stops the speech
recognition (exit code 2) with a message naming what is missing; no other engine is ever started in its place. Every
shipped engine has a data-protection note in the operator documentation (`docs/self-hosting.md`).

Shipped engines: `replay` (an invented meeting, no audio, no key, the default), `speechmatics-eu` (Speechmatics
realtime, EU endpoint) and `whisper-local` (Whisper on the deployment's own machine).

## Consequences

- The zero-key demo becomes possible: `replay` is the default engine, and the whole pipeline after the STT API
  runs exactly as with a real engine.
- Adding an engine is a registration, its variables in `.env.example`, a data-protection section in
  `docs/self-hosting.md` and a run of the STT contract test against it; the tests refuse an engine without its
  documentation section.
- "No automatic fallback" moves from a rule about two engines to a property of the selection itself: there is
  exactly one configured engine, and a failure to start it is a visible stop, never a switch.
- The wire stays additive-only (ADR 0003's consequence): an engine may add fields, never rename or remove one.
- ADR 0004 (transcript processing inside the STT module) is unchanged; engines produce the same events the
  pipeline already processes.

## Rejected options

- Keep ADR 0003's two engines: no zero-key demo, and every new engine blocked on an architecture decision
  instead of a review of its data-protection note.
- An automatic fallback to the next configured engine when one fails: violates the "no silent switch" rule for
  speech; a deployment that chose a local engine for data-protection reasons would silently send audio to a
  cloud service.
- Choosing the engine in the operator console at runtime: keys and engine choice live in `.env` only (issue
  #267 keeps key entry out of scope), and a switch during a meeting is exactly the silent change this ADR
  forbids.
