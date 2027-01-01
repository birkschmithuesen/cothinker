# CoThinker

> **TL;DR** — CoThinker sits in a meeting, in person or remote, and listens.
> It writes the minutes live and shows everyone a **website** with what
> matters right now: the current topic, what has been decided, what is
> still open. Everyone opens the link on their own device. Nobody has to
> share a screen, and nobody has to operate the tool: you just keep
> talking.

**Project site: <https://cothinker.eu>** — what CoThinker is, how to try it, and the developer docs.

The name: a **co-thinker**. It does not just take notes, it thinks *with*
the group. It keeps track of what holds, points out contradictions it
notices, and feeds the current state back into the conversation, so the
group can see where it stands and keep its head free for the actual
thinking.

Design principle behind every choice in this project: reduce to the
essentials, keep it clear, and leave room to think. Empty space on the
page is not unused space — a full page takes the thinking away from the
group by filling it with reading.

## Architecture at a glance

![CoThinker architecture: foundation, headless core with the five APIs, plugins, method templates, surfaces, instances](docs/architecture/arch-en-v3.png)

**How to read it.** Read from the bottom up: each layer only depends on the
layers below it. The *foundation* is the agent runtime. The *headless core*
(`shared/`, `gateway/`, `stt/`) runs a session and exposes five APIs (STT,
Agent, Surface, Module, Instance). *Plugins* (`plugins/`) are the small units
that do the actual work; a *method template* (`templates/`) is just a TOML
list of plugins, phases and rules; *surfaces* (`surfaces/`, `stage/`) show the
result to people; an *instance* (a private repository) picks a template and
surfaces and adds its own content. Solid boxes are built on `main`; dashed,
hatched boxes marked TARGET are planned and not built yet. The HTML source
is [`arch-en-v3.html`](docs/architecture/arch-en-v3.html); regenerate the PNG
with `python3 docs/architecture/render_png.py`. More detail:
[`docs/architecture/target.md`](docs/architecture/target.md).

## The idea in three sentences

1. **Listen without being in the way.** Speech becomes text, text becomes
   minutes. Nobody has to press a button; everything spoken is just
   conversation unless a short wake phrase addresses the tool directly.
2. **Show little, but the right thing.** The website is not a transcript.
   It is a small, curated surface that follows the conversation on its
   own, with the complete minutes next to it for anyone who wants detail.
3. **Code decides, the model only proposes.** A language model is slow
   (seconds to minutes per turn) and sometimes wrong. So the model only
   *proposes*; fixed rules in code decide what actually appears, how much
   of it, and when the page is allowed to change.

## What happens where: the data path

| Station | What it does |
|---|---|
| **Listen** (`stt/`) | Turns speech into text, sentence by sentence. |
| **Understand & decide** (`gateway/`) | Writes every line into the minutes immediately, cuts speech into segments, and hands each segment to the agent. The agent proposes a new topic, a decision, a question; fixed code checks every proposal against rules before it can reach the page. |
| **Store** (a session folder) | The minutes file holds what lasts. A separate state file holds only what the current surface shows *right now* — and has exactly one writer, so its rules always hold. |
| **Show** (`stage/`) | A small web server that reads the state file (`buehne.json`) and accepts participant actions (queue taps, names, join). The browser polls every few seconds and swaps only what changed. |

The agent is a separate process from the rest of the pipeline: if it
crashes, the minutes keep running. How CoThinker talks to its agent (and
to its speech-to-text engine) without hard-coding either one is described
in [`docs/architecture.md`](docs/architecture.md).

## What CoThinker does not do yet

- **Not a hosted, multi-tenant service.** Today you run your own instance
  against your own configuration; there is no sign-up flow or shared
  deployment.
- **Not yet fully agent-framework-independent.** The agent seam
  (`docs/architecture.md`, §1) is the interface that makes swapping agent
  frameworks possible; only one adapter exists behind it today.
- **Not a finished standalone package.** The core currently assumes it
  runs next to the one agent framework its first adapter talks to; turning
  that into a package anyone can run with any adapter is ongoing work, not
  a finished feature.

## Quickstart

New to the words on screen? See the [glossary](docs/glossary.md).
To see how a meeting is processed, read [how it works](docs/how-it-works.md).

With only Docker installed:

```bash
git clone https://github.com/birkschmithuesen/cothinker.git
cd cothinker
docker compose up
```

This is a **demo**: no accounts, no keys, and no real audio. The first
start builds one image; then an invented meeting is replayed through the
real pipeline (speech-to-text API, minutes, stage) with recorded agent
answers. For a real meeting in an online call, follow
[`docs/first-real-meeting.md`](docs/first-real-meeting.md). The start log prints the
link to open, for example
`CoThinker is running. Open the stage: http://localhost:8020/?t=...`.
The surface contract API is at <http://localhost:8092/docs>, and the
operator console's link is in the log as well. Everything listens on
`127.0.0.1` only. `docker compose down -v` stops it and removes the demo
data.

A language model of your choice, a speech-to-text engine of your choice
and a self-hosted video call are each one optional profile plus a few
lines in `.env` (copy `.env.example`). See
[`docs/self-hosting.md`](docs/self-hosting.md).

