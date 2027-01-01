# How a meeting is processed

Four questions testers ask about what happens between the room speaking and
the [stage](glossary.md) changing. Each answer below is read from the code on
`main`; the file named in each section is where to check it.

## Are utterances grouped by minute?

No. Nothing in the pipeline groups speech by the clock minute. Speech
recognition delivers one utterance per speaking pause, usually one sentence.
A single sentence is too little context to hand an agent, so
`gateway/segmenter.py` bundles utterances into **segments**. Outside a call,
the first of three triggers that matches cuts the segment:

- **Pause.** Nothing was said for 2.5 seconds (`--pause`). This is the usual
  case: the thought is finished.
- **Wake word.** The utterance contains the wake word (`hey robo` by
  default, `--wake-word`). This opens a *call window* instead of cutting at
  once: everything said while the window is open belongs to the call, until
  the end phrase, a tap, 8 seconds of silence or 90 seconds at most. Then
  exactly one segment goes out, marked as an order.
- **Length.** After 90 seconds of speaking (`--max-block`) the segment is cut
  even without a pause, so the agent is not left waiting through a long
  monologue.

An utterance shorter than 25 characters is not sent alone; it is appended to
the next segment. (The length cut is the exception: it also emits a short
segment.) The segmenter reads time from an injected clock, so tests do not
run in real time.

The word "minutes" in the product means the minutes document of the meeting,
not a time bucket. If you saw utterances grouped by minute in a view, that is
how that view presents them, not how the segments are built.

## When do plugins run, and what does each one receive?

**During the session**, not after it. Every utterance is first appended to the
raw transcript, then handed to the kernel (`Kernel.dispatch` in
`shared/kernel.py`), which routes the event to every active plugin. A plugin
that raises is logged and skipped; it never stops the others, and a
failing plugin never costs a line of the transcript.

What a plugin receives is a typed event: for an utterance, its text, speaker,
timing and, when measured, the speaker confidence. Segments, tick events,
other plugins' outputs and actions are separate event kinds. A plugin answers
with events of its own, which the host routes on, breadth first and at most
eight levels deep. Plugins never call each other directly.

The agent receives each finished segment as a task. The agent's model
requests happen per segment, not per utterance. By default one agent turn
runs per segment; with `--lanes` and `--policy` further model-backed
deciders (for example the topic-change decider) run next to it.

**How quality is kept aligned: code decides, the model only proposes.**
The agent proposes typed stage entries. `gateway/stage_state.py` assigns the
identities, applies the caps, keeps the clocks and decides what is shown;
`StageWriter` in `gateway/consumer.py` is the only process that writes the
displayed file. A proposal the rules refuse is dropped, not shown. The raw
transcript stays untouched as the evidence everything else can be checked
against.

## With several plugins: one result or one per plugin?

One result per plugin. Each plugin writes only through its own context, so
its results (state, artefacts, view intents) stay attributable to it. There is
no single merged "answer" and no step that averages interpretations.

What the room sees is the **stage state**: the one object that collects what
plugins and the agent propose. If two proposals compete for the same place,
the stage rules decide, for example a limit on how many notices or decisions
are shown, and brakes on topic changes (a surface stands for at least 45
seconds, and at most one automatic change per 60 seconds). Where a plugin's
interpretation conflicts with another, the stage has three kinds of notice:
`value_conflict`, `decision_breach` and `speaker_conflict`. Writing the displayed file has one writer; several threads
touch the in-memory stage state, which takes a lock for every entry point.

## What do the lines in the modularity graphic mean?

The circles-with-lines graphic is not tracked in this repository, so this
page cannot annotate it line by line. What the code guarantees is the rule a
reader should apply to it: **a line is not a call between two plugins.** Plugins
do not know each other; they only receive and emit events through the
kernel. The only picture of the architecture in this repository is
[`docs/architecture/arch-en-v3.png`](architecture/arch-en-v3.png), which
stacks the layers (foundation, core with its APIs, plugins, templates,
surfaces); there, stacking shows which layer builds on which, not which plugins
talk to each other. If a graphic connects only vertically stacked plugins, that
is a drawing choice, not a limit of the system: any plugin can react to any
event the kernel routes to it.
