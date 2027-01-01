# Self-hosting CoThinker with Docker Compose

`docker compose up` runs the zero-key demo (README, Quickstart). This page
adds the optional parts one at a time. Everything is configured in one file:

```bash
cp .env.example .env      # .env is gitignored; never commit it
```

`.env.example` lists every variable the stack reads, grouped (agent and
language model, speech-to-text, video call, access tokens, ports), each
with a comment and a safe default. Compose reads only `.env`. The
operator console's **Configuration** panel shows per group whether it is
configured, and which variable names are still missing. It never shows a
value.

| Service | What it is | Port on this machine |
|---|---|---|
| `stt` | the speech-to-text API, engine chosen by `STT_ENGINE` | none |
| `consumer` | minutes and stage proposals from the transcript | none |
| `stage` | the stage | `127.0.0.1:8020` (`STAGE_PORT`) |
| `contract` | the surface contract API, `/docs` | `127.0.0.1:8092` (`CONTRACT_PORT`) |
| `operator` | the operator console, `/console/` | `127.0.0.1:8093` (`OPERATOR_PORT`) |

Links with their tokens are printed in the start log (`docker compose logs
stage operator`). Leave `STAGE_TOKEN` and `OPERATOR_TOKEN` empty and every
start gets fresh ones; set them to keep links stable.

## A language model of your choice (profile `hermes`)

The agent is the Hermes agent's API server (ADR 0005), from the official
image, configured from three variables. Any OpenAI-compatible endpoint
works: a hosted provider, or a local Ollama, vLLM or llama.cpp server.

```bash
# .env
COTHINKER_AGENT=api
API_SERVER_KEY=<output of: openssl rand -hex 16>
LLM_BASE_URL=https://api.example.org/v1      # or http://host.docker.internal:11434/v1 for a local Ollama
LLM_API_KEY=<the provider's key; empty for a local server without one>
LLM_MODEL=<model name as the endpoint knows it>
```

```bash
docker compose --profile hermes up
```

- The Hermes API port (8642) is reachable inside the compose network only;
  it is never published on the host.
- `deploy/hermes/config.yaml` is mounted read-only into a one-shot
  container that copies it into Hermes's writable data volume before Hermes
  starts; Hermes fills in the three `LLM_*` values from the environment when
  it loads it.
- Without `--profile hermes`, `COTHINKER_AGENT=api` has no agent to reach;
  the session host logs every failed turn. `COTHINKER_AGENT=fake` (the
  default) needs no model.

The first start pulls the Hermes image (about 1.1 GB).

## Speech-to-text of your choice

`STT_ENGINE` picks the one engine behind the speech-to-text API (ADR 0028).
A wrong name, a missing key or an image built for another engine stops the
`stt` service with a message naming what is missing. **No other engine is
ever tried in its place.** The `stt` image is built per engine; changing
`STT_ENGINE` builds the matching image on the next `docker compose up`.

Real engines need audio. In this stack audio comes from the listen-only
tap in the video call (profile `jitsi`); a separate recording machine can
also feed the STT server's audio input (`docs/stt.md`).

### STT engine: replay

The default. An invented meeting (`deploy/demo/meeting.jsonl`) is played
as transcript lines at its own pace. No key, no audio.

Data protection: no audio is processed and nothing leaves the machine;
the meeting is invented.

### STT engine: speechmatics-eu

Speechmatics realtime, EU endpoint, with speaker diarization.

```bash
# .env
STT_ENGINE=speechmatics-eu
SPEECHMATICS_API_KEY=<your key>
STT_LANGUAGE=de
```

Data protection: the meeting's audio is sent to Speechmatics' EU endpoint
for transcription. You need a data-processing agreement with Speechmatics
and the participants' consent; check the provider's retention settings
for your account.

### STT engine: whisper-local

Whisper on this machine, on the CPU (faster-whisper, int8).

