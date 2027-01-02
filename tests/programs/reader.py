import json
import sys


def send(**message: object) -> None:
    print(json.dumps(message), flush=True)


done_after, done_up_to = map(int, sys.argv[1:])
received: list[int] = []
send(type="ready", plugin="example/reader", version="1.0.0", protocol=1)
for line in sys.stdin:
    message = json.loads(line)
    if message["type"] == "input":
        received.append(message["entry"])
        if len(received) == done_after:
            send(type="done", input="utterance", entry=received[done_up_to - 1])
    if message["type"] == "stop":
        break
    if message["type"] == "time":
        send(type="state", state={"received": len(received), "time": message["time"]})
