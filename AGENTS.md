# CoThinker

## Where things live

- **Planning lives in GitHub issues.** The map is [Map: new kernel and plugin repository](https://github.com/rynzaro/cothinker-migration/issues/1) (label `wayfinder:map`). Start there.
- `wayfinder/new-kernel/assets/`: research, draft ADRs and rigs linked from the tickets.
- `tools/flow-sketch/`: browser tool for sketching setups (plugin graphs).
- `protocol/samples/`: one file per sample message. The Rust types are in `kernel/`. Every other program has its own copy of the message types it uses, in a file named `messages`. Tests check the samples against the types of the kernel and of the two repeaters, not against the other copies.
- `setups/`: setup files. `target/debug/cothinker start setups/example.json --speed 10` runs the meeting of one; the plugin paths in it are relative to the setup file. From a second terminal, `target/debug/cothinker status`, `pause`, `resume`, `restart <node>`, `end` and `stop` control it. After a crash or a `stop`, `target/debug/cothinker return <meeting ID>` goes on with it.
- `meetings-text/`: invented meetings for the playback, one finished utterance per line.
- `kernel/src/meeting.rs`: the one task that owns the running meeting. Programs and clients reach it only as an `Event`; each topic has its own file in `kernel/src/meeting/`.
- `kernel/src/kernel_command.rs`: every kernel command, for the terminal and for `POST /command`. `kernel/src/meeting/commands.rs` answers them.
- `plugins/<name>/plugin.json` and `speech/playback/plugin.json`: the plugin definitions. `kernel/src/types.rs` holds the rules for the types in them.
- `adapter/`: the Old UI adapter, which shows a meeting in the old pages. `uv run python -m old_ui_adapter adapter/settings.json` starts it next to a running meeting and prints the addresses of the pages; the paths in the settings are relative to the settings file. In `src/old_ui_adapter/`, `adapter.py` connects the kernel, the old server and the pages, `shown_meeting.py` takes the kernel's messages, `transcript.py` and `chat.py` turn them into the old state, and `actions.py` turns the old pages' actions into calls; `texts/` holds its own copies of the old pages' text files.
- `tests/`: the place for whole-meeting tests, in pytest. The check command builds the kernel into `target/debug/` before they run. The fixture `start_meeting` starts a kernel and cleans up; `return_to` returns to its meeting after the kernel is gone; `open_old_pages` starts the adapter, and `tests/old_chat.py` types questions in the old pages; `tests/client.py` is the WebSocket client; `tests/programs/` holds test-only programs, and `tests/invented_plugins.py` their plugin definitions. `tests/steered.py` controls a test-only program while it runs, a crash included, and `tests/killable.py` kills a real one. `tests/fake_plugins.py` builds the example setup with either language version of each fake plugin.
- `reference/cothinker`: the old repository as a read-only git submodule. Move the pin only on purpose, then commit the new pin.

## Build and check

`scripts/check.sh` installs the packages, builds the kernel and runs every formatter, linter, type check and test in Rust, Python and TypeScript. It ends with `All checks passed`, or with the output of each failed part. Every pull request to main runs the same script. It needs rustup, uv, Node, pnpm, `cargo-nextest`, `cargo-deny` and the submodule (`git submodule update --init`).

| Step | Rust | Python | TypeScript |
|---|---|---|---|
| Build or install | `cargo build` | `uv sync --all-packages` | `pnpm install` |
| Test | `cargo nextest run` | `uv run pytest` | `pnpm exec vitest run` |
| Format | `cargo fmt` | `uv run ruff format` | `pnpm exec biome check --write` |
| Lint | `cargo clippy --all-targets` | `uv run ruff check` | `pnpm exec biome ci` |
| Types | `cargo check` | `pnpm exec pyright` | `pnpm exec tsc` |

- The checks cover every folder named `plugins/<name>-python` or `plugins/<name>-typescript`. `uv lock` and `pnpm install` write a new one into the lockfiles.
- Node runs a TypeScript plugin straight from `src/main.ts`; there is no build step.
- Each Python project holds one package in `src/`; `scripts/check_imports.py` fails on none or several. pytest can't import a package that has the name of a folder at the root.

## Wayfinder on GitHub

- Tickets are sub-issues of the map. Blocking uses native "blocked by" dependencies. The assignee is the claim.
- Close resolved tickets as completed.

## Standing preferences

- Refer to tickets and decisions by title. No ID prefixes, no bare numbers.
- Write all artifacts in English. No real names, no instance data. Use invented example names.
- Write instructions and descriptions as do's: say what a thing is and does. Add a don't once a real problem calls for it.
- The code is the source of truth.
- A bare "yes" never accepts a recommendation. Only an explicit "yes, I agree" does. After a bare "yes", ask again.
- Every convention (coding rule, tool, glossary term) is added only after the human approves it.
- Code has no comments and no docstrings. Names and types say what the code does. Tool directives stay.
- Each ticket adds the terms it settles to `GLOSSARY.md`. Create the file if it is missing.
- After you resolve a ticket, end with: "Resolved: <title> — <gist>. Frontier now: <titles>."
