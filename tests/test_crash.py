from pathlib import Path
from time import monotonic

import pytest

from tests.client import Client
from tests.conftest import StartMeeting, Steer
from tests.example_meeting import EXAMPLE
from tests.invented_plugins import program, reader, repeater_of
from tests.invented_setup import (
    TEXT,
    input_,
    node,
    plugin,
    setup,
    wire,
    write_setup,
)
from tests.steered import Steered, received, watch


def statuses(client: Client, node: str) -> list[str]:
    return [
        message["status"]
        for message in client.messages
        if message.get("node") == node and "status" in message
    ]


@pytest.mark.parametrize("crashing", ["speech", "notes"])
@pytest.mark.parametrize("how", ["exit", "leave a child behind", "a broken message"])
def test_a_crashed_program_is_started_again(
    start_meeting: StartMeeting, steer: Steer, tmp_path: Path, crashing: str, how: str
) -> None:
    programs = {"speech": steer(), "notes": steer(inputs=[input_()])}
    definitions = {name: program.definition for name, program in programs.items()}
    file = write_setup(tmp_path, setup(), **definitions)
    client = watch(start_meeting(file), crashing)
    programs[crashing].say("u-1", "final", text="Good morning.")
    programs[crashing].crash(how)
    programs[crashing].say("u-2", "final", text="Hello again.")
    client.wait_for(lambda: "u-2" in client.items(crashing))
    assert client.items(crashing) == ["u-1", "u-2"]
    assert statuses(client, crashing)[-3:] == ["running", "starting", "running"]


def test_all_that_a_program_said_before_it_exited_counts(
    start_meeting: StartMeeting, steer: Steer, tmp_path: Path
) -> None:
    speech = steer()
    file = write_setup(tmp_path, setup(nodes=[], wires=[]), speech=speech.definition)
    client = watch(start_meeting(file), "speech")
    items = [f"u-{number}" for number in range(1, 501)]
    for item in items:
        speech.say(item, "final", text="Goodbye. " * 100)
    speech.crash("leave a child behind")
    client.wait_for(lambda: statuses(client, "speech")[-2:] == ["starting", "running"])
    assert client.items("speech") == items


def test_a_program_that_is_not_ready_after_30_seconds_is_started_again(
    start_meeting: StartMeeting, steer: Steer, tmp_path: Path
) -> None:
    command = program("silent_once", str(tmp_path / "memory"))
    file = write_setup(
        tmp_path,
        setup(),
        speech=steer().definition,
        notes=plugin(command=command, inputs=[input_()]),
    )
    meeting = start_meeting(file)
    client = watch(meeting, "notes")
    client.wait_for(lambda: client.status("notes") == "running", patience=60)
    assert statuses(client, "notes")[-2:] == ["starting", "running"]
    assert "The plugin node notes was not ready within 30 seconds" in meeting.errors


def test_restarts_come_at_once_after_5_seconds_and_after_30_seconds_and_then_stop(
    start_meeting: StartMeeting, steer: Steer, tmp_path: Path
) -> None:
    speech, notes = steer(), steer(inputs=[input_()])
    file = write_setup(
        tmp_path, setup(), speech=speech.definition, notes=notes.definition
    )
    client = watch(start_meeting(file, speed=20), "notes")
    started: list[float] = []
    for item in ("u-1", "u-2", "u-3", "u-4"):
        notes.say(item, "final", text="Goodbye.")
        started.append(notes.start["time"])
        notes.crash("a broken message")
    client.wait_for(lambda: client.status("notes") == "failed")
    crashed = [entry["time"] for entry in client.entries("notes")]
    waits = [
        start - crash for crash, start in zip(crashed[:3], started[1:], strict=True)
    ]
    assert waits[0] < 5 <= waits[1] < 30 <= waits[2]
    assert statuses(client, "notes")[-7:] == ["starting", "running"] * 3 + ["failed"]


def setup_with_a_clock(folder: Path, speech: Steered, notes: Steered) -> Path:
    return write_setup(
        folder,
        setup(
            nodes=[node(), node("clock", plugin="clock")],
            wires=[wire(), wire(to=("clock", "utterance"))],
        ),
        speech=speech.definition,
        notes=notes.definition,
        clock=reader(),
    )


def wait_until_the_clock_shows(client: Client, time: float) -> None:
    client.wait_for(lambda: (client.state("clock") or {"time": 0})["time"] > time)


