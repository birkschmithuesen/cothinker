# interview-questions

## What it does

Own-question mode, shared by both InScribe formats: offers a seat its own phrased interview question, refreshed as the turn's transcript grows, during the interview cue.

## API / entry points

Plugin class exported from `__init__.py`, following the plugin contract in `shared/kernel.py`; `own_question.py` (the plugin), `own_question_match.py` (matching); `own_question_sweep*.py` are evaluation sweeps; prompts in `prompts/`.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a plugin), [0011](../../docs/adr/0011-inscribe-one-template-two-formats.md) (inscribe one template two formats)

## Run its tests

```bash
python3 -m pytest -q tests/test_interview_questions_own.py
```

## Start here

`plugins/interview_questions/own_question.py`
