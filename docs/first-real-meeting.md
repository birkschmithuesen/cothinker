# Your first real meeting on a Mac

The quickstart in the [README](../README.md) replays an invented meeting.
This page takes you from that demo to a real meeting in an online call,
running on a Mac. It uses only what the repository ships; every variable
and command below is the one in `.env.example`, `compose.yaml` and
[`docs/self-hosting.md`](self-hosting.md).

**Read this first:** the only call this repository can capture is the
self-hosted Jitsi it ships (profile `jitsi`). A call on Zoom, Google Meet or
Teams is **not supported** by the shipped capture path, and the Jitsi route
needs a public DNS name, a TLS front proxy, a public IP and UDP port 10000
(step 2). If your meeting is on an external call service, stop here: the
steps below will not capture it. See also "What does not work today".

## 0. What you need

- Docker Desktop for Mac, running.
- For the minutes and stage proposals from a real model: an
  OpenAI-compatible endpoint (a hosted provider, or a local Ollama, vLLM or
  llama.cpp server) and its model name.
- Everyone's consent to a transcript. Which engine you pick in step 1
  decides where the audio goes.

## 1. Choose the speech-to-text engine

`STT_ENGINE` picks exactly one engine; a wrong or incomplete choice stops
the `stt` service with a message, and no other engine is tried instead.
Copy the example file first:

```bash
cp .env.example .env      # .env is gitignored; never commit it
```

| `STT_ENGINE` | Where the audio goes | You need |
|---|---|---|
| `speechmatics-eu` | Speechmatics' EU endpoint | `SPEECHMATICS_API_KEY`, a data-processing agreement, the participants' consent |
| `whisper-local` | stays on this Mac (Whisper on the CPU inside the container) | `WHISPER_MODEL` (`small` by default; larger is slower and more accurate); the model is downloaded once |

Set the language of the meeting too (`STT_LANGUAGE`, default `en`).
`replay` is the demo engine and does not transcribe a call.
[`docs/self-hosting.md`](self-hosting.md) has the data-protection note per
engine; [`docs/stt.md`](stt.md) records the measured Speechmatics defaults.

Add the language model (the agent) in the same `.env`:

```bash
COTHINKER_AGENT=api
API_SERVER_KEY=<output of: openssl rand -hex 16>
LLM_BASE_URL=<endpoint including its /v1 path>
LLM_API_KEY=<the provider's key; empty for a local server without one>
LLM_MODEL=<model name as the endpoint knows it>
```

## 2. Capture the microphone and the call

In this stack, audio reaches the STT engine from a **listen-only tap**
that joins a video call as a participant ("Robo") and feeds every
participant's audio to the engine. That is the shipped way to capture
both your microphone and the other people in the call: you join the same
call in your browser, so your microphone is one of the call's tracks.

The call is the self-hosted Jitsi of profile `jitsi`. Add to `.env`
(`.env.example` explains each one):

```bash
JITSI_PUBLIC_URL=https://meet.example.org
JVB_ADVERTISE_IPS=<the public address participants reach>
JITSI_JWT_SECRET=<openssl rand -hex 32>
JICOFO_AUTH_PASSWORD=<openssl rand -hex 16>
JVB_AUTH_PASSWORD=<openssl rand -hex 16>
MEETING_TOKEN=<openssl rand -hex 8>
MEETING_ROOM=<room name>
```

The stack does not set up DNS, TLS or the firewall for you: a name for
`JITSI_PUBLIC_URL`, a certificate and a front proxy for it, and UDP port
10000 open for the media bridge (see "A self-hosted video call" in
[`docs/self-hosting.md`](self-hosting.md)). The tap joins through
`JITSI_PUBLIC_URL`, so that name must resolve and its certificate must be
valid from this Mac as well.

The repository does not ship a capture of an external call service
(Zoom, Teams, Meet) or of a Mac's system audio. The STT server itself can
read sound devices (`--audio_devices`, matched by device-name substring;
`python -c "import sounddevice as sd; print(sd.query_devices())"` lists
them, see `stt/fundusapps/stt_server/README.md`), but routing a call's
output into such a device is your own audio setup and outside this
repository. The Docker stack does not use that path.

## 3. Start

Start the stack with the language model and the self-hosted Jitsi call:

```bash
docker compose --profile hermes --profile jitsi up
```

For `whisper-local`, add `--profile whisper` so the model is fetched once
before `stt` starts. The first start builds the `stt` image for your engine
and pulls the Hermes and Jitsi images; it takes a while.

## 4. Check that it is real, not the demo

Right after the start banner, the session host and the stage print one summary
line, for example:

```
STT: speechmatics-eu (de), model: provider default; agent: api, model: <your model>; template: ...; blocks: ...; demo: no
```

Read it before the meeting:

- `demo: no` means the engine is not `replay` and the agent is not `fake`.
  `demo: yes` means a setting did not reach the stack: check `.env`.
- `STT:` names the engine and language you chose; `model:` names the
  Whisper model for `whisper-local`.
- `agent: api, model: ...` names your language model. `model: unset` means
  `LLM_MODEL` is empty.

Then open the links printed in the start log (`docker compose logs stage
operator meeting`): the **meeting page** (call only), the **stage** and the
**operator console**. The console's **Configuration** panel shows per group
whether it is configured and which variable names are still missing; it
never shows a value. Join the call from the meeting page, say a sentence,
and watch it appear on the stage after a few seconds. If nothing appears,
`docker compose logs stt` says which engine is waiting for what.

## What does not work today

- **Speaker names.** Speaker labels follow the audio channel, not a person;
  issue #11 ("Group transcript by actual speaker, not by audio channel") is
  open. Several people on one shared microphone arrive as one channel and
  are not told apart. Do not expect names per person.
- **Others viewing the stage.** The stage listens on `127.0.0.1:8020`
  (`STAGE_PORT`), so only this Mac reaches it. Its link carries `STAGE_TOKEN`
  (empty = a new random token at every start) and is printed in the start
  log. Showing the stage to the other participants means publishing it
  through your own front proxy at `STAGE_PORT`
  ([self-hosting](self-hosting.md), "What this does not set up for you",
  item 2; the paths are in
  [ADR 0020](adr/0020-host-names-and-paths-of-a-deployment.md)). This guide
  does not walk through that.
- **External call services and system audio** (Zoom, Meet, Teams): see the
  note at the top and the end of step 2.

## 5. End the meeting

Leave the call, then stop the stack:

```bash
docker compose down
```

The data volumes stay, so the next start continues from them. `docker
compose down -v` also removes them, with everything the meeting produced;
use it only when you want a clean slate.
