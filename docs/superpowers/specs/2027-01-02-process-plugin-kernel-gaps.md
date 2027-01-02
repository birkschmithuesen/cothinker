# Process-plugin kernel: what it lacks, as draft issues

Date: 2027-01-02. Checked against the snapshot `kernel-fork` at `4cb8c369a`. **Drafts: none of these is filed.** Design:
[design spec](2027-01-02-process-plugin-kernel-design.md), section 14.

Each draft stands on its own, so it can be filed as it is. "Continues" names the ticket in the migration repository that
the work goes on from, by title. Paths are written as on `main` after the import.

Rules for all of them:

- **Needs the kernel maintainer's approval** before work starts on the kernel part, and again on the pull request.
- No port may work around a gap. In particular: a plugin that declares no permissions and opens a network connection
  anyway works today, because nothing stops it. It is still not allowed.

| Gap | First needed in wave | Blocks |
|---|---|---|
| [Model access for plugins through a gateway](#model-access-for-plugins-through-a-gateway) | 1 | agent, quote-pick, most of waves 3 to 5 |
| [Grant permissions to a plugin and enforce them](#grant-permissions-to-a-plugin-and-enforce-them) | 1 | the gateway's use, release, minutes-document, knowledge-link, graph, research, export |
| [Live speech with speakers as a speech layer](#live-speech-with-speakers-as-a-speech-layer) | 1 | the switch of Meet Dev |
| [An agent plugin that answers typed and spoken questions](#an-agent-plugin-that-answers-typed-and-spoken-questions) | 1 | the switch of Meet Dev; every plugin with agent orders |
| [Plugin tools for actions outside the system](#plugin-tools-for-actions-outside-the-system) | 1 | the agent's tools, task-distributor, research |
| [An asset store for images and large files](#an-asset-store-for-images-and-large-files) | 1 | screens, minutes-document, poster, image-generation, export |
| [Deliver a plugin's page with the plugin](#deliver-a-plugins-page-with-the-plugin) | 1, not for the switch | replacing bridge UIs |
| [Replay a saved meeting with its speakers and function calls](#replay-a-saved-meeting-with-its-speakers-and-function-calls) | 1 | nothing; makes every comparison stronger |
| [A yes/no type in plugin definitions](#a-yesno-type-in-plugin-definitions) | 3 | nothing; two-value enums until then |
| [Data that outlives a meeting](#data-that-outlives-a-meeting) | 2 | release, meeting-glossary |
| [Several tables in one event](#several-tables-in-one-event) | 4 | InScribe workshop |

## Model access for plugins through a gateway

**Needs the kernel maintainer's approval.** Continues "Build the model gateway". Design decided in the imported record
"Model access runs through a gateway".

**Problem.** A plugin has no way to reach a language model. The kernel has no gateway, and `plugin.json` has no place to
declare a model slot.

**Wanted.** A plugin declares named model slots. The setup binds each slot to a role or a model. The plugin sends its
request to the gateway; it never sees a key or an address. Calls are counted per meeting.

**Needed by:** agent, quote-pick, topics, decisions-tasks-questions, condense, mirroring-coach, meeting-glossary,
intro-round, interview-questions, capture-terms, merge-terms (compares words, so it needs embeddings),
setting-round, write-text, dramaturgy-checks, poster, image-generation (makes images), quote-anchoring, translation,
research, conversation-agent.

**Done when**
- A test plugin gets an answer from a fake model over the gateway; its own process holds no key.
- A setup that leaves a slot unbound is refused before the meeting.
- The number of calls per slot can be read after the meeting, so a port can prove it makes no more calls than before.
- Urgency per plugin node is set in the setup, and an urgent call does not wait behind a slow one.

**Open:** whether embeddings and images are slots of the same gateway or a later step.

## Grant permissions to a plugin and enforce them

**Needs the kernel maintainer's approval.** Continues "Plugin sandbox mechanism". Design decided in the imported record
"A plugin declares its permissions and the user grants them".

**Problem.** The kernel refuses every plugin whose `permissions` list is not empty
(`next/kernel/src/plugin_definition.rs:115`). And it starts a plugin that declares none as an ordinary process with the
user's full rights.

**Wanted.** Two parts that can be two pull requests: first read, show and grant permissions (model slots, files, network
hosts, secrets); then a sandbox that enforces them.

**Needed by:** release (public store), minutes-document (the project's minutes), knowledge-link and graph (the project's
notes), research (search service and pages), export (PDF program), agent, and every plugin with a model slot.

**Done when**
- A plugin with a granted file permission reads that folder; without the grant the meeting does not start, and the
  message names the plugin and the permission.
- A plugin without a network permission cannot open a connection (test with a plugin that tries).
- The launcher says so at start when the machine does not allow the sandbox, instead of running without it.

**Open:** whether the Meet Dev switch may happen with part one only. Proposal: yes, because every plugin in that setup
comes from this repository; no for plugins from elsewhere.

## Live speech with speakers as a speech layer

**Needs the kernel maintainer's approval** for the contract (the `utterance` type and the speech layer's role), not for
the program itself. Continues "Speaker recognition: speech layer or plugin" and "Speech engine comparison". Design
decided in the imported records "The speech layer only turns sound into utterances", "Speech recognition never falls
back silently" and "A finished utterance is continued, not changed".

**Problem.** The only speech layer is the playback of a text file. Meet Dev needs a live one.

**Wanted.** `next/speech/live`: a program beside the playback with the same output. It takes the sound of a call and
the configured engine (ADR 0028) and sends utterances with an opaque `speaker` when the engine gives one. The existing
speech code stays where it is and is used over its own HTTP interface.

**Needed by:** the Meet Dev switch; live-transcript and voice-attribution (speakers); speaking-share; quote-station
(starting and stopping one recording).

**Done when**
- A recorded sound file, sent through the live path with a fake engine, gives the same utterances as the old path.
- An utterance in progress is sent as an open output and finished once.
- When the engine is not reachable the speech layer fails visibly and no other engine is used.
- Names never appear in `speaker`.

**Open:** who knows the name behind an opaque speaker, and how a page shows it. How a plugin starts and stops a
recording, which the quote wall needs, when the speech layer has no inputs.

## An agent plugin that answers typed and spoken questions

**Needs the kernel maintainer's approval** only where the kernel has to change; the plugin is ordinary (imported record
"Hermes is an ordinary plugin"). Continues "Hermes plugin design".

**Problem.** The imported test plugins answer with fixed text. Meet Dev's real answers come from `gateway/call_lane.py`
and `gateway/agent_lane.py` in the old host.

**Wanted.** A plugin that takes `utterance` and `question`, notices when it is spoken to, answers, and can order other
plugins to do things.

**Interface the ported plugins already use**
- input `question` `{text, name}`; output `answer` `{in_reply_to, text}`;
- output `activity` `{waiting, running, last_order}` for the status line;
- one output per order it can give, for example `screen_order` `{target, asset}`.

**Needed by:** meeting-chat, status-line, screens, call-window, capture-bullets, mirroring-coach, and the twelve plugins
with agent orders (67 orders in total).

**Done when**
- Replaying the Meet Dev recording with a fake model gives each typed question exactly one answer, matched by item.
- A question that runs over two utterances is answered once.
- After a crash no question is answered twice and none is lost.

**Depends on** the gateway, permissions, and plugin tools.

## Plugin tools for actions outside the system

**Needs the kernel maintainer's approval.** Continues "Tools and side effects".

**Problem.** A plugin has no granted, visible way to act outside the system, such as sending a message.

**Wanted.** A plugin declares a tool it uses; the setup binds it; the user grants it. The default binding records the call
and sends nothing (the rule of ADR 0038, kept).

**Needed by:** task-distributor, agent, research.

**Done when**
- With the default binding, a to-do leads to one recorded call and no message leaves the machine.
- A tool that cannot be undone acts only on finished outputs.
- The same call repeated after a crash is refused by its key.

## An asset store for images and large files

**Needs the kernel maintainer's approval.** Continues "Persistent data", which already names the store.

**Problem.** Outputs and state travel as lines of JSON. There is no place for an image, a page or a PDF.

**Wanted.** Each plugin writes files into its own assets folder and names them in its output or state. The kernel serves
them to pages.

**Needed by:** screens (page and image content), poster, image-generation, minutes-document, export, condense and
write-text (long prompts as files).

**Done when**
- A plugin writes an image, names it in its state, and a page loads it from the kernel's address.
- A name that leads out of the plugin's folder is refused.
- A limit for size is set, and going over it gives a message.

## Deliver a plugin's page with the plugin

**Needs the kernel maintainer's approval.** Continues "Setup file format", "Canvas and voice screen control" and "Design
tokens for new UIs". Design decided in the imported records "UIs are not plugins", "New UIs are React on Vite, shipped
as static bundles" and "Every UI runs sandboxed without network access".

**Problem.** A setup cannot name a page, and the kernel serves no page files. All pages are the old ones behind the
adapter.

**Wanted.** The setup names one or more pages per plugin node; the kernel checks that they fit the plugin and serves them.
The WebSocket messages get a version number before the first new page is built.

**Needed by:** the screens page, operator console and InScribe production page when they are rebuilt. Not needed for the
Meet Dev switch, because its pages stay as bridge UIs.

**Done when**
- A minimal page for the status line shows its state in a browser and has no network access of its own.
- Its colours and type come from `surfaces/design/tokens.yaml` at build time.

## Replay a saved meeting with its speakers and function calls

The program part is ours; **needs the kernel maintainer's approval** where the kernel's clock or log is touched. Continues
"Replay feeder and comparison".

**Problem.** The playback declares a `speaker` field but refuses it in the text file, so a replay has no speakers. Function
calls in a saved meeting are not played back.

**Until then** the comparison tests of the ported plugins use their own small feeder in `next/tests/replayed.py`.

**Wanted.** The playback accepts `speaker`; a feeder plays a saved meeting including function calls, at any speed, with the
meeting's own time.

**Needed by:** every port, as a stronger comparison; voice-attribution, speaking-share and speaker-queue most.

**Done when**
- A text file with speakers plays back and live-transcript separates them.
- A saved meeting, played back twice, gives the same outputs.

## A yes/no type in plugin definitions

**Needs the kernel maintainer's approval.** Continues "Setup file format", which already asks for an on-off setting.

**Problem.** Types are object, list, string, string with fixed values, number and integer
(`next/kernel/src/types/keywords.rs`). A yes/no value has to be a string with two values.

**Wanted.** JSON Schema's `boolean`. No null and no free-form map: optional fields and lists of pairs do that job well.

**Needed by:** decisions-tasks-questions, dramaturgy-checks, forms-styles and others for settings and results. None is
blocked.

**Done when** a definition with a boolean is accepted in all three languages' strict checks, and a wrong value is refused.

## Data that outlives a meeting

**Needs the kernel maintainer's approval.** Continues "Persistent data".

**Problem.** A plugin's state belongs to one meeting. Continuing a meeting by its ID keeps it, a new meeting starts empty.

**Wanted.** A plugin declares a small store that the next meeting of the same project starts with.

**Needed by:** meeting-glossary (confirmed terms), release (the quote wall keeps its published items).

Not needed by InScribe production: a group's piece is one meeting that is continued by its ID.

**Done when**
- A term confirmed in meeting one is known at the start of meeting two.
- Two meetings of one project at the same time do not lose each other's entries; the rule for that is written down.

## Several tables in one event

**Needs the kernel maintainer's approval.** Continues "Kernel v1 scope". No ticket covers it yet.

**Problem.** A meeting has exactly one speech layer, with the fixed node name `speech`. An InScribe workshop has
several tables at once, each with its own sound, and plugins that see all tables.

**Two ways**
1. One meeting per table, plus one meeting for the whole room that gets the tables' results. The kernel stays as it is;
   results have to travel between meetings.
2. Several speech layers in one meeting, each with its own node name. One graph; the kernel's rule changes.

**Proposal:** decide by a trial with two tables before wave 4 starts, because this shapes every port of that wave.

**Needed by:** intro-round, interview-round, interview-questions, capture-terms, setting-round, contrast-pairs, write-text,
poster, feedback-round.

**Done when** two tables run at once in a replay, no utterance of one reaches the other, and a page for the whole room
shows both.

## Looked at and dropped

| Expected gap | Why it is none |
|---|---|
| Loops between plugins | The setup check allows them; it checks types and mandatory inputs |
| Telling plugins about a pause | The kernel tells only the speech layer. Pages get it in the `meeting` message, and no plugin needs it |
| Continuing a meeting, restart after a crash | Exist, with tests |
| Private views, read mode "latest only" | No plugin in the inventory needs them |
| Phases | An ordinary plugin does it, see the inventory |
| Connecting agent tools | Inputs and wires do it |
