"""Pydantic models for the surface contract (ADR 0019).

Two payload families, mirroring the real wire shapes:

- The **stage-state snapshot** (`StageStateSnapshot`): the content fields of
  `buehne.json`, produced today by `gateway.stage_state.StageState.content()`
  and `gateway.stage_state.agenda_payload()`. Field names match the JSON
  keys the stage already sends, not a renamed abstraction.
- **View intents** and **user actions** (ADR 0006): what blocks and the
  phase engine emit toward a surface, and what a surface sends back.

A field the core cannot fill yet stays in the schema (ADR 0019 point 3),
carries an example, and is marked with the `x-status: planned` extra plus
the issue that will fill it (see `ISSUE_SURFACE_API_GAPS`).
"""
from __future__ import annotations

from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field

from surfaces.contract.quote_wall import QuoteWallIntent, QuoteWallSnapshot

ISSUE_SURFACE_API_GAPS = "https://github.com/birkschmithuesen/cothinker/issues/129"

# Meeting chat (issue #208): the longest message a participant may type, and
# the most messages one `chat:room` intent / `StageStateSnapshot.chat` carries.
MESSAGE_MAX_CHARS = 1000
CHAT_THREAD_MAX = 50


def _planned(issue: str = ISSUE_SURFACE_API_GAPS) -> dict:
    """The `json_schema_extra` for a field or model the core cannot fill yet."""
    return {"x-status": "planned", "x-issue": issue}


# --------------------------------------------------------------------------
# Stage-state snapshot (gateway/stage_state.py: StageState.content())
# --------------------------------------------------------------------------


class StageMain(BaseModel):
    """The surface currently shown, `StageState.content()`'s `main` field."""

    id: str = Field(description="Identity of the current surface.", examples=["M7"])
    markdown: str = Field(
        description="The markdown body shown as the main surface.",
        examples=["## Opening round\n\nEveryone names one expectation."],
    )
    set_at: str = Field(
        description="Wall-clock label of when this surface was set; the"
        " reader computes the age itself, it is never baked into the"
        " payload.",
        examples=["2026-11-23T09:00:00+01:00"],
    )
    collapsed_lines: int = Field(
        default=0,
        description="Number of markdown lines folded away by the collapse view.",
        examples=[0],
    )
    collapsed_markdown: str = Field(
        default="",
        description="The folded-away markdown, shown on request.",
        examples=[""],
    )


class HistoryEntry(BaseModel):
    """One position in `history`: every surface shown so far, in full."""

    id: str = Field(description="Identity of this history position.", examples=["M5"])
    title: str = Field(
        description="Short label the history is navigated by.",
        examples=["Opening round"],
    )
    markdown: str = Field(
        description="The markdown body of this position.",
        examples=["## Opening round\n\nEveryone names one expectation."],
    )
    set_at: str = Field(
        description="Wall-clock label of when this position was set.",
        examples=["2026-11-23T09:00:00+01:00"],
    )
    collapsed_lines: int = Field(default=0, description="Folded-away line count.", examples=[0])
    collapsed_markdown: str = Field(default="", description="Folded-away markdown.", examples=[""])
    kind: Literal["markdown", "graph"] = Field(
        default="markdown",
        description="`markdown` for a normal position, `graph` for a session-graph position.",
        examples=["markdown"],
    )
    graph: dict | None = Field(
        default=None,
        description="Nodes and edges when `kind` is `graph`; an older graph"
        " position keeps only its `seed`, the newest keeps the full drawing.",
        examples=[None],
    )


class Decision(BaseModel):
    id: str = Field(description="Identity of this decision.", examples=["D3"])
    time: str = Field(description="When the decision takes effect, as named by the round.", examples=["from next week"])
    text: str = Field(description="The decision text.", examples=["We ship the public repo split first."])
    added_at: str = Field(
        description="Wall-clock label of when this decision was added; used"
        " for the few seconds of a 'new' mark, computed by the reader.",
        examples=["2026-11-23T09:12:00+01:00"],
    )


class Notice(BaseModel):
    id: str = Field(description="Identity of this notice.", examples=["N2"])
    kind: str = Field(description="The notice kind, chosen by the raising block.", examples=["risk"])
    text: str = Field(description="The notice text.", examples=["The vendor contract still needs signature."])
    raised_at: str = Field(description="Wall-clock label of when the notice was raised.", examples=["2026-11-23T09:05:00+01:00"])
    state: Literal["open", "resolved", "expired"] = Field(default="open", examples=["open"])
    resolution: str = Field(default="", description="How the notice was resolved, if it was.", examples=[""])
    follow_up: bool = Field(default=False, description="Whether this notice needs a follow-up after it ages out.", examples=[False])


class Question(BaseModel):
    id: str = Field(description="Identity of this open question.", examples=["Q1"])
    text: str = Field(description="The question text.", examples=["Who owns the migration runbook?"])
    raised_at: str = Field(description="Wall-clock label of when the question was raised.", examples=["2026-11-23T09:07:00+01:00"])
    state: Literal["open", "resolved", "expired"] = Field(default="open", examples=["open"])
    resolution: str = Field(default="", description="The answer, once resolved.", examples=[""])
    follow_up: bool = Field(default=False, description="Whether this question needs a follow-up after it ages out.", examples=[False])


class ParkedEntry(BaseModel):
    """A notice or question that found no free slot; it carries no identity."""

    text: str = Field(description="What was parked.", examples=["Should we invite the vendor to the next round?"])
    parked_at: str = Field(description="Wall-clock label of when it was parked.", examples=["2026-11-23T09:20:00+01:00"])


