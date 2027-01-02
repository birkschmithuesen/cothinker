# export

## What it does

Lets a group take its results out of the tool: the stage script per language (Markdown, plain text, optional PDF), the needs list the group keeps (set, props, technology, costume), and one transcript per ended interview, and a production pack (below). Every export is written as an artefact and announced as a download link intent.

## API / entry points

The plugin class in `__init__.py`, following the plugin contract in `shared/kernel.py`; consumes `block_output` events from `piece-model` (`scene_cards`) and `interview-round` (`interview_ended`). Script rendering in `script.py`, PDF in `pdf.py`, needs list in `needs.py`, transcripts in `transcripts.py`.

## Production pack

`export_production_pack(language)` writes three downloads: `cues-<lang>.md` (a video/sound/light cue list per live scene, in scene order, `-` where a cue is empty), `needs-<lang>.md` (the group's own needs list plus items derived from the *confirmed* scene cards: each distinct place under Set, each cue under Technology, in scene order, no model call) and `consent-<lang>.md`. The consent text is read only from the instance's content (`content/consent.<lang>.md`); this repository holds no consent or legal wording. When the instance has none, the file is not written and the result names it: `data.missing == ["consent"]` plus a warning. Cues are set per scene through the piece-model `revise_scene` tool's `cues` argument (`video`, `sound`, `light`); a cue change does not unconfirm the scene card.

**Write path.** The export plugin learns `place`, `cues` and `card_confirmed` from the piece model's `scene_cards` output, which `PieceEvents` emits after a scene-text save and after a successful `add_scene`, `revise_scene`, `confirm_scene_card`, `reorder_scenes`, `remove_item` or `undo_last_change` (`CARD_CHANGING_TOOLS`), so the pack never lags a live scene change.

Per-tool decision for the piece model's other tools: `set_frame`, `add_figure` and the decision, question and pending tools (`land_outcomes` only lands decisions and questions) are out, because they change no scene field the pack reads. `finalize_version` is out: the pack reads neither scene text nor the final flag, and the manual finalise action already re-emits. `write_scene_card` is not a registered plugin tool.

## Downloads and artefact names

The offer intent's payload carries `name` (what the production surface's `artefact_links` reads) and `artefact` (the same value). The file is written flat to `artefacts/<name>` through `ctx.artefact_bytes`, which is where that surface's `files/{artefact}` route looks; a host without a bytes writer falls back to `ctx.artefact` (`artefacts/export/<name>`).

The PDF artefact is named `script-<lang>-pdf.md` and holds the PDF base64-encoded, so that both writers accept it (`gateway/block_host_wiring._make_artefact` only takes `^[a-z0-9-]+\.md$`; a language code outside that pattern would be refused there). The gateway writer also writes under `artefacts/<block>/` only and has no bytes writer, so a surface reading the flat folder would not find these files through it. `export` is only in the `inscribe` template today, which runs on the session runtime, so this is not reachable now.

## Governing ADR

[0008](../../docs/adr/0008-everything-that-works-is-a-block.md) (everything that works is a plugin)

## Run its tests

```bash
python3 -m pytest -q tests/test_export.py tests/test_production_pack.py
```

## Start here

`plugins/export/script.py`