def test_a_minute_of_running_well_wipes_out_earlier_crashes(
    start_meeting: StartMeeting, steer: Steer, tmp_path: Path
) -> None:
    speech, notes = steer(), steer(inputs=[input_()])
    file = setup_with_a_clock(tmp_path, speech, notes)
    client = watch(start_meeting(file, speed=100), "notes", "clock")
    for _ in range(2):
        notes.crash()
    notes.say("u-1", "final", text="I run well.")
    client.wait_for(lambda: client.items("notes") == ["u-1"])
    running_since = client.entries("notes")[0]["time"]
    wait_until_the_clock_shows(client, running_since + 60)
    for _ in range(3):
        notes.crash()
    notes.say("u-2", "final", text="I am back.")
    client.wait_for(lambda: client.items("notes") == ["u-1", "u-2"])
    assert "failed" not in statuses(client, "notes")


def test_less_than_a_minute_of_running_well_wipes_out_nothing(
    start_meeting: StartMeeting, steer: Steer, tmp_path: Path
) -> None:
    speech, notes = steer(), steer(inputs=[input_()])
    file = setup_with_a_clock(tmp_path, speech, notes)
    client = watch(start_meeting(file, speed=20), "notes", "clock")
    for _ in range(3):
        notes.crash()
    runs_since = notes.start["time"]
    wait_until_the_clock_shows(client, runs_since + 30)
    notes.crash()
    client.wait_for(
        lambda: (
            statuses(client, "notes")[-7:] == ["starting", "running"] * 3 + ["failed"]
        )
    )


def test_a_restarted_plugin_gets_its_state_its_next_number_and_its_unfinished_entries(
    start_meeting: StartMeeting, steer: Steer, tmp_path: Path
) -> None:
    speech, notes = steer(), steer(inputs=[input_()], state=TEXT)
    file = write_setup(
        tmp_path, setup(), speech=speech.definition, notes=notes.definition
    )
    client = watch(start_meeting(file), "notes")
    for item in ("u-1", "u-2", "u-3"):
        speech.say(item, "final", text="Good morning.")
    client.wait_for(lambda: len(received(client, "notes")) == 3)
    first, second, third = received(client, "notes")
    one_read = {"text": "One entry read"}
    notes.send("done", input="utterance", entry=first["entry"], state=one_read)
    notes.say("n-1", "final", text="These words still count.")
    notes.crash()
    assert notes.start["state"] == one_read
    assert notes.start["next_output"] == 5
    client.wait_for(lambda: len(received(client, "notes")) == 5)
    assert received(client, "notes")[3:] == [second, third]
    notes.say("n-1", "final", text="These words are repeated.")
    notes.say("n-2", "final", text="These words are new.")
    client.wait_for(lambda: "n-2" in client.items("notes"))
    said = [entry for entry in client.entries("notes") if entry["item"][0] == "n"]
    assert [entry["content"]["text"] for entry in said] == [
        "These words still count.",
        "These words are new.",
    ]


def test_open_items_become_cut_and_the_restarted_program_can_finish_them(
    start_meeting: StartMeeting, steer: Steer, tmp_path: Path
) -> None:
    speech = steer()
    file = write_setup(
        tmp_path, setup(), speech=speech.definition, notes=repeater_of(TEXT)
    )
    meeting = start_meeting(file)
    client = watch(meeting, "speech", "notes")

    def passed_on(item: str, status: str) -> bool:
        return (item, status) in [
            (entry["item"], entry["status"]) for entry in client.entries("notes")
        ]

    speech.say("u-1", "open", text="Good")
    speech.say("u-1", "open", text="Good morning")
    speech.say("u-2", "final", text="Hello.")
    client.wait_for(lambda: passed_on("u-1", "open"))
    speech.crash()
    client.wait_for(lambda: passed_on("u-1", "cut"))
    _, open_, finished, cut = client.entries("speech")
    assert cut == {**open_, "entry": cut["entry"], "time": cut["time"], "status": "cut"}
    assert cut["time"] >= finished["time"]
    speech.say("u-1", "final", text="Good morning.")
    client.wait_for(lambda: passed_on("u-1", "final"))
    logged = [line for line in meeting.log() if line["from"]["node"] == "speech"]
    assert [(line["item"], line["status"]) for line in logged] == [
        ("u-2", "final"),
        ("u-1", "cut"),
        ("u-1", "final"),
    ]


