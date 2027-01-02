import json
import sys


def send(**message: object) -> None:
    print(json.dumps(message), flush=True)


send(type="ready", plugin="example/last-read", version="1.0.0", protocol=1)
for line in sys.stdin:
    message = json.loads(line)
    if message["type"] == "input":
        send(
            type="done",
            input=message["input"],
            entry=message["entry"],
            state={"text": message["content"]["text"]},
        )
