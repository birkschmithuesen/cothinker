from collections import defaultdict
from typing import Any

from tests.client import Client
from tests.example_meeting import wait_until_everything_is_said_and_answered
from tests.invented_setup import Json

type Result = dict[tuple[str, str], list[tuple[str, str, Any, Any]]]


def result(entries: list[Json]) -> Result:
    items = {entry["id"]: entry["item"] for entry in entries}
    outputs: Result = defaultdict(list)
    for entry in entries:
        if entry["status"] == "open":
            continue
        content = dict(entry["content"])
        question = items.get(content.pop("in_reply_to", None))
        source = entry["from"]["node"], entry["from"]["output"]
        outputs[source].append((entry["item"], entry["status"], content, question))
    return outputs


def whole_result(client: Client) -> Result:
    wait_until_everything_is_said_and_answered(client)
    return result(client.entries())