```bash
# .env
STT_ENGINE=whisper-local
WHISPER_MODEL=small        # larger models are slower and more accurate
STT_LANGUAGE=de
```

```bash
docker compose --profile whisper up
```

The `whisper` profile downloads the model once into the `stt-models`
volume before the `stt` service starts, and the start log shows it. Without
the profile, the model is downloaded on the first start of `stt` instead.

Data protection: the audio stays on this machine. Only the model is
downloaded, once, from Hugging Face.

### Adding an engine

An engine is anything that serves the speech-to-text API (`GET /events`,
`GET /status`; `tests/contract/stt/` is the contract). Register it in
`deploy/stt_engine.py` with the variables it needs, list them in
`shared/stack_config.py`, and add a section here with its data-protection
note. `tests/test_self_hosting_doc.py` fails until that section exists.

## A self-hosted video call (profile `jitsi`)

The official Jitsi images (`ghcr.io/jitsi/*`, pinned), the meeting page
(`/meeting/`, call only) and the listen-only tap ("Robo"), which feeds every
participant's audio to the STT engine.

```bash
# .env
JITSI_PUBLIC_URL=https://meet.example.org
JVB_ADVERTISE_IPS=203.0.113.10
JITSI_JWT_SECRET=<openssl rand -hex 32>
JICOFO_AUTH_PASSWORD=<openssl rand -hex 16>
JVB_AUTH_PASSWORD=<openssl rand -hex 16>
MEETING_TOKEN=<openssl rand -hex 8>
MEETING_ROOM=demo-room
STT_ENGINE=speechmatics-eu          # or whisper-local; replay does not transcribe a call
```

```bash
docker compose --profile jitsi up
```

What this does **not** set up for you, because it depends on your server:

1. **DNS:** a name for `JITSI_PUBLIC_URL` pointing to this machine.
2. **TLS:** a certificate for that name and a front proxy that terminates
   HTTPS and forwards to the Jitsi web port (`JITSI_HTTPS_PORT`), the
   meeting page (`MEETING_PORT`) and, if participants should see it, the
   stage (`STAGE_PORT`). ADR 0020 describes the paths of a deployment
   (`/meeting/`, `/stage/`, `/api/`).
3. **UDP port 10000** open in the firewall for the media bridge, and
   `JVB_ADVERTISE_IPS` set to the address participants reach.

The tap joins through `JITSI_PUBLIC_URL` from inside the stack, so that
name must resolve and its certificate must be valid from this machine too.

Data protection: the call runs on your server. What happens to the call's
audio is decided by `STT_ENGINE` above.

## Out of scope

Keys are entered in `.env` only; there is no key entry in the operator
console.

## Quote wall (issue #380)

    python3 -m gateway.quote_wall_host check <instance dir>
    python3 -m gateway.quote_wall_host serve --instance <instance dir> --data-dir <data dir> [--port 8090]

Pages: `/pages/station/station.html?api=/` (kiosk station), `/pages/room/index.html?api=/&layout=quote-wall` (wall), `/curation/` (staff). Your own pages on another origin: list that origin in `[quote_wall] api_cors_origins` and point the page's `?api=` at the host; any other origin is refused (no CORS header, audio socket closed with 1008). Public feed: `/feed/v1/quotes`. Deployment variables: the STT key of the in-process engine (the host exits with code 2 naming it when unset), `INFOMANIAK_API_KEY`, `COTHINKER_INFOMANIAK_BASE` and `COTHINKER_QUOTE_PICK_MODEL` for the text model (without a key the longest whole sentences are used), and the variable the instance names for the curation password (unset: curation answers 503). Choose an STT endpoint and a text-model endpoint inside the EU/EEA or under an adequacy decision; nothing in the code picks a service you did not configure. Audio is never written to disk; the data dir holds `results.sqlite3`, `quota.json`, `events.jsonl` and `station/`. Without any key: `--fixture-engine demo/acceptance/clips/de-parl-01.ref.txt` (transcripts then come from the reference text, and the host says so at start).
