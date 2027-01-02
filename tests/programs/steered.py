import json
import os
import socket
import subprocess
import sys
from threading import Lock, Thread
from typing import IO, Any

one_at_a_time = Lock()
start_line = sys.stdin.readline()
next_number = json.loads(start_line)["next_output"]


def send(**message: Any) -> None:
    global next_number
    with one_at_a_time:
        if message["type"] == "output":
            number = message.setdefault("number", next_number)
            message.setdefault("item", f"r-{number}")
            next_number = max(next_number, number + 1)
        print(json.dumps(message), flush=True)


def follow(orders: IO[str]) -> None:
    for order in orders:
        message = json.loads(order)
        if message["type"] == "leave a child behind":
            subprocess.Popen(["sh", "-c", "cat > /dev/null"])
            os._exit(1)
        if message["type"] == "exit":
            os._exit(1)
        send(**message)


def show(message: str) -> None:
    send(type="output", output="received", status="final", content={"message": message})


port, ready = sys.argv[1:]
orders = socket.create_connection(("127.0.0.1", int(port)))
orders.sendall(start_line.encode())
if ready == "at once":
    send(type="ready", plugin="example/steered", version="1.0.0", protocol=1)
Thread(target=follow, args=[orders.makefile()], daemon=True).start()
for line in sys.stdin:
    type_ = json.loads(line)["type"]
    if type_ != "time":
        show(line)
    if type_ == "stop":
        break