class PendingAnnouncement(BaseModel):
    """Something of `kind` is on its way to the stage."""

    id: str = Field(description="Identity pairing this announcement's start with its end.", examples=["P1"])
    kind: str = Field(description="What is coming, chosen by the calling code.", examples=["decision"])
    label: str = Field(description="Short label shown while the announcement is pending.", examples=["noting a decision..."])
    since: str = Field(description="Wall-clock label of when the announcement started.", examples=["2026-11-23T09:11:55+01:00"])


class StageImage(BaseModel):
    id: str = Field(description="Identity of the requested image.", examples=["IMG1"])
    caption: str = Field(description="Caption shown with the image.", examples=["Session graph, round 2"])
    set_at: str = Field(description="Wall-clock label of when the image was set.", examples=["2026-11-23T09:30:00+01:00"])


class AgendaItemSummary(BaseModel):
    """One item of the full agenda list -- not wired yet, see issue #129."""

    title: str = Field(description="The agenda item's title.", examples=["Retro: what worked"])
    budget_s: float | None = Field(default=None, description="Planned duration in seconds.", examples=[600.0])
    status: Literal["done", "current", "next", "open"] = Field(
        description="Where this item stands relative to the current one.",
        examples=["current"],
    )


class AgendaSnapshot(BaseModel):
    """`gateway.stage_state.agenda_payload()`'s result; `None` for a session without `agenda.md`."""

    current: int = Field(description="1-based position of the current item; 0 when there are no items.", examples=[2])
    current_text: str = Field(description="Title of the current item.", examples=["Retro: what worked"])
    next: int | None = Field(default=None, description="1-based position of the next item, if any.", examples=[3])
    next_text: str | None = Field(default=None, description="Title of the next item, if any.", examples=["Retro: what to change"])
    total: int = Field(description="Total number of agenda items.", examples=[5])
    item_started_at: float = Field(
        description="Epoch seconds the current item started; the reader"
        " computes the live countdown against `meeting_deadline` itself.",
        examples=[1732352400.0],
    )
    item_budget_s: float | None = Field(default=None, description="Budget of the current item in seconds.", examples=[600.0])
    meeting_deadline: float | None = Field(default=None, description="Epoch seconds the whole meeting is due to end.", examples=[1732356000.0])
    drift_s: float | None = Field(
        default=None,
        description="Seconds the ORIGINAL plan had already slipped by the"
        " time the current item started (issue #203) -- fixed once the item"
        " has started, unlike the live countdown `item_started_at`/"
        " `item_budget_s` drive.",
        examples=[60.0],
    )
    projected_end: float | None = Field(
        default=None,
        description="Epoch seconds the plan's end is pushed out to by"
        " `drift_s` (issue #203); the reader ticks it the same way as"
        " `meeting_deadline`.",
        examples=[1732356060.0],
    )
    people: list[str] = Field(default_factory=list, description="The speaker queue, in order.", examples=[["Mira", "Jonas", "Tamar"]])
    speaker: str | None = Field(default=None, description="Who is currently speaking, if the queue is non-empty.", examples=["Mira"])
    next_speaker: str | None = Field(default=None, description="Who speaks next, if the queue has more than one person.", examples=["Jonas"])
    items: list[AgendaItemSummary] | None = Field(
        default=None,
        description="The whole agenda as a list, not just current/next,"
        " filled live from the session's `agenda.md` (issue #129).",
        examples=[None],
    )


class QueueSeat(BaseModel):
    """One seat in the speaker queue (`plugins/speaker_queue/__init__.py`)."""

    pid: str = Field(description="The seat's participant id.", examples=["P1"])
    name: str = Field(description="Display name for the seat.", examples=["Mira"])


class QueueSnapshot(BaseModel):
    """`content()["queue"]`: the speaker-queue block's `queue:room` view-intent
    payload, filled by `plugins/speaker_queue/__init__.py::_emit_view()`."""

    mode: Literal["tap"] = Field(
        default="tap", description="How seats join the queue; only `tap` exists today.", examples=["tap"],
    )
    speaking: QueueSeat | None = Field(default=None, description="Who currently holds the floor; `None` when nobody does.")
    waiting: list[QueueSeat] = Field(default_factory=list, description="Seats waiting their turn, in order.")
    round: None = Field(default=None, description="Reserved for a future round-based queue mode; always `None` today.")


class ListenClose(BaseModel):
    """`ListenSnapshot.last_close`: how the most recent call window ended
    (`gateway.segmenter.BlockBuilder.state()`'s own shape)."""

    reason: Literal["end", "tap", "silence", "max", "cancel"] = Field(
        description="How the call closed: the end phrase, a tap, a silence"
        " timeout, the call's own max duration, or a tap on an empty"
        " window (cancel, nothing sent).",
        examples=["end"],
    )
    at: float = Field(description="Epoch seconds the call closed.", examples=[1732450920.0])


class TranscriptPartialSnapshot(BaseModel):
    """`content()["transcript_partial"]`: the utterance in progress (issue
    #181), the payload of the latest non-empty `transcript:partial`."""

    turn_id: str = Field(default="", examples=["01HX7Z"])
    speaker: str = Field(default="", examples=["Tamar"])
    text: str = Field(default="", examples=["Let's park the vendor q"])
    started_at: str = Field(default="", examples=["2026-11-23T09:14:02+01:00"])
    speaker_confidence: float | None = Field(
        default=None,
        description="Embedding cosine of this line's audio against the best-matching enrolled voice, exactly as"
        " measured (ADR 0030); `None` when no cosine was measured for it.",
        examples=[0.4137])
    speaker_source: Literal["embedding", "label"] | None = Field(
        default=None,
        description="Where the speaker name came from: `embedding` (voice similarity), `label` (diarization or"
        " LLM attribution, no number); `None` when not attributed.",
        examples=["embedding"])


