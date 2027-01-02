import json
import sys


def send(**message: object) -> None:
    print(json.dumps(message), flush=True)


send(type="ready", plugin="example/last-words", version="1.0.0", protocol=1)
for line in sys.stdin:
    if json.loads(line)["type"] == "stop":
        break
for number in range(1, 101):
    send(
        type="output",
        number=number,
        output="utterance",
        item=f"u-{number}",
        status="final",
        content={"text": "Goodbye. " * 2_000},
    )
