# Third-party material

CoThinker itself is AGPL-3.0-only (see `LICENSE`). This lists vendored
code under its own licence, found via `git ls-files "*LICENSE*"` plus
the vendor READMEs next to the bundles.

## Vendored code with its own licence

| Path | What | Licence | Upstream |
|---|---|---|---|
| `stt/fundusapps/stt_server/backends/_vendored_whisper_streaming/whisper_online.py` | whisper_online.py, streaming wrapper around OpenAI Whisper | MIT, Copyright (c) 2023 ÚFAL | whisper_streaming |
| `stt/fundusapps/stt_server/vad_models/` | Silero VAD model (`silero_vad.onnx`) | MIT, Copyright (c) 2020-present Silero Team | silero-vad |
| `stage/static/vendor/cytoscape.min.js` | cytoscape, graph rendering | MIT | cytoscape |
| `stage/static/vendor/layout-base.js` | layout-base | MIT | layout-base |
| `stage/static/vendor/cose-base.js` | cose-base | MIT | cose-base |
| `stage/static/vendor/cytoscape-fcose.js` | cytoscape-fcose layout plugin | MIT | cytoscape-fcose |
| `stage/static/vendor/cytoscape-layout-utilities.js` | cytoscape-layout-utilities | MIT | cytoscape-layout-utilities |
| `stage/static/vendor/qrcode.js` | qrcode-generator 1.4.4, QR code encoder for the share link, Copyright (c) 2009 Kazuhiko Arase | MIT | qrcode-generator |
| `workshop/static/icons/LICENSE-lucide.txt`, `stage/static/workshop/LICENSE-lucide.txt` | Lucide icon set | ISC | lucide |
| `stage/static/workshop/LICENSE-OFL-Archivo.txt` | Archivo font | SIL Open Font License 1.1 | Archivo |
| `stage/static/workshop/LICENSE-OFL-Limelight.txt` | Limelight font | SIL Open Font License 1.1 | Limelight |
| `stage/static/workshop/LICENSE-OFL-Unbounded.txt` | Unbounded font | SIL Open Font License 1.1 | Unbounded |
| `surfaces/design/fonts/LICENSE-OFL-Unbounded.txt` | Unbounded 800 web fonts, the display face for the transition headings (copies of the files in `stage/static/workshop/`); checksums in `surfaces/design/fonts/PROVENANCE.json` | SIL Open Font License 1.1 | https://github.com/googlefonts/unbounded |
| `surfaces/design/fonts/LICENSE-OFL-Archivo.txt` | Archivo web fonts for the default look (copies of the files in `stage/static/workshop/`); checksums in `surfaces/design/fonts/PROVENANCE.json` | SIL Open Font License 1.1 | https://github.com/Omnibus-Type/Archivo |
| `surfaces/design/fonts/LICENSE` | Fira Sans / Fira Mono web fonts (mozilla/Fira tag 4.202); source URLs and checksums in `surfaces/design/fonts/PROVENANCE.json` | SIL Open Font License 1.1 | https://github.com/mozilla/Fira |

Each licence file above travels with its material and is the
authoritative text; this table is an index, not a copy.

## Speech clips for the acceptance run

| Path | What | Licence | Upstream |
|---|---|---|---|
| `demo/acceptance/clips/` | German speech clips (`de-parl-01` to `de-parl-03`) with reference text, from the VoxPopuli German transcribed split (European Parliament speech, Meta AI) | CC0 1.0, https://creativecommons.org/publicdomain/zero/1.0/ | https://huggingface.co/datasets/facebook/voxpopuli |

Source, licence URL, attribution and measured pauses per clip are in
`demo/acceptance/clips/SOURCES.md`.