def test_a_failed_plugin_node_leaves_the_rest_alone_until_a_person_restarts_it(
    start_meeting: StartMeeting, steer: Steer, tmp_path: Path
) -> None:
    speech, notes = steer(), steer(inputs=[input_()])
    file = write_setup(
        tmp_path,
        setup(
            nodes=[node(), node("transcript", plugin="transcript")],
            wires=[wire(), wire(to=("transcript", "utterance"))],
        ),
        speech=speech.definition,
        notes=notes.definition,
        transcript=repeater_of(TEXT),
    )
    meeting = start_meeting(file, speed=30)
    client = watch(meeting, "notes", "transcript")
    notes.crash_until_it_has_failed()
    client.wait_for(lambda: client.status("notes") == "failed")
    speech.say("u-1", "final", text="Good morning.")
    client.wait_for(lambda: client.items("transcript") == ["u-1"])
    assert watch(meeting, "notes").status("notes") == "failed"
    assert meeting.command("status").stdout.splitlines()[3:] == [
        "Status of the speech layer: running, unread entries: 0",
        "Status of the plugin node notes: failed, unread entries: 1",
        "Status of the plugin node transcript: running, unread entries: 0",
    ]

    restart = meeting.command("restart", "notes")
    assert (restart.returncode, restart.stderr) == (0, "")
    assert restart.stdout == "The plugin node notes is started again\n"
    client.wait_for(lambda: len(received(client, "notes")) == 1)
    assert received(client, "notes")[0]["item"] == "u-1"
    assert statuses(client, "notes")[-3:] == ["failed", "starting", "running"]
    notes.crash()
    notes.say("n-1", "final", text="I am back.")
    client.wait_for(lambda: "n-1" in client.items("notes"))


@pytest.mark.parametrize(
    ("name", "reason"),
    [
        ("ghost", "The setup has no plugin node ghost"),
        ("transcript", "The plugin node transcript has not failed"),
        ("speech", "The speech layer has not failed"),
    ],
)
def test_refuses_to_restart_a_plugin_node_that_has_not_failed(
    start_meeting: StartMeeting, name: str, reason: str
) -> None:
    restart = start_meeting(EXAMPLE).command("restart", name)
    assert (restart.returncode, restart.stdout) == (1, "")
    assert restart.stderr == f"{reason}\n"


def test_a_program_restarted_after_the_end_hears_of_the_end_again(
    start_meeting: StartMeeting, steer: Steer, tmp_path: Path
) -> None:
    speech = steer(state=TEXT)
    file = write_setup(tmp_path, setup(nodes=[], wires=[]), speech=speech.definition)
    meeting = start_meeting(file)
    client = watch(meeting, "speech")
    speech.send("state", state={"text": "Whether it is paused, for example"})
    assert meeting.command("pause").returncode == 0
    assert meeting.command("end").returncode == 0
    client.wait_for(lambda: {"type": "ended"} in received(client, "speech"))
    speech.crash()
    client.wait_for(lambda: received(client, "speech")[2:] == [{"type": "ended"}])


def test_everybody_sees_that_nobody_listens_until_the_speech_layer_is_back(
    start_meeting: StartMeeting, steer: Steer, tmp_path: Path
) -> None:
    speech = steer()
    file = write_setup(tmp_path, setup(nodes=[], wires=[]), speech=speech.definition)
    meeting = start_meeting(file, speed=30)
    client = meeting.connect()

    def listening() -> list[bool]:
        return [
            message["listening"]
            for message in client.messages
            if message["type"] == "meeting"
        ]

    speech.crash_until_it_has_failed()
    client.wait_for(lambda: listening() == [True, False] * 4)
    assert "Listening: no" in meeting.command("status").stdout.splitlines()
    restart = meeting.command("restart", "speech")
    assert restart.stdout == "The speech layer is started again\n"
    client.wait_for(lambda: listening()[-1])
    assert "Listening: yes" in meeting.command("status").stdout.splitlines()
    meeting.kill_kernel()
    meeting.wait_until_all_programs_are_gone()
    assert meeting.errors.splitlines() == [
        *["The speech layer ended with exit status: 1"] * 3,
        "The speech layer ended with exit status: 1 and is marked failed",
    ]


def test_a_program_that_waits_for_its_restart_does_not_hold_up_the_switch_off(
    start_meeting: StartMeeting, steer: Steer, tmp_path: Path
) -> None:
    speech, notes = steer(), steer(inputs=[input_()])
    file = write_setup(
        tmp_path, setup(), speech=speech.definition, notes=notes.definition
    )
    meeting = start_meeting(file, speed=1)
    client = watch(meeting, "notes")
    for _ in range(2):
        notes.crash()
    client.wait_for(
        lambda: statuses(client, "notes")[-4:] == ["running", "starting"] * 2
    )
    asked_at = monotonic()
    assert meeting.command("stop").returncode == 0
    assert meeting.kernel.wait(timeout=5) == 0
    assert monotonic() - asked_at < 5
    meeting.wait_until_all_programs_are_gone()
