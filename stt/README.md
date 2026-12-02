# stt

## What it does

The bundled speech-to-text module: audio sources in, sentence-level events out. It has its own test suite and its own requirements, and is not part of the root `pytest` run.

## API / entry points

`fundusapps/stt_server/` (the server: `stt/fundusapps/stt_server/app.py`, `stt/fundusapps/stt_server/__main__.py`, VAD, `backends/`), `fundusapps/bbb_tap/` (a tap that feeds a web-conference's audio), `fundusapps/common/`, `pipeline/speaker_labels/` (speaker labelling and enrolment).

## Governing ADR

[0003](../docs/adr/0003-stt-engines-speechmatics-eu-and-local-whisper.md) (stt engines speechmatics eu and local whisper), [0004](../docs/adr/0004-transcript-pipeline-inside-stt-module.md) (transcript pipeline inside stt module)

## Run its tests

```bash
cd stt && python3 -m pytest -q
```

## Start here

`stt/fundusapps/stt_server/README.md`, then `stt/fundusapps/stt_server/app.py`
