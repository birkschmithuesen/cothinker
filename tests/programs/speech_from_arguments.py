import json
import sys


def send(**message: object) -> None:
    print(json.dumps(message), flush=True)


status, *contents = sys.argv[1:]
send(type="ready", plugin="example/speech", version="1.0.0", protocol=1)
for number, content in enumerate(map(json.loads, contents), start=1):
    send(
        type="output",
        number=number,
        output="utterance",
        item=f"u-{number}",
        status=status,
        content=content,
    )
sys.stdin.read()
