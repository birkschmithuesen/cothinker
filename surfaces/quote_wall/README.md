# quote_wall

## What it does

The quote wall's network pieces and reference pages (issue #380): the public quote feed, the password-protected curation page, the late-upload routes for audio buffered offline, the browser offline buffer, and the station reference page. The host (`gateway/quote_wall_host.py`) mounts them; the room display shows the wall (`surfaces/room_display`, `?layout=quote-wall`).

## API / entry points

- `feed.py`: `GET /feed/v1/quotes` (public JSON, CORS from config).
- `curation.py`: `/curation/` page and `/curation/api/*` (Bearer password).
- `upload.py`, `chunks.py`, `late.py`: `/station/health`, `PUT /station/contributions/{cid}/chunks/{seq}`, `POST /station/contributions/{cid}/complete`; late transcription through the configured STT seam.
- `static/offline-buffer.js`: `createStationAudio`, `countRecords`, `resumePending` (self-contained ES module).
- `static/station.html`: the reference station page.

### Building your own station page

A page needs only the contract: read `GET /snapshot` (`quote_wall.station`, model `StationState` in `surfaces/contract/quote_wall.py`) and listen to `GET /events` for `quote_wall` intents; send `POST /station/actions` with `ChooseAction` (`station:question`), `EditAction` (`station:crew`), `TapAction` (`station:record` with `{"op": "start"|"stop"}`, `station:next`). When the state shows `recording: true` with a `contribution_id`, create `createStationAudio({ baseUrl, contributionId })` from `static/offline-buffer.js`, feed it s16le mono 16 kHz PCM with `pushPcm`, and call `stop()` when the state ends the recording. The module keeps recording through a network drop and uploads afterwards; call `resumePending({ baseUrl })` once on page load. Try everything without a host: `python -m surfaces.contract --fixtures quote_wall`.

## Governing ADR

[0019](../../docs/adr/0019-surface-contract-for-external-designers.md) (surface contract), [0023](../../docs/adr/0023-design-tokens.md) (design tokens), [0017](../../docs/adr/0017-network-seams-fastapi-blocks-in-process.md) (network seams on FastAPI)

## Run its tests

```bash
python3 -m pytest -q surfaces/quote_wall/tests
```

## Start here

`surfaces/quote_wall/static/station.js`