### Without Docker

Run the instance loader's format check against
`instances/example/` — a fully invented instance that exists for exactly
this purpose, with no real deployment's content in it:

```bash
python3 - <<'PY'
import tomllib
from pathlib import Path

instance_dir = Path("instances/example")
config = tomllib.loads((instance_dir / "instance.toml").read_text())["instance"]
print(f"instance: {config['name']}")
print(f"languages: {', '.join(config['languages'])}")

content_files = sorted(p.name for p in (instance_dir / "content").glob("*.json"))
print(f"content files ({len(content_files)}): {', '.join(content_files)}")
PY
```

Only Python 3 and the standard library are needed (tested on 3.11): no
microphone, no agent, no network, no accounts. This reads the same
`instance.toml` format every real deployment uses — see
[`docs/instance-format.md`](docs/instance-format.md) for the full format,
and [`instances/README.md`](instances/README.md) and
[`instances/example/README.md`](instances/example/README.md) for what the
example instance contains and why.

## Where to go next

| You want to… | Read |
|---|---|
| run CoThinker with your own model, speech-to-text engine or video call | [`docs/self-hosting.md`](docs/self-hosting.md) |
| understand how CoThinker talks to its agent and to speech-to-text | [`docs/architecture.md`](docs/architecture.md) |
| understand the instance directory format (configuration and content for one deployment) | [`docs/instance-format.md`](docs/instance-format.md) |
| understand the module format (optional, pluggable session behaviour) | [`docs/module-format.md`](docs/module-format.md) |
| see a complete, invented instance | [`instances/example/README.md`](instances/example/README.md) |
| build a surface (screen, room display, phone view) | [`docs/contributing-surfaces.md`](docs/contributing-surfaces.md) |
| see what gets built next and which modules already work | [`ROADMAP.md`](ROADMAP.md) |
| follow what is being built, in plain words | [progress reports](https://cothinker.eu/dev/) |

## API docs

The surface APIs are generated from code and committed
(`surfaces/contract/openapi.json` + `asyncapi.yaml`, and
`surfaces/operator/openapi.json` + `asyncapi.yaml`). A GitHub Pages workflow
renders them on every push to `main` as static, browsable pages, so you can
read them without starting anything:

- Surface contract (participant / room): [REST](https://birkschmithuesen.github.io/cothinker/contract/openapi.html) · [events](https://birkschmithuesen.github.io/cothinker/contract/asyncapi.html)
- Operator contract: [REST](https://birkschmithuesen.github.io/cothinker/operator/openapi.html) · [events](https://birkschmithuesen.github.io/cothinker/operator/asyncapi.html)

For the interactive `/docs` (Swagger UI) on your own machine, start the
fixture server:

```bash
python -m surfaces.contract --fixtures meeting
```

and open <http://127.0.0.1:8000/docs>. See
[`docs/surface-contract.md`](docs/surface-contract.md) for the contract itself.

## Repo map

```
plugins/     plugins: small units with a fixed API, one folder each
blocks/      compatibility alias: `blocks.<x>` imports `plugins.<x>` (ADR 0038)
templates/   method templates (reflect, inscribe): blocks + phases + rules, TOML only
surfaces/    surfaces (screens, phones, room display), the surface contract, design tokens
gateway/     speech-block building, agent orchestration, the stage's state rules
stage/       the website: server + HTML/CSS/JS
graph/       builds a note graph from a project's markdown notes
stt/         the bundled speech-to-text server (own test suite)
shared/      the core's seams (block, module, template, surface, instance) and runtime
modules/     optional, pluggable units of session behaviour
instances/   one directory per deployment: configuration and content, no code
demo/        a runnable demo session and its acceptance material
docs/        architecture, ADRs (docs/adr), format and contract documents
scripts/     operator and CI scripts: ADR/DCO checks, acceptance runners, probes
publish/     publish-gate configuration: denylist, allowlist, export paths
tools/       repo maintenance tooling (inventory classifier, publish checks)
deploy/      image and runtime code (Dockerfile, launch.py, ...); compose.yaml and .env.example sit at the repo root
tests/       the root test suite: python3 -m pytest -q
```

Every module folder (plugins, surfaces, templates, modules, `stt/`,
`gateway/`, `stage/`, `graph/`, `shared/`, `tools/`, `scripts/`) has its own
`README.md` with the same five headings; the template is
[`docs/module-readme-template.md`](docs/module-readme-template.md). A test
fails when a top-level folder is missing from this map or a module README
misses a heading.

## License and contributing

Who built what: [`CREDITS.md`](CREDITS.md).


**AGPL-3.0-only** (see the `LICENSE` file). The AGPL closes the so-called
SaaS loophole: anyone who modifies CoThinker and offers it as a network
service must publish their changes (§13). Anyone who runs it themselves
is not affected and can use and adapt it freely.

Before your first commit, install the guard:

```bash
cp scripts/pre-commit-leak-guard.sh .git/hooks/pre-commit
chmod +x .git/hooks/pre-commit
```

It stops internal addresses, keys, audio recordings and protocol files.
**Material from real meetings never goes into this repository** — use the
invented example instance or the synthetic fixtures in `tests/` instead.
