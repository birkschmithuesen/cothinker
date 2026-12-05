# export

## What it does

Lets a group take its results out of the tool: the stage script per language (Markdown, plain text, optional PDF), the needs list the group keeps (set, props, technology, costume), and one transcript per ended interview. Every export is written as an artefact and announced as a download link intent.

## API / entry points

The block class in `__init__.py`, following the block contract in `shared/blocks.py`; consumes `block_output` events from `piece-model` (`scene_cards`) and `interview-round` (`interview_ended`). Script rendering in `script.py`, PDF in `pdf.py`, needs list in `needs.py`, transcripts in `transcripts.py`.

## Downloads and artefact names

The offer intent's payload carries `name` (what the production surface's `artefact_links` reads) and `artefact` (the same value). The file is written flat to `artefacts/<name>` through `ctx.artefact_bytes`, which is where that surface's `files/{artefact}` route looks; a host without a bytes writer falls back to `ctx.artefact` (`artefacts/export/<name>`).

The PDF artefact is named `script-<lang>-pdf.md` and holds the PDF base64-encoded, so that both writers accept it (`gateway/block_host_wiring._make_artefact` only takes `^[a-z0-9-]+\.md$`; a language code outside that pattern would be refused there). The gateway writer also writes under `artefacts/<block>/` only and has no bytes writer, so a surface reading the flat folder would not find these files through it. `export` is only in the `inscribe` template today, which runs on the session runtime, so this is not reachable now.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a block)

## Run its tests

```bash
python3 -m pytest -q tests/test_export.py
```

## Start here

`blocks/export/script.py`
