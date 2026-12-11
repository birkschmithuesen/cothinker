# instances

One directory per instance. An instance is configuration and content, never code and never run data
(audio, transcripts, results stay in the backed-up data folders).

- `instance.toml` — format in docs/superpowers/specs/2026-11-12-repo-split-design.md §5; secrets are
  given as environment variable NAMES, never values.
- `content/`, `profiles/`, `deploy/`, `acceptance/`, `scripts/`, `tests/`, `docs/`.
- Check: `python3 -m shared.instance check instances/<name>`.

Only `example/` (invented data) goes public. Every other directory here moves into its own private repo.

## Quote wall keys (issue #380)

An instance that runs the quote wall (`python3 -m gateway.quote_wall_host`) adds `[quote_wall]` with `delete_after` (TOML date: on that instance-local day every stored transcript, quote and counter is deleted and the station closes), `quota_hours` (speaking-time budget; warned once at 80 %, new recordings refused at 100 %), `feed_cors_origins` (the website origins allowed to read `/feed/v1/quotes`), `api_cors_origins` (origins of station, wall or curation pages served from somewhere other than the host; they may then call `/snapshot`, `/events`, `/station/*`, `/curation/api/*` and open the audio WebSocket; empty or absent = same-origin pages only), optional `late_pace` and `wall_posters_max`; `[secrets] curation_password` naming the variable that holds the staff password; and may override `[blocks.quote-station] questions` and `[blocks.quote-pick] criteria`. Example: `instances/example-quote-wall/instance.toml`. Check: `python3 -m gateway.quote_wall_host check <instance dir>`.
