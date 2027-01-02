import json
import sys

from pydantic import JsonValue

from repeater_python.messages import FromPlugin, to_plugin


def send(message: FromPlugin) -> None:
    print(json.dumps(message), flush=True)


def passed_on_so_far(state: JsonValue) -> int:
    match state:
        case {"passed_on": int(passed_on)}:
            return passed_on
        case _:
            return 0


def main() -> None:
    start = to_plugin.validate_json(sys.stdin.readline())
    if start["type"] != "start":
        sys.exit(f"The first message has to be start, not {start['type']}")
    next_output = start["next_output"]
    passed_on = passed_on_so_far(start["state"])
    send(
        {
            "type": "ready",
            "plugin": "cothinker/repeater-python",
            "version": "0.1.0",
            "protocol": 1,
        }
    )
    for line in sys.stdin:
        message = to_plugin.validate_json(line)
        if message["type"] == "stop":
            break
        if message["type"] == "input":
            send(
                {
                    "type": "output",
                    "number": next_output,
                    "output": "utterance",
                    "item": message["item"],
                    "status": message["status"],
                    "content": message["content"],
                }
            )
            next_output += 1
            if message["status"] == "final":
                passed_on += 1
            send(
                {
                    "type": "done",
                    "input": message["input"],
                    "entry": message["entry"],
                    "state": {"passed_on": passed_on},
                }
            )


if __name__ == "__main__":
    main()
