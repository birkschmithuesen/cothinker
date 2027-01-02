import json
from pathlib import Path

import pytest

from tests.conftest import ReturnTo, StartMeeting, Steer
from tests.example_meeting import (
    EXAMPLE,
    LINES,
    wait_until_everything_is_said_and_answered,
)
from tests.invented_plugins import (
    playback_of_sentences,
    playback_of_two,
    program,
    reader,
    speech_saying,
)
from tests.invented_setup import TEXT, fields, input_, plugin, setup, write_setup
from tests.kernel import cothinker
from tests.meeting import Meeting
from tests.same_result import result
from tests.steered import received, watch


def kill_after(meeting: Meeting, item: str) -> None:
    client = meeting.watch("transcript")
    client.wait_for(lambda: item in client.items("transcript"))
    meeting.kill_kernel()


def test_a_meeting_whose_kernel_was_killed_goes_on_without_a_lost_or_doubled_utterance(
    start_meeting: StartMeeting, return_to: ReturnTo
) -> None:
    undisturbed = start_meeting(EXAMPLE).watch("speech", "transcript", "chat")
    wait_until_everything_is_said_and_answered(undisturbed)
    meeting = start_meeting(EXAMPLE, speed=60)
    for last_heard in ("u-2", "u-6"):
        kill_after(meeting, last_heard)
        meeting = return_to(meeting)
    client = meeting.watch("speech", "transcript", "chat")
    wait_until_everything_is_said_and_answered(client)
    for node in ("speech", "transcript"):
        assert result(client.entries(node)) == result(undisturbed.entries(node))
    assert sorted(client.items("chat")) == sorted(undisturbed.items("chat"))


def test_every_plugin_hears_that_the_meeting_is_continued_and_gets_its_state_back(
    start_meeting: StartMeeting, return_to: ReturnTo, steer: Steer, tmp_path: Path
) -> None:
    speech, notes = steer(state=TEXT), steer(inputs=[input_()], state=TEXT)
    file = write_setup(
        tmp_path, setup(), speech=speech.definition, notes=notes.definition
    )
    meeting = start_meeting(file)
    client = watch(meeting, "speech", "notes")
    assert (speech.start["continued"], notes.start["continued"]) == (False, False)
    speech.send("state", state={"text": "Two lines said"})
    speech.say("u-1", "final", text="Good morning.")
    client.wait_for(lambda: len(received(client, "notes")) == 1)
    first = received(client, "notes")[0]
    one_read = {"text": "One entry read"}
    notes.send("done", input="utterance", entry=first["entry"], state=one_read)
    client.wait_for(lambda: client.state("notes") == one_read)
    speech.say("u-2", "final", text="Hello.")
    client.wait_for(lambda: len(received(client, "notes")) == 2)
    meeting.kill_kernel()
    speech.expect_a_new_start()
    notes.expect_a_new_start()

    client = watch(return_to(meeting), "speech", "notes")
    assert (speech.start["continued"], notes.start["continued"]) == (True, True)
    assert speech.start["state"] == {"text": "Two lines said"}
    assert notes.start["state"] == one_read
    client.wait_for(lambda: len(received(client, "notes")) == 3)
    assert received(client, "notes")[-1] == received(client, "notes")[-2]
    assert received(client, "notes")[-1]["item"] == "u-2"