class ListenSnapshot(BaseModel):
    """`content()["listen"]`: the call-window block's `listen:room`
    view-intent payload, filled by `gateway.segmenter.BlockBuilder.state()`
    (issue #180, ADR 0024). The window the wake word ("Hey Robo"), a tap,
    or the end phrase ("Robo, Ende") opens and closes; every sentence
    spoken while it is open belongs to the call."""

    state: Literal["idle", "listening"] = Field(
        default="idle", description="Whether the call window is open.", examples=["idle"],
    )
    since: float | None = Field(
        default=None, description="Epoch seconds the window opened; `None` while idle.", examples=[None],
    )
    opened_by: Literal["voice", "tap"] | None = Field(
        default=None, description="What opened the window; `None` while idle.", examples=[None],
    )
    closes_in_s: float | None = Field(
        default=None,
        description="Seconds of silence left before the window auto-closes; `None` while idle.",
        examples=[None],
    )
    last_close: ListenClose | None = Field(
        default=None, description="How the most recent call ended; `None` before the first one.",
    )


class VoiceRecentEntry(BaseModel):
    """One entry of `voice.recent`: a distinct past speaker and when they
    were last heard."""

    name: str = Field(description="Display name of a past speaker.", examples=["Jonas"])
    last_at: str = Field(description="Wall-clock label of when this person was last heard speaking.", examples=["2026-11-23T09:10:00+01:00"])


class VoiceSnapshot(BaseModel):
    """`content()["voice"]`: who is talking right now, attributed from the
    audio track / STT speaker label (`plugins/voice_attribution/`) -- NOT
    who holds the floor by tapping to join the speaker queue (`queue`).
    `None` fields mean nobody is currently attributed as speaking."""

    speaking: str | None = Field(default=None, description="Display name of the participant whose track is currently active; `None` when nobody is.", examples=["Mira"])
    since: str | None = Field(default=None, description="Wall-clock label of when `speaking` started; `None` when `speaking` is `None`.", examples=["2026-11-23T09:12:00+01:00"])
    recent: list[VoiceRecentEntry] = Field(default_factory=list, description="The last 5 distinct speakers before `speaking`, newest first.")


class ShareRow(BaseModel):
    """One row of `plugins/speaking_share/talk_share.py`'s `talk_share` event."""

    person: str = Field(description="Placeholder person id.", examples=["P1"])
    role_id: str | None = Field(default=None, description="The person's bound role, if known.", examples=[None])
    words: int = Field(description="Words counted for this person so far.", examples=[123])
    share: float = Field(description="This person's share of `total_words`, 0..1.", examples=[0.31])
    given: str | None = Field(default=None, description="The role's given name, only present when known.", examples=[None])


class ShareSnapshot(BaseModel):
    """`content()["share"]`: the speaking-share block's `share:room` view-intent
    payload, filled by `plugins/speaking_share/__init__.py::_on_tick()`."""

    shares: list[ShareRow] = Field(default_factory=list, description="Per-person talk-share rows; empty while nobody has spoken yet.")
    total_words: int = Field(description="Total words counted so far across everyone.", examples=[400])


class SessionGraphNode(BaseModel):
    """One node of `plugins/graph/session_graph.py::build_session_graph()`."""

    id: str = Field(description="Node identity.", examples=["file:protokoll.md"])
    label: str = Field(description="Label shown for the node.", examples=["Quarterly planning"])
    kind: str = Field(description="`session`, `topic`, `entry` or `note`.", examples=["session"])
    ring: int = Field(description="0 for the session and its structure, 1 for linked notes, 2 for their neighbours.", examples=[0])
    href: str = Field(default="", description="Where the node links to, if anywhere.", examples=[""])
    time: str = Field(default="", description="Wall-clock label attached to the node, if any.", examples=[""])
    tag: str = Field(default="", description="The entry's tag, if the node is an entry.", examples=[""])
    parent: str = Field(default="", description="The id of the node this one hangs off of.", examples=["file:protokoll.md"])
    hidden: bool = Field(default=False, description="Whether the visibility cap folds this node away.", examples=[False])
    grace: bool = Field(default=False, description="Whether the node is kept only by the ring-selection hysteresis grace window.", examples=[False])


class SessionGraphEdge(BaseModel):
    """One edge of `plugins/graph/session_graph.py::build_session_graph()`."""

    id: str = Field(description="Edge identity.", examples=["e:1"])
    source: str = Field(description="Id of the edge's source node.", examples=["file:protokoll.md"])
    target: str = Field(description="Id of the edge's target node.", examples=["t1"])
    kind: str = Field(description="`entry`, `block`, `wikilink`, or a vault edge kind.", examples=["entry"])
    ring: int = Field(description="The ring the edge belongs to.", examples=[0])


class SessionGraph(BaseModel):
    """`content()["session_graph"]`: the `graph` block's `graph:session` view-intent
    payload, filled by `plugins/graph/__init__.py::GraphBlock._build()`."""

    seed: str = Field(description="Id of the session node the graph is seeded from.", examples=["file:protokoll.md"])
    nodes: list[SessionGraphNode] = Field(default_factory=list)
    edges: list[SessionGraphEdge] = Field(default_factory=list)
    hidden: int = Field(description="Count of nodes folded away by the visibility cap.", examples=[0])


