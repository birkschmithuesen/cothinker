import json
import time


def send(**message: object) -> None:
    print(json.dumps(message), flush=True)


send(type="ready", plugin="example/ignores-stop", version="1.0.0", protocol=1)
send(
    type="output",
    number=1,
    output="utterance",
    item="u-1",
    status="open",
    content={"text": "I am still busy"},
)
time.sleep(60)