def test_the_clock_goes_on_from_the_last_recorded_time_and_the_numbers_jump_ahead(
    start_meeting: StartMeeting, return_to: ReturnTo, steer: Steer, tmp_path: Path
) -> None:
    speech, notes = steer(), steer(inputs=[input_()])
    file = write_setup(
        tmp_path, setup(), speech=speech.definition, notes=notes.definition
    )
    meeting = start_meeting(file)
    client = watch(meeting, "speech", "notes")
    for item in ("u-1", "u-2"):
        speech.say(item, "final", text="Good morning.")
    client.wait_for(lambda: len(received(client, "notes")) == 2)
    speech.say("u-3", "final", colour="red")
    client.wait_for(lambda: len(received(client, "speech")) == 1)
    client.send("call", call="m-1", node="ghost", function="ask", argument={})
    client.wait_for(lambda: client.newest("receipt") is not None)
    meeting.kill_kernel()
    recorded = meeting.log()
    assert [line["type"] for line in recorded[-3:]] == ["rejected", "output", "call"]
    last_entry, last_time = recorded[-2]["entry"], recorded[-1]["time"]
    speech.expect_a_new_start()
    notes.expect_a_new_start()

    meeting = return_to(meeting)
    client = watch(meeting, "speech")
    assert speech.start["time"] == last_time > 0
    assert speech.start["next_output"] == 1005
    assert notes.start["time"] >= last_time
    assert notes.start["next_output"] == 1003
    speech.say("u-3", "final", text="Good evening.")
    client.wait_for(lambda: "u-3" in client.items("speech"))
    said = client.entries("speech")[-1]
    assert said["id"] == "speech:1005"
    assert said["time"] >= last_time
    assert meeting.log()[len(recorded)]["entry"] == last_entry + 1001


def test_a_meeting_comes_back_with_the_setup_and_the_beginning_it_had(
    start_meeting: StartMeeting, return_to: ReturnTo, tmp_path: Path
) -> None:
    speech = speech_saying({"text": "Good morning."}, type_=TEXT)
    file = write_setup(tmp_path, setup(nodes=[], wires=[]), speech=speech)
    meeting = start_meeting(file)
    client = meeting.watch("speech")
    client.wait_for(lambda: client.items("speech") == ["u-1"])
    meeting.kill_kernel()
    file.write_text(json.dumps(setup(speech={"plugin": "notes", "configuration": {}})))

    returned = return_to(meeting).watch("speech")
    returned.wait_for(lambda: returned.newest("snapshot") is not None)
    assert returned.messages[0] == client.messages[0]
    assert returned.entries() == client.entries()


def test_a_plugin_that_had_read_many_lost_open_versions_still_gets_new_entries(
    start_meeting: StartMeeting, return_to: ReturnTo, steer: Steer, tmp_path: Path
) -> None:
    speech = steer()
    notes = plugin(command=program("last_read"), inputs=[input_()], state=TEXT)
    file = write_setup(tmp_path, setup(), speech=speech.definition, notes=notes)
    meeting = start_meeting(file)
    client = meeting.watch("notes")
    for number in range(1, 1201):
        speech.say("u-1", "open", text=f"Good {number}")
    client.wait_for(lambda: client.state("notes") == {"text": "Good 1200"})
    meeting.kill_kernel()
    speech.expect_a_new_start()

    client = return_to(meeting).watch("notes")
    speech.say("u-1", "final", text="Good morning.")
    client.wait_for(lambda: client.state("notes") == {"text": "Good morning."})


def test_a_paused_meeting_stays_paused_and_goes_on_from_the_same_spot(
    start_meeting: StartMeeting, return_to: ReturnTo, tmp_path: Path
) -> None:
    due_during_the_pause = 150
    speech = playback_of_two(tmp_path, second_ends_at=due_during_the_pause)
    file = write_setup(tmp_path, setup(speech=speech), notes=reader())
    meeting = start_meeting(file, speed=100)
    client = meeting.watch("speech", "notes")

    def meeting_times() -> list[float]:
        return [
            message["state"]["time"]
            for message in client.messages
            if message.get("node") == "notes" and message.get("state")
        ]

    client.wait_for(lambda: len(meeting_times()) > 5)
    assert meeting.command("pause").returncode == 0
    client.wait_for(lambda: "paused_at" in (client.state("speech") or {}))
    paused_at = (client.state("speech") or {})["paused_at"]
    client.wait_for(lambda: meeting_times()[-1] > paused_at + 40)
    meeting.kill_kernel()

    meeting = return_to(meeting)
    assert meeting.command("status").stdout.splitlines()[1:3] == [
        "Status: paused",
        "Listening: no",
    ]
    client = watch(meeting, "speech", "notes")
    client.wait_for(lambda: meeting_times()[-1] > due_during_the_pause + 10)
    assert meeting_times() == sorted(meeting_times())
    assert client.items("speech") == ["u-1"]
    assert meeting.command("resume").returncode == 0
    client.wait_for(lambda: client.items("speech") == ["u-1", "u-2"])
    first, second = client.entries("speech")
    assert first["content"]["t_end"] == 1
    assert second["content"]["t_end"] >= 2 * due_during_the_pause + 10 - paused_at