class TranscriptLine(BaseModel):
    speaker: str = Field(default="", description="Who said it; empty when attribution is unsure.", examples=["Tamar"])
    started_at: str = Field(description="Wall-clock label of when the line started.", examples=["2026-11-23T09:14:02+01:00"])
    text: str = Field(description="The transcribed text.", examples=["Let's park the vendor question for now."])
    speaker_confidence: float | None = Field(
        default=None,
        description="Embedding cosine of this line's audio against the best-matching enrolled voice, exactly as"
        " measured (ADR 0030); `None` when no cosine was measured for it.",
        examples=[0.4137])
    speaker_source: Literal["embedding", "label"] | None = Field(
        default=None,
        description="Where the speaker name came from: `embedding` (voice similarity), `label` (diarization or"
        " LLM attribution, no number); `None` when not attributed.",
        examples=["embedding"])


class Task(BaseModel):
    text: str = Field(description="The task text.", examples=["Send the updated timeline to the vendor."])
    person: str = Field(default="", description="Who owns it; empty when the meeting did not name anyone.", examples=["Jonas"])
    due: str = Field(default="", description="Due date, as named by the meeting; empty when not named.", examples=["2026-12-01"])


class ChatMessage(BaseModel):
    """One message of the meeting chat (issue #208): typed by a participant,
    or the agent's answer to one."""

    id: str = Field(description="Identity of this message.", examples=["a1b2c3d4e5f60718-1732352400123"])
    role: Literal["participant", "agent"] = Field(description="Who wrote it.", examples=["participant"])
    name: str = Field(
        default="",
        description="Display name from the participant's `participant:name`"
        " action; empty for an unnamed participant and for the agent (the"
        " surface renders its own label).",
        examples=["Person A"],
    )
    text: str = Field(description="The message text.", examples=["Compare X and Y as an interactive page on the stage."])
    at: str = Field(description="Wall-clock label of when the message was sent.", examples=["2026-11-23T09:20:00+01:00"])
    reply_to: str | None = Field(
        default=None,
        description="For an agent message: the id of the participant message it answers.",
        examples=[None],
    )
    status: Literal["pending", "answered", "failed", "unavailable"] = Field(
        default="pending",
        description="Participant message: `pending` while the agent works on"
        " it, then `answered`, `failed` (no answer came) or `unavailable`"
        " (this session has no agent that answers chat). Agent message:"
        " always `answered`.",
        examples=["pending"],
    )


class ChatSnapshot(BaseModel):
    """`content()["chat"]`: the meeting-chat block's `chat:room` view-intent
    payload (`plugins/meeting_chat/`, issue #208)."""

    messages: list[ChatMessage] = Field(
        default_factory=list,
        description=f"The last {CHAT_THREAD_MAX} messages, oldest first.",
    )


class ScreenEntry(BaseModel):
    """What one screen plays (`plugins/screens/`, issue #314): the newest
    revision of the agent's HTML for `/screens/<name>/`."""

    name: str = Field(description="The screen's name, as in `/screens/<name>/`.", examples=["wall-left"])
    revision: int = Field(
        description="Counts up with every order that plays on this screen; the"
        " content is fetched from `/screens/<name>/content?rev=<revision>`.",
        examples=[3],
    )
    label: str = Field(
        default="", description="What the content is, for the agent's overview: its title or first words.",
        examples=["Roadmap"],
    )
    start_at: float = Field(
        description="Epoch seconds the content is meant to start; the same on"
        " every screen of one order, so animations can begin together.",
        examples=[1732352402.0],
    )
    session: str = Field(
        default="", description="Name of the session folder the revision belongs to."
        " Revisions count per session, so a page tells a new session's revision 1"
        " from an older revision by this, not by the number alone.",
        examples=["2026-12-05-workshop"],
    )


class ScreensSnapshot(BaseModel):
    """`content()["screens"]`: the `screens` block's `screen:<name>` view
    intents, one entry per screen that has been played on, by name."""

    screens: list[ScreenEntry] = Field(default_factory=list)


