import json
import sys


def send(**message: object) -> None:
    print(json.dumps(message), flush=True)


def shout(text: str) -> None:
    print(text, file=sys.stderr, flush=True)


shout('{"type": "output"')
send(type="ready", plugin="example/plugin", version="1.0.0", protocol=1)
shout("x" * 200_000)
send(
    type="output",
    number=1,
    output="utterance",
    item="u-1",
    status="final",
    content={"text": "Only this counts."},
)
shout("one line without an end")
sys.stdin.read()
