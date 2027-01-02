import json
import sys
import time


def send(**message: object) -> None:
    print(json.dumps(message), flush=True)


send(type="ready", plugin="example/slow-repeater", version="1.0.0", protocol=1)
number = 0
for line in sys.stdin:
    message = json.loads(line)
    if message["type"] == "input":
        time.sleep(0.2)
        number += 1
        send(
            type="output",
            number=number,
            output="utterance",
            item=message["item"],
            status=message["status"],
            content=message["content"],
        )
        send(type="done", input=message["input"], entry=message["entry"])