class StageStateSnapshot(BaseModel):
    """The content fields of `buehne.json`; the consumer adds `status`."""

    version: int = Field(description="Schema version of the stage file.", examples=[7])
    updated: str = Field(description="Wall-clock label of the last update.", examples=["2026-11-23T09:30:05+01:00"])
    mirror: str = Field(description="The live transcript mirror text.", examples=["...and then we agreed on the timeline."])
    call_answer: str = Field(default="", description="The last call-and-answer line, if any.", examples=[""])
    headline: str = Field(default="", description="The session headline.", examples=["Quarterly planning"])
    main: StageMain
    history: list[HistoryEntry] = Field(default_factory=list)
    decisions: list[Decision] = Field(default_factory=list)
    notices: list[Notice] = Field(default_factory=list)
    question: Question | None = Field(default=None, description="The single open-question slot; `None` when empty.")
    links: list[str] = Field(default_factory=list, description="Links shown alongside the stage.", examples=[["https://example.invalid/agenda"]])
    parked: int = Field(description="Count of notices/questions parked for lack of a free slot.", examples=[1])
    parked_entries: list[ParkedEntry] = Field(default_factory=list)
    pending: list[PendingAnnouncement] = Field(default_factory=list)
    age_visible_after_s: int = Field(description="Seconds before an entry's age becomes visible.", examples=[20])
    follow_up_after_s: int = Field(description="Seconds before an open notice/question needs a follow-up mark.", examples=[300])
    image: StageImage | None = Field(default=None, description="An image on request, by id; `None` otherwise.")
    agenda: AgendaSnapshot | None = Field(default=None, description="`None` for a session without `agenda.md`.")
    queue: QueueSnapshot | None = Field(
        default=None,
        description="The speaker queue, from the `speaker-queue` block; `None`"
        " when that block is absent from the session, not merely empty of"
        " seats (key-absent-means-hidden, `StageState._content()`).",
    )
    voice: VoiceSnapshot | None = Field(
        default=None,
        description="Who is talking right now, from the `voice-attribution`"
        " block's per-track/STT speaker attribution; `None` when that"
        " block is absent from the session (key-absent-means-hidden,"
        " `StageState._content()`). Separate from `queue`: `queue`"
        " describes who holds the floor by TAPPING to join the speaker"
        " queue, `voice` describes who is actually talking, independent"
        " of anyone using the queue at all -- an online meeting where"
        " nobody taps still has a non-empty `voice.speaking`.",
    )
    share: ShareSnapshot | None = Field(
        default=None,
        description="Per-person talk-share, from the `speaking-share` block;"
        " `None` when that block is absent from the session"
        " (key-absent-means-hidden, `StageState._content()`).",
    )
    session_graph: SessionGraph | None = Field(
        default=None,
        description="The session graph the stage tab draws, from the `graph`"
        " block; `None` until the block has emitted one"
        " (key-absent-means-hidden, `StageState._content()`).",
    )
    tasks: list[Task] = Field(
        default_factory=list,
        description="Tasks named by the meeting so far, from"
        " `decisions-tasks-questions`; carries the same content as the"
        " latest `tasks` view intent, so a surface loaded mid-session sees"
        " it without waiting for the next event. Absent from `buehne.json`"
        " (read as empty) until the meeting has named a task.",
        examples=[[{"text": "Order the material.", "person": "Sam", "due": "Thursday"}]],
    )
    transcript_recent: list[TranscriptLine] = Field(
        default_factory=list,
        description="The last 10 finished lines, oldest first; carries"
        " the same content as the latest `transcript:recent` view intent,"
        " so a surface loaded mid-session sees it without waiting for the"
        " next event. Filled live by the `live-transcript` block"
        " (issue #181).",
        examples=[[]],
    )
    knowledge: KnowledgeSnapshot | None = Field(
        default=None,
        description="The latest knowledge hits for the current topic, from"
        " the `knowledge-link` block; `None` until the block has emitted"
        " one (key-absent-means-hidden, `StageState._content()`).",
    )
    transcript_partial: TranscriptPartialSnapshot | None = Field(
        default=None,
        description="The utterance in progress, from the `live-transcript`"
        " block's `transcript:partial` view intent (issue #181); `None` when"
        " nobody is mid-sentence. Grows while someone speaks and clears when"
        " the final lands in `transcript_recent`.",
    )
    listen: ListenSnapshot | None = Field(
        default=None,
        description="The call window's state, from the `call-window` block"
        " (issue #180, ADR 0024); `None` when that block is absent from"
        " the session (key-absent-means-hidden, `StageState._content()`).",
    )
    chat: ChatSnapshot | None = Field(
        default=None,
        description="The meeting chat thread, from the `meeting-chat` block"
        " (issue #208); `None` until the block has emitted one"
        " (key-absent-means-hidden, `StageState._content()`).",
    )
    screens: ScreensSnapshot | None = Field(
        default=None,
        description="What the agent has put on the room's screens, from the"
        " `screens` block (issue #314); `None` until an order played on a"
        " screen (key-absent-means-hidden, `StageState._content()`).",
    )
    quote_wall: QuoteWallSnapshot | None = Field(
        default=None,
        description="The quote wall: station state, live ticker and active"
        " posters, from the quote-wall host (issue #380); `None` outside a"
        " quote-wall session (key-absent-means-hidden).",
    )


# --------------------------------------------------------------------------
# View intents (ADR 0006: blocks and the phase engine emit these)
# --------------------------------------------------------------------------


class PromptIntent(BaseModel):
    kind: Literal["prompt"] = "prompt"
    id: str = Field(description="Identity a user action refers back to.", examples=["VI1"])
    to_person: str | None = Field(default=None, description="Who the prompt is directed at; `None` is everyone.", examples=["Mira"])
    text: str = Field(description="The prompt text.", examples=["What is one expectation for today?"])


class ChoiceIntent(BaseModel):
    kind: Literal["choice_list"] = "choice_list"
    id: str = Field(description="Identity a user action refers back to.", examples=["VI2"])
    to_person: str | None = Field(default=None, description="Who the choice is directed at; `None` is everyone.", examples=["Jonas"])
    question: str = Field(description="The question the choices answer.", examples=["Which topic next?"])
    options: list[str] = Field(description="The offered choices, in display order.", examples=[["Budget", "Timeline", "Risks"]])
    allow_multiple: bool = Field(default=False, description="Whether more than one option may be chosen.", examples=[False])


class TimerIntent(BaseModel):
    kind: Literal["timer"] = "timer"
    id: str = Field(description="Identity a user action refers back to.", examples=["VI3"])
    label: str = Field(description="Label shown next to the timer.", examples=["Retro: what worked"])
    remaining_s: float = Field(description="Seconds remaining on this timer.", examples=[480.0])
    budget_s: float | None = Field(default=None, description="The timer's total budget in seconds.", examples=[600.0])
    items: list[AgendaItemSummary] | None = Field(
        default=None,
        description="The whole agenda as a list of items, not just the"
        " current one; the core does not wire this up yet (issue #129).",
        examples=[None],
        json_schema_extra=_planned(),
    )


class StatusIntent(BaseModel):
    kind: Literal["status"] = "status"
    id: str = Field(description="Identity a user action refers back to.", examples=["VI4"])
    text: str = Field(description="The status line text.", examples=["Recording"])
    severity: Literal["info", "warning", "error"] = Field(default="info", examples=["info"])


