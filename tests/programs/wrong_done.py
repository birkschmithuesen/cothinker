import json
import sys


def send(**message: object) -> None:
    print(json.dumps(message), flush=True)


send(type="ready", plugin="example/wrong-done", version="1.0.0", protocol=1)
for line in sys.stdin:
    message = json.loads(line)
    if message["type"] == "input":
        entry = message["entry"]
        send(type="done", input="utterance", entry=entry + 1, state={"text": "too far"})
        send(type="done", input="ghost", entry=entry, state={"text": "no such input"})
        send(type="done", input="utterance", entry=entry, state={"text": "right"})
