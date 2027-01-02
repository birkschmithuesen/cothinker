from pathlib import Path

from tests.client import Client
from tests.conftest import StartMeeting
from tests.invented_plugins import REPEATER, playback_of_sentences
from tests.invented_setup import Json, node, setup, write_setup


def excerpt(client: Client, type_: str, node: str) -> Json:
    already = len(client.messages)

    def arrived() -> list[Json]:
        return [
            message
            for message in client.messages[already:]
            if message["type"] == type_ and message["node"] == node
        ]

    client.wait_for(lambda: bool(arrived()))
    return arrived()[0]


def test_one_connection_watches_several_nodes_and_pages_back(
    start_meeting: StartMeeting, tmp_path: Path
) -> None:
    speech = playback_of_sentences(tmp_path, 250)
    nodes = [node(plugin=str(REPEATER))]
    meeting = start_meeting(write_setup(tmp_path, setup(speech=speech, nodes=nodes)))
    live = meeting.watch("speech", "notes")
    live.wait_for(lambda: "u-250" in live.items("notes"))
    live.wait_for(lambda: "u-250" in live.items("speech"))

    late = meeting.connect()
    for watched in ("speech", "notes"):
        late.send("watch", node=watched)
        newest = excerpt(late, "snapshot", watched)
        late.send("page", node=watched, before=newest["entries"][0]["entry"])
        older = excerpt(late, "outputs", watched)
        late.send("page", node=watched, before=older["entries"][0]["entry"])
        oldest = excerpt(late, "outputs", watched)
        parts = [oldest, older, newest]
        assert [part["more"] for part in parts] == [False, True, True]
        assert [len(part["entries"]) for part in parts] == [50, 100, 100]
        assert late.items(watched) == [f"u-{number}" for number in range(1, 251)]
