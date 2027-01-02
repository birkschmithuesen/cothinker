# Build or adopt a kernel: research findings (2026-12-15)

V = verified in docs, repo or release page. I = inferred, not checked.

| | Pipecat | LiveKit Agents | Node-RED | ComfyUI | Haystack 2.x | dora-rs | n8n / Langflow |
|---|---|---|---|---|---|---|---|
| Language, license | Python, BSD-2 (V) | Python/Node, Apache-2.0; turn-detection models under a separate license (V) | Node.js, Apache-2.0 (I) | Python, GPLv3 (V) | Python, Apache-2.0 (I) | Rust core, Python nodes, Apache-2.0 (I) | n8n: Sustainable Use License, not open source (V); Langflow: Python, MIT (V) |
| Activity | v1.18.0, 5 Dec (V) | 1.9.3, 14 Dec (V) | 5.0.10, Nov (V) | v0.47.x, Dec (V) | active (I) | 1.1, Oct (one secondary source) | very active |
| Plugin graph | linear pipeline plus parallel fan-out; no general graph, no fan-in (V) | fixed voice session; no graph (V) | free graph, visual (V/I) | free DAG, visual (V) | DAG, loops allowed (V) | DAG in YAML, one process per node (V) | visual DAG (I) |
| Typed ports checked at setup | typed frames, no port declarations (I) | no | no, `msg` untyped (I) | yes: required/optional inputs, return types, validation before run (V) | yes: typed sockets, checked at connect (V) | weak (I) | Langflow typed handles (I) |
| Cycles | n/a | n/a | allowed, unchecked (I) | forbidden (I) | explicit, run cap (V) | allowed (I) | — |
| Lineage IDs | no parent IDs (I) | no | `_msgid` only (I) | no | no | no | execution log only (I) |
| Parallelism, priority | async; high-priority lane for system frames (V); no AI priority (I) | per-session jobs (V) | single event loop (I) | one queue, batch per job (V/I) | batch per run (V) | real parallel processes (V) | job queue (I) |
| Fast voice path under 1 s | strong (V) | strong, needs a LiveKit server (V) | possible (I) | no | no | possible (I) | no |
| Per-plugin UI | client SDKs (I) | data channels (I) | built-in dashboard (I) | built-in UI only | no | no | no |
| Log, access control | no | no | no | no | no | `dora record` (V) | partial (I) |

No candidate covers more than about 30% of the required properties.

## Recommendation: build a small kernel, borrow ideas

1. ComfyUI, Haystack: declared typed ports (required/optional), validation at connect time, explicit loops with a run cap.
2. Pipecat: typed message classes, a high-priority lane for commands, interruption semantics. Pipecat can live inside one plugin (for example the voice-command router) without being the kernel.
3. Node-RED, ComfyUI: the graph saved as JSON (nodes, wires) that a visual editor reads and writes. React Flow (xyflow, MIT) works in Next.js (I).
4. Temporal, dora: an append-only event log as source of truth; replay and undo are new events. Process isolation per node as an option for untrusted plugins.
5. Own work: parent-ID lineage, AI-call priority, backlog rule, triggers, a per-plugin output stream with access checks.

## Open risks

- Scope creep of a "small" kernel: fix v1 scope tightly.
- The under-1-second command path depends on the fast model and speech-to-text partial results, not on the kernel. Measure early.
- Lineage fan-in: batch and timer outputs have many parents. Full parent set or compacted?
- Undo after slow plugins have produced output needs compensation events, not deletion.
- In-process plugins: one crash can stop the kernel. Separate processes cost IPC overhead.

## Sources

pipecat-ai/pipecat (repo, releases, docs.pipecat.ai pipeline guide); livekit/agents (repo, releases); nodered.org 5.0 release post; docs.comfy.org server overview and changelog; docs.haystack.deepset.ai pipelines and pipeline loops; dora-rs README and docs.rs dora-cli; n8n Sustainable Use License; langflow-ai/langflow.
