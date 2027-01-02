import json
import sys
from typing import Literal

from fake_answerer_python.messages import (
    Answer,
    FromPlugin,
    Question,
    Start,
    State,
    to_plugin,
)

WAITING_TIME = 2


class FakeAnswerer:
    def __init__(self, start: Start) -> None:
        self.node = start["node"]
        self.next_output = start["next_output"]
        self.state: State = start["state"] or {"waiting": []}

    def write_down(self, item: str, question: Question, time: float) -> None:
        self.state["waiting"].append(
            {
                "id": f"{self.node}:{self.next_output}",
                "item": item,
                "text": question["text"],
                "due": time + WAITING_TIME,
            }
        )
        self.send_output("question", item, question)

    def answer_until(self, time: float) -> None:
        waiting = self.state["waiting"]
        due = [question for question in waiting if question["due"] <= time]
        if not due:
            return
        for question in due:
            answer: Answer = {
                "in_reply_to": question["id"],
                "text": f"Fixed answer to: {question['text']}",
            }
            self.send_output("answer", f"a-{question['item']}", answer)
        self.state["waiting"] = [
            question for question in waiting if question["due"] > time
        ]
        send({"type": "state", "state": self.state})

    def send_output(
        self,
        output: Literal["question", "answer"],
        item: str,
        content: Question | Answer,
    ) -> None:
        send(
            {
                "type": "output",
                "number": self.next_output,
                "output": output,
                "item": item,
                "status": "final",
                "content": content,
            }
        )
        self.next_output += 1


def send(message: FromPlugin) -> None:
    print(json.dumps(message), flush=True)


def main() -> None:
    start = to_plugin.validate_json(sys.stdin.readline())
    if start["type"] != "start":
        sys.exit(f"The first message has to be start, not {start['type']}")
    answerer = FakeAnswerer(start)
    send(
        {
            "type": "ready",
            "plugin": "cothinker/fake-answerer-python",
            "version": "0.1.0",
            "protocol": 1,
        }
    )
    for line in sys.stdin:
        message = to_plugin.validate_json(line)
        if message["type"] == "stop":
            break
        if message["type"] == "input":
            text = message["content"]["text"]
            if message["status"] == "final" and text.endswith("?"):
                answerer.write_down(
                    f"q-{message['item']}",
                    {"text": text, "asked": "spoken"},
                    message["time"],
                )
            send(
                {
                    "type": "done",
                    "input": message["input"],
                    "entry": message["entry"],
                    "state": answerer.state,
                }
            )
        elif message["type"] == "call":
            typed = message["argument"]
            answerer.write_down(
                f"q-{typed['reference']}",
                {**typed, "asked": "typed"},
                message["time"],
            )
            send({"type": "state", "state": answerer.state})
        elif message["type"] == "time":
            answerer.answer_until(message["time"])


if __name__ == "__main__":
    main()