class ArtefactIntent(BaseModel):
    kind: Literal["artefact"] = "artefact"
    id: str = Field(description="Identity a user action refers back to.", examples=["VI5"])
    label: str = Field(description="Label for the artefact.", examples=["Session graph, round 2"])
    url: str = Field(description="Where the artefact can be fetched.", examples=["https://example.invalid/artefacts/graph-2.png"])
    media_type: str = Field(description="MIME type of the artefact.", examples=["image/png"])


class QueueIntent(BaseModel):
    """`queue:room`: the speaker-queue block's view intent (kind `queue`,
    `plugins/speaker_queue/__init__.py::_emit_view()`); the same shape as
    `StageStateSnapshot.queue`."""

    kind: Literal["queue"] = "queue"
    id: str = Field(description="Identity a user action refers back to.", examples=["queue:room"])
    mode: Literal["tap"] = Field(default="tap", description="How seats join the queue; only `tap` exists today.", examples=["tap"])
    speaking: QueueSeat | None = Field(default=None, description="Who currently holds the floor; `None` when nobody does.")
    waiting: list[QueueSeat] = Field(default_factory=list, description="Seats waiting their turn, in order.")
    round: None = Field(default=None, description="Reserved for a future round-based queue mode; always `None` today.")


class VoiceIntent(BaseModel):
    """`voice:room`: the voice-attribution block's view intent (kind
    `voice`, `plugins/voice_attribution/__init__.py`); the same shape as
    `StageStateSnapshot.voice`."""

    kind: Literal["voice"] = "voice"
    id: str = Field(description="Identity a user action refers back to.", examples=["voice:room"])
    speaking: str | None = Field(default=None, description="Display name of the participant whose track is currently active; `None` when nobody is.", examples=["Mira"])
    since: str | None = Field(default=None, description="Wall-clock label of when `speaking` started; `None` when `speaking` is `None`.", examples=["2026-11-23T09:12:00+01:00"])
    recent: list[VoiceRecentEntry] = Field(default_factory=list, description="The last 5 distinct speakers before `speaking`, newest first.")


class ShareIntent(BaseModel):
    """`share:room`: the speaking-share block's view intent (kind `share`,
    `plugins/speaking_share/__init__.py::_on_tick()`); the same shape as
    `StageStateSnapshot.share`."""

    kind: Literal["share"] = "share"
    id: str = Field(description="Identity a user action refers back to.", examples=["share:room"])
    shares: list[ShareRow] = Field(default_factory=list, description="Per-person talk-share rows; empty while nobody has spoken yet.")
    total_words: int = Field(description="Total words counted so far across everyone.", examples=[400])


class GraphIntent(SessionGraph):
    """`graph:session`: the graph block's view intent (kind `graph`,
    `plugins/graph/__init__.py::GraphBlock._build()`); the same shape as
    `StageStateSnapshot.session_graph`, plus the envelope's `kind`/`id`."""

    kind: Literal["graph"] = "graph"
    id: str = Field(description="Identity a user action refers back to.", examples=["graph:session"])


class KnowledgeHit(BaseModel):
    """One matching note for the current topic (`plugins/knowledge_link`,
    issue #148, closing design partner's issue #144): no model, no
    network -- notes whose name or tags occur in the topic title, plus
    their link neighbours."""

    kind: str = Field(
        description="The note's frontmatter `type:`, or its top folder when that is absent.",
        examples=["finance"],
    )
    title: str = Field(
        description="The note's frontmatter `title:`, its first `# ` heading, or its file stem.",
        examples=["Budget overview"],
    )
    href: str = Field(
        description="The note's path, relative to the wiki root.",
        examples=["ablage/budget.md"],
    )


class KnowledgeSnapshot(BaseModel):
    """`content()["knowledge"]`: the knowledge-link block's
    `knowledge:<topic_id>` view-intent payload, filled by
    `plugins/knowledge_link/__init__.py::_emit_knowledge()`."""

    topic_id: str = Field(description="Identity of the topic these hits belong to.", examples=["t1"])
    query: str = Field(description="The topic title the hits were matched against.", examples=["Budget and heating plan"])
    hits: list[KnowledgeHit] = Field(default_factory=list, description="Matching notes, best first.")


class KnowledgeIntent(KnowledgeSnapshot):
    """`knowledge:<topic_id>`: the knowledge-link block's view intent
    (kind `knowledge`, issue #148); the same shape as
    `StageStateSnapshot.knowledge`, plus the envelope's `kind`/`id`."""

    kind: Literal["knowledge"] = "knowledge"
    id: str = Field(description="Identity a user action refers back to.", examples=["knowledge:t1"])


class ListenIntent(BaseModel):
    """`listen:room`: the call-window block's view intent (kind `listen`,
    issue #180, ADR 0024); the same shape as `StageStateSnapshot.listen`."""

    kind: Literal["listen"] = "listen"
    id: str = Field(description="Identity a user action refers back to.", examples=["listen:room"])
    state: Literal["idle", "listening"] = Field(default="idle", examples=["idle"])
    since: float | None = Field(default=None, examples=[None])
    opened_by: Literal["voice", "tap"] | None = Field(default=None, examples=[None])
    closes_in_s: float | None = Field(default=None, examples=[None])
    last_close: ListenClose | None = Field(default=None)


class TranscriptRecentIntent(BaseModel):
    """`transcript:recent`: the live-transcript block's last 10 finished
    lines (issue #181), the same shape as `StageStateSnapshot.transcript_recent`."""

    kind: Literal["transcript:recent"] = "transcript:recent"
    id: str = Field(description="Identity a user action refers back to.", examples=["VI6"])
    lines: list[TranscriptLine] = Field(description="The last 10 finished lines, oldest first.", examples=[[]])