def test_the_clock_does_not_go_back_behind_the_beginning_of_a_pause(
    start_meeting: StartMeeting, return_to: ReturnTo, steer: Steer, tmp_path: Path
) -> None:
    speech, notes = steer(), steer()
    file = write_setup(
        tmp_path, setup(wires=[]), speech=speech.definition, notes=notes.definition
    )
    meeting = start_meeting(file, speed=30)
    client = watch(meeting, "speech", "notes")
    speech.crash_until_it_has_failed()
    client.wait_for(lambda: client.status("speech") == "failed")
    assert meeting.command("pause").returncode == 0
    meeting.kill_kernel()
    notes.expect_a_new_start()

    client = watch(return_to(meeting), "speech")
    client.wait_for(lambda: len(received(client, "speech")) == 1)
    [pause] = received(client, "speech")
    assert notes.start["time"] >= pause["time"] > 0


def refused_return(meeting_id: str, data: Path) -> str:
    refused = cothinker("return", meeting_id, "--data", data, "--port", "0")
    assert (refused.returncode, refused.stdout) == (1, "")
    return refused.stderr


def test_refuses_to_return_to_a_meeting_that_a_person_ended(
    start_meeting: StartMeeting,
) -> None:
    meeting = start_meeting(EXAMPLE)
    assert meeting.command("end").returncode == 0
    meeting.kill_kernel()
    assert refused_return(meeting.id, meeting.folder.parent) == (
        "Can't return to the meeting: a person has ended it\n"
    )


@pytest.mark.parametrize("meeting_id", ["2026-12-28-1432-k7f3", "..", ""])
def test_refuses_an_unknown_meeting_id(tmp_path: Path, meeting_id: str) -> None:
    (tmp_path / "meetings").mkdir()
    assert refused_return(meeting_id, tmp_path / "meetings") == (
        f"Can't return to the meeting: {tmp_path / 'meetings'} "
        f"holds no meeting with the ID {meeting_id}\n"
    )


def test_refuses_to_return_to_a_meeting_that_still_runs(
    start_meeting: StartMeeting,
) -> None:
    meeting = start_meeting(EXAMPLE)
    assert refused_return(meeting.id, meeting.folder.parent) == (
        "Can't return to the meeting: it is still running\n"
    )
    assert meeting.command("status").returncode == 0


def test_a_half_written_last_line_and_a_half_replaced_file_do_no_harm(
    start_meeting: StartMeeting, return_to: ReturnTo
) -> None:
    meeting = start_meeting(EXAMPLE, speed=60)
    kill_after(meeting, "u-2")
    whole = meeting.log()
    with (meeting.folder / "log.jsonl").open("a") as log:
        log.write(json.dumps(whole[-1])[:-20])
    (meeting.folder / "meeting.draft").write_text('{"started_at": "20')
    (meeting.folder / "nodes" / "transcript.draft").write_text('{"bookmarks": {')

    meeting = return_to(meeting)
    client = meeting.watch("speech", "transcript", "chat")
    wait_until_everything_is_said_and_answered(client)
    log = meeting.log()
    assert log[: len(whole)] == whole
    assert [line["item"] for line in log if line["from"]["node"] == "speech"] == [
        f"u-{number}" for number in range(1, len(LINES) + 1)
    ]


