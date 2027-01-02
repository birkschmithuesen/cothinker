import json

from tests.client import Client
from tests.invented_setup import Json
from tests.kernel import ROOT

EXAMPLE = ROOT / "setups" / "example.json"
TEXT_FILE = ROOT / "meetings-text" / "example.jsonl"
LINES: list[Json] = [json.loads(line) for line in TEXT_FILE.read_text().splitlines()]


def wait_until_everything_is_said_and_answered(client: Client) -> None:
    client.wait_for(lambda: len(client.entries("transcript")) == len(LINES))
    client.wait_for(lambda: len(client.entries("chat")) == 4)