class TranscriptPartialIntent(BaseModel):
    """`transcript:partial`: the live-transcript block's utterance in
    progress (issue #181) -- the tentative tail the stage panel shows
    grey until the matching final arrives. No snapshot field of its own:
    it is transient by design, cleared (empty `text`) the moment its
    final lands, so a surface loading mid-session simply waits for the
    next partial rather than seeing a stale one."""

    kind: Literal["transcript_partial"] = "transcript_partial"
    id: str = Field(description="Identity a user action refers back to.", examples=["transcript:partial"])
    turn_id: str = Field(description="Groups every partial of one utterance with the final that closes it.", examples=["01HX7Z"])
    speaker: str = Field(default="", description="Who is talking; empty when attribution is unsure.", examples=["Tamar"])
    text: str = Field(description="The tentative text so far; empty once the final for this turn_id has landed.", examples=["Let's park the vendor q"])
    started_at: str = Field(description="Wall-clock label of when this turn started.", examples=["2026-11-23T09:14:02+01:00"])
    speaker_confidence: float | None = Field(
        default=None,
        description="Embedding cosine of this line's audio against the best-matching enrolled voice, exactly as"
        " measured (ADR 0030); `None` when no cosine was measured for it.",
        examples=[0.4137])
    speaker_source: Literal["embedding", "label"] | None = Field(
        default=None,
        description="Where the speaker name came from: `embedding` (voice similarity), `label` (diarization or"
        " LLM attribution, no number); `None` when not attributed.",
        examples=["embedding"])


class TasksIntent(BaseModel):
    """Tasks named by the meeting, from `decisions-tasks-questions` (issue
    #129): the whole list each time, the same shape as
    `StageStateSnapshot.tasks`."""

    kind: Literal["tasks"] = "tasks"
    id: str = Field(description="Identity a user action refers back to.", examples=["VI7"])
    tasks: list[Task] = Field(description="Tasks named by the meeting so far.", examples=[[]])


class ChatIntent(ChatSnapshot):
    """`chat:room`: the meeting-chat block's view intent (kind `chat`, issue
    #208); the same shape as `StageStateSnapshot.chat`, plus the envelope's
    `kind`/`id`."""

    kind: Literal["chat"] = "chat"
    id: str = Field(description="Identity a user action refers back to.", examples=["chat:room"])


class ScreenIntent(ScreenEntry):
    """`screen:<name>`: the screens block's view intent (kind `screen`, issue
    #314); the same fields as one `ScreenEntry`, plus the envelope's
    `kind`/`id`. Emitted only for an order, never on its own."""

    kind: Literal["screen"] = "screen"
    id: str = Field(description="Identity a user action refers back to.", examples=["screen:wall-left"])


ViewIntent = Annotated[
    Union[
        PromptIntent,
        ChoiceIntent,
        TimerIntent,
        StatusIntent,
        ArtefactIntent,
        QueueIntent,
        VoiceIntent,
        ShareIntent,
        GraphIntent,
        KnowledgeIntent,
        TranscriptRecentIntent,
        TranscriptPartialIntent,
        TasksIntent,
        ListenIntent,
        ChatIntent,
        ScreenIntent,
        QuoteWallIntent,
    ],
    Field(discriminator="kind"),
]


# --------------------------------------------------------------------------
# Wall snapshot (`/wall/state.json`, surfaces/external_display/render.py)
# --------------------------------------------------------------------------


class WallTheme(BaseModel):
    """A theme cluster of one group (cue 5 on), from the wall-themes block (issue #344)."""

    id: str = Field(description="The theme's id, stable while its members are.", examples=["01-t1"])
    name: str = Field(description="The theme's name, as the block wrote it.", examples=["Light on the water"])
    term_ids: list[str] = Field(description="Wall term ids (`terms[].id`) of its members, never empty.", examples=[["w0001", "w0002"]])
    pos: dict[str, float] = Field(description="The theme anchor, `{u, v}` on the wall strip, placed by the previous theme layout.", examples=[{"u": 0.21, "v": 0.31}])


class WallThemeContrast(BaseModel):
    """A contrast pair between two terms of one group."""

    a: str = Field(description="Wall term id of one side of a contrast pair.", examples=["w0001"])
    b: str = Field(description="Wall term id of the other side.", examples=["w0003"])


class WallPoster(BaseModel):
    """A finished group's poster, which replaces the group's dot (cue 6 on)."""

    src: str = Field(description="The wall's poster route; the page appends `&t=<token>`.", examples=["/wall/poster/01?v=1"])
    w: int = Field(description="Width; with `h` only the ratio is used.", examples=[768])
    h: int = Field(description="Height; with `w` only the ratio is used.", examples=[1088])
    version: int = Field(description="Rises when the poster is composed again.", examples=[1])
    title: str = Field(description="The poster's title, empty when it has none.", examples=["The Lake Keeps Its Names"])


class FeedbackWallTerm(BaseModel):
    """One feedback keyword of one table on the room-wide graph."""

    id: str = Field(description="`f_<slug>` of a feedback keyword; one term per keyword across all tables.", examples=["f_lantern"])
    label: str = Field(description="The keyword as said.", examples=["Lantern"])
    weight: int = Field(description="How many tables named it.", examples=[2])
    table: str = Field(description="The lowest table that named it.", examples=["01"])
    tables: list[str] = Field(description="The tables that named it, ascending.", examples=[["01", "02"]])
    pos: dict[str, float] = Field(description="Its place on the room strip, `{u, v}`.", examples=[{"u": 0.4, "v": 0.55}])


class FeedbackWallLink(BaseModel):
    """A link between two feedback terms. Empty for now: today's intents produce no cross-table similarity links."""

    a: str = Field(description="A feedback term id.", examples=["f_lantern"])
    b: str = Field(description="The other feedback term id.", examples=["f_harbour"])


