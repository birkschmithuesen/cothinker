"""Example states of the meet-dev page (issue #312): a transcript with an
unattributed line and an utterance in progress, and a chat exchange. Shared
by the page's tests and by `python -m surfaces.meet_dev.screenshots`."""
from __future__ import annotations

from surfaces.contract.fixtures import Frame, load_scenario
from surfaces.contract.models import (
    ChatIntent, ChatMessage, ChatSnapshot, StageStateSnapshot, TranscriptLine,
    TranscriptPartialSnapshot, TranscriptRecentIntent,
)

LINES = [
    TranscriptLine(speaker="Mira", started_at="2026-12-05T10:00:00+01:00", text="Let us start with the budget.",
                   speaker_confidence=0.62, speaker_source="embedding"),
    TranscriptLine(speaker="", started_at="2026-12-05T10:00:05+01:00", text="Somebody agreed from the back."),
    TranscriptLine(speaker="Jonas", started_at="2026-12-05T10:00:09+01:00", text="Fine, then the venue.",
                   speaker_confidence=0.31, speaker_source="embedding"),
]
PARTIAL = TranscriptPartialSnapshot(turn_id="t-4", speaker="Tamar", text="And the catering is",
                                    started_at="2026-12-05T10:00:12+01:00")
QUESTION = ChatMessage(id="p-a-1", role="participant", name="Person A", text="Summarise the budget part.",
                       at="2026-12-05T10:00:20+01:00", status="answered")
ANSWER = ChatMessage(id="agent-p-a-1", role="agent", text="The budget was agreed in principle.",
                     at="2026-12-05T10:00:30+01:00", reply_to="p-a-1", status="answered")


def snapshot(lines=LINES, partial=PARTIAL, messages=(QUESTION, ANSWER)) -> StageStateSnapshot:
    base = load_scenario("meeting")[0].snapshot
    return base.model_copy(update={
        "transcript_recent": list(lines), "transcript_partial": partial,
        "chat": ChatSnapshot(messages=list(messages))})


def frames(**kw) -> list[Frame]:
    state = snapshot(**kw)
    return [Frame(delay_s=0.2, snapshot=state, view_intents=[
        TranscriptRecentIntent(id="VI9", lines=state.transcript_recent),
        ChatIntent(id="chat:room", messages=state.chat.messages)])]