@pytest.mark.parametrize("name", ["log.jsonl", "meeting.json", "nodes/speech.json"])
def test_says_which_file_of_the_meeting_is_broken(
    start_meeting: StartMeeting, name: str
) -> None:
    meeting = start_meeting(EXAMPLE)
    client = meeting.watch("speech")
    client.wait_for(lambda: client.state("speech") is not None)
    meeting.kill_kernel()
    file = meeting.folder / name
    file.write_text("Good morning\n" + file.read_text())
    reason = refused_return(meeting.id, meeting.folder.parent)
    assert reason.startswith(f"Can't return to the meeting: {file} is broken: ")
    assert reason.endswith("at line 1 column 1\n")


def test_a_question_that_waited_when_the_kernel_was_killed_is_still_answered(
    start_meeting: StartMeeting, return_to: ReturnTo, example: Path
) -> None:
    meeting = start_meeting(example, speed=1)
    client = meeting.watch("chat")
    client.wait_for(lambda: client.status("chat") == "running")
    asked = {"text": "Is the cellar dry?", "name": "Robin", "reference": "m-1"}
    client.send("call", call="m-1", node="chat", function="ask", argument=asked)
    client.wait_for(lambda: bool((client.state("chat") or {}).get("waiting")))
    meeting.kill_kernel()

    client = return_to(meeting).watch("chat")
    client.wait_for(lambda: len(client.entries("chat")) == 2)
    question, answer = client.entries("chat")
    assert (question["item"], answer["item"]) == ("q-m-1", "a-q-m-1")
    assert answer["content"] == {
        "in_reply_to": question["id"],
        "text": "Fixed answer to: Is the cellar dry?",
    }


def test_a_meeting_that_was_switched_off_goes_on(
    start_meeting: StartMeeting, return_to: ReturnTo
) -> None:
    meeting = start_meeting(EXAMPLE, speed=60)
    client = meeting.watch("transcript")
    client.wait_for(lambda: "u-2" in client.items("transcript"))
    assert meeting.command("stop", "--anyway").returncode == 0
    assert meeting.kernel.wait(timeout=5) == 0
    before = meeting.log()

    meeting = return_to(meeting)
    client = meeting.watch("speech", "transcript", "chat")
    wait_until_everything_is_said_and_answered(client)
    assert client.items("speech") == [f"u-{n}" for n in range(1, len(LINES) + 1)]
    assert client.items("transcript") == client.items("speech")
    assert meeting.log()[: len(before)] == before


def test_the_meeting_folder_survives_a_return_that_fails(
    start_meeting: StartMeeting, return_to: ReturnTo, tmp_path: Path
) -> None:
    speech = playback_of_sentences(tmp_path, 1)
    file = write_setup(tmp_path, setup(speech=speech, nodes=[], wires=[]))
    meeting = start_meeting(file)
    client = meeting.watch("speech")
    client.wait_for(lambda: client.items("speech") == ["u-1"])
    meeting.kill_kernel()
    text_file = tmp_path / "text.jsonl"
    text_file.rename(tmp_path / "elsewhere.jsonl")
    assert "The meeting did not start: the speech layer ended with" in (
        refused_return(meeting.id, meeting.folder.parent)
    )
    (tmp_path / "elsewhere.jsonl").rename(text_file)
    client = return_to(meeting).watch("speech")
    client.wait_for(lambda: client.newest("snapshot") is not None)
    assert client.items("speech") == ["u-1"]


def test_the_log_comes_back_exactly_as_it_was(
    start_meeting: StartMeeting, return_to: ReturnTo, tmp_path: Path
) -> None:
    numbers = [number / 7 for number in range(1000)]
    content = {"numbers": numbers}
    type_ = fields({"numbers": {"type": "array", "items": {"type": "number"}}})
    speech = speech_saying(content, type_=type_)
    file = write_setup(tmp_path, setup(nodes=[], wires=[]), speech=speech)
    meeting = start_meeting(file)
    client = meeting.watch("speech")
    client.wait_for(lambda: client.items("speech") == ["u-1"])
    meeting.kill_kernel()
    client = return_to(meeting).watch("speech")
    client.wait_for(lambda: client.newest("snapshot") is not None)
    assert [entry["content"] for entry in client.entries("speech")] == [content]