class FeedbackWallPoster(WallPoster):
    """A finished table's poster on the feedback round's wall."""

    table: str = Field(description="The poster's table, frozen at its group's spot.", examples=["01"])


class FeedbackWall(BaseModel):
    """The closing feedback round's room-wide graph (cue 8 on): no group and no person
    node; links stay empty for now (cross-table similarity links are not produced by today's intents)."""

    active: bool = Field(description="Always true while present.", examples=[True])
    version: int = Field(description="Rises when the terms or themes change.", examples=[1])
    terms: list[FeedbackWallTerm] = Field(description="Feedback keywords per table.", examples=[[]])
    links: list[FeedbackWallLink] = Field(description="Links between feedback terms; empty for now.", examples=[[]])
    themes: list[WallTheme] = Field(description="Group themes carried over by matching words; `term_ids` are feedback term ids.", examples=[[]])
    contrasts: list[WallThemeContrast] = Field(description="Room-wide contrast pairs; empty until a producer exists.", examples=[[]])
    posters: list[FeedbackWallPoster] = Field(description="Every finished table's poster.", examples=[[]])


class WallGroup(BaseModel):
    """One table's group on the wall. Fields not listed here are passed through unmodelled."""

    model_config = ConfigDict(extra="allow")
    table: str = Field(description="The table, two digits.", examples=["01"])
    terms: list[str] = Field(default_factory=list, description="Labels of its shown terms.", examples=[["lantern"]])
    term_ids: list[str] = Field(default_factory=list, description="Wall ids of its shown terms.", examples=[["w0001"]])
    poster: WallPoster | None = Field(default=None, description="Its poster; absent in the feedback round (see `FeedbackWall.posters`).")
    themes: list[WallTheme] | None = Field(default=None, description="Its theme clusters; absent without a wall-themes round.")
    theme_contrasts: list[WallThemeContrast] | None = Field(default=None, description="Contrast pairs between its terms.")
    themes_version: int | None = Field(default=None, description="1 at the first theme set, rises on change.", examples=[1])


class WallStateSnapshot(BaseModel):
    """`/wall/state.json` of the External Display. Only the parts surfaces build on for the
    one-day format's cues 5-9 are modelled (issue #344); every other key passes through."""

    model_config = ConfigDict(extra="allow")
    groups: list[WallGroup] = Field(default_factory=list, description="One entry per table with a wall spot.")
    feedback_wall: FeedbackWall | None = Field(default=None, description="Present in the feedback round only.")
    feedback_round: bool | None = Field(default=None, description="True from the feedback cue on.", examples=[True])
    goodbye: bool | None = Field(default=None, description="True at the goodbye cue: the QR plates show.", examples=[True])
    room_cue_index: int | None = Field(default=None, description="The cue's position in the phase bar.", examples=[9])


# --------------------------------------------------------------------------
# User actions (ADR 0006: a surface sends these back)
# --------------------------------------------------------------------------


class ChooseAction(BaseModel):
    kind: Literal["choose"] = "choose"
    intent_id: str = Field(description="The choice intent this responds to.", examples=["VI2"])
    option: str = Field(description="The chosen option.", examples=["Timeline"])


class AcceptAction(BaseModel):
    kind: Literal["accept"] = "accept"
    intent_id: str = Field(description="The intent being accepted.", examples=["VI1"])


class RejectAction(BaseModel):
    kind: Literal["reject"] = "reject"
    intent_id: str = Field(description="The intent being rejected.", examples=["VI1"])
    reason: str | None = Field(default=None, description="Why it was rejected, if given.", examples=[None])


class EditAction(BaseModel):
    kind: Literal["edit"] = "edit"
    intent_id: str = Field(description="The intent whose text is being edited.", examples=["VI1"])
    text: str = Field(description="The edited text.", examples=["What is one worry for today?"])


class TapAction(BaseModel):
    kind: Literal["tap"] = "tap"
    intent_id: str | None = Field(default=None, description="The intent tapped, if any; a navigation tap has none.", examples=["VI4"])
    target: str = Field(description="What was tapped.", examples=["status-badge"])
    payload: dict | None = Field(
        default=None,
        description="Extra data the tap carries, e.g. `{\"op\": \"request\"}` "
        "for a `queue:room` floor request (issue #183). `None` for a plain tap.",
        examples=[{"op": "request"}],
    )


class VoiceAction(BaseModel):
    kind: Literal["voice"] = "voice"
    intent_id: str | None = Field(default=None, description="The intent the spoken command responds to, if any.", examples=["VI2"])
    text: str = Field(description="What was recognised.", examples=["timeline"])
    confidence: float | None = Field(default=None, description="Recognition confidence, 0..1, if known.", examples=[0.92])


class MessageAction(BaseModel):
    kind: Literal["message"] = "message"
    intent_id: str = Field(
        description="The intent this message responds to; `chat:room` for a"
        " meeting-chat message (issue #208), the only one live mode accepts.",
        examples=["chat:room"],
    )
    person: str = Field(
        default="",
        description="Ignored in live mode: the person is the server-assigned"
        " `cothinker_pid` cookie, never a value the surface sends.",
        examples=[""],
    )
    text: str = Field(
        max_length=MESSAGE_MAX_CHARS,
        description=f"What was typed; at most {MESSAGE_MAX_CHARS} characters.",
        examples=["Compare X and Y as an interactive page on the stage."],
    )


UserAction = Annotated[
    Union[ChooseAction, AcceptAction, RejectAction, EditAction, TapAction, VoiceAction, MessageAction],
    Field(discriminator="kind"),
]
