import json
import os
import sys
from pathlib import Path

from playback.messages import (
    Output,
    Start,
    State,
    ToKernel,
    UtteranceContent,
    from_kernel,
)
from playback.text_file import TextFileError, Utterance, read_text_file


class Playback:
    def __init__(self, start: Start) -> None:
        folder = Path(os.environ["COTHINKER_SETUP_DIR"])
        self.utterances = read_text_file(folder / start["configuration"]["file"])
        self.next_output = start["next_output"]
        self.state = before_any_pause(start["state"])

    def pause(self, time: float) -> None:
        self.state["paused_at"] = time
        self.send_state()

    def resume(self, time: float) -> None:
        self.state["paused_for"] += time - self.state.pop("paused_at")
        self.send_state()

    def play_until(self, time: float) -> None:
        if "paused_at" in self.state:
            return
        for number in range(self.state["last_line"] + 1, len(self.utterances) + 1):
            utterance = moved(self.utterances[number - 1], by=self.state["paused_for"])
            if utterance["t_end"] > time:
                return
            send(self.output(number, utterance))
            self.next_output += 1
            self.state["last_line"] = number
            self.send_state()

    def send_state(self) -> None:
        send({"type": "state", "state": self.state})

    def output(self, number: int, utterance: Utterance) -> Output:
        return {
            "type": "output",
            "number": self.next_output,
            "output": "utterance",
            "item": item(number),
            "status": "final",
            "content": content(utterance),
        }


def before_any_pause(saved: State | None) -> State:
    return {"last_line": saved["last_line"] if saved else 0, "paused_for": 0.0}


def item(number: int) -> str:
    return f"u-{number}"


def moved(utterance: Utterance, by: float) -> Utterance:
    return {
        **utterance,
        "t_start": utterance["t_start"] + by,
        "t_end": utterance["t_end"] + by,
    }


def content(utterance: Utterance) -> UtteranceContent:
    content: UtteranceContent = {
        "text": utterance["text"],
        "t_start": utterance["t_start"],
        "t_end": utterance["t_end"],
    }
    if "language" in utterance:
        content["language"] = utterance["language"]
    if "continues" in utterance:
        content["continues"] = item(utterance["continues"])
    return content


def send(message: ToKernel) -> None:
    print(json.dumps(message), flush=True)


def main() -> None:
    start = from_kernel.validate_json(sys.stdin.readline())
    if start["type"] != "start":
        sys.exit(f"The first message has to be start, not {start['type']}")
    try:
        playback = Playback(start)
    except TextFileError as error:
        sys.exit(f"The playback can't start: {error}")
    send(
        {
            "type": "ready",
            "plugin": "cothinker/playback",
            "version": "0.1.0",
            "protocol": 1,
        }
    )
    ended = False
    for line in sys.stdin:
        message = from_kernel.validate_json(line)
        if message["type"] == "time" and not ended:
            playback.play_until(message["time"])
        elif message["type"] == "pause":
            playback.pause(message["time"])
        elif message["type"] == "resume":
            playback.resume(message["time"])
        elif message["type"] == "ended":
            ended = True
        elif message["type"] == "stop":
            break


if __name__ == "__main__":
    main()
