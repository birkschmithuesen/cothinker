"""Fake agent worker for consumer tests.

Speaks the line protocol of gateway/worker.py (`WorkerClient`): one JSON
object per line. It prints `ready`, then answers every `turn` message on
stdin with a `result` that carries an empty final answer (a run without a
change is a good run). Unknown arguments (`--session-id`, `--model`, ...)
are accepted and ignored. With FAKE_WORKER_JSON=1 the final answer is a
fenced JSON reply instead (see below). Turns are appended to the file named by
FAKE_WORKER_LOG, when set.

FAKE_WORKER_ORDER_ACTIONS (a JSON object, `{needle: action}`) answers the
level-2 orders a prompt carries: for every `AUFTRAG <id>: ...` line, the
first needle found in that line contributes its action with `"order": <id>`
added. The ids depend on how the decider's results split across turns, so
a fixed reply could not name them.

FAKE_WORKER_SCRIPT (a path to a JSONL file) answers with recorded replies:
every line that carries an `agent` object answers the first turn whose
prompt contains that line's `text`, once. A turn that matches several lines
gets their replies merged in file order; a turn that matches none gets an
empty answer (a run without a change). The zero-key demo's invented meeting
(`deploy/demo/meeting.jsonl`) is such a file.
"""
import json
import os
import re
import sys

ORDER_LINE = re.compile(r"AUFTRAG (A\d+):([^\n]*)")


JSON_REPLY = "```json\n" + json.dumps({
    "verlauf": ["Die Runde bespricht den Zeitplan."],
    "entscheidungen": [],
    "aufgaben": [],
    "offene_fragen": [],
    "buehne": [],
}, ensure_ascii=False) + "\n```"


def send(obj: dict) -> None:
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def order_reply(prompt: str, actions: dict, verlauf=()) -> str:
    """The fenced JSON reply that answers the prompt's level-2 orders;
    `verlauf` are minutes items the reply carries besides."""
    buehne = []
    for oid, line in ORDER_LINE.findall(prompt):
        for needle, action in actions.items():
            if needle in line:
                buehne.append({**action, "order": oid})
                break
    return "```json\n" + json.dumps({
        "verlauf": list(verlauf), "entscheidungen": [], "aufgaben": [],
        "offene_fragen": [], "buehne": buehne,
    }, ensure_ascii=False) + "\n```"


REPLY_KEYS = ("verlauf", "entscheidungen", "aufgaben", "offene_fragen", "buehne")


def load_script(path: str) -> list:
    """`[(text, agent_reply), ...]` from a FAKE_WORKER_SCRIPT file, in file
    order; lines without an `agent` object are skipped."""
    entries = []
    with open(path, encoding="utf-8") as fh:
        for raw in fh:
            raw = raw.strip()
            if not raw:
                continue
            line = json.loads(raw)
            if isinstance(line.get("agent"), dict) and line.get("text"):
                entries.append((str(line["text"]), line["agent"]))
    return entries


def script_reply(prompt: str, entries: list, used: set) -> str:
    """The merged recorded reply for one turn; marks the entries it used."""
    merged = {key: [] for key in REPLY_KEYS}
    hit = False
    for i, (text, agent) in enumerate(entries):
        if i in used or text not in prompt:
            continue
        used.add(i)
        hit = True
        for key in REPLY_KEYS:
            merged[key].extend(agent.get(key) or [])
    if not hit:
        return ""
    return "```json\n" + json.dumps(merged, ensure_ascii=False) + "\n```"


def main() -> int:
    log_path = os.environ.get("FAKE_WORKER_LOG", "")
    script_path = os.environ.get("FAKE_WORKER_SCRIPT", "")
    script = load_script(script_path) if script_path else None
    used: set = set()
    order_actions = json.loads(os.environ.get("FAKE_WORKER_ORDER_ACTIONS")
                               or "null")
    order_verlauf = json.loads(os.environ.get("FAKE_WORKER_ORDER_VERLAUF")
                               or "[]")
    # JSON-reply mode (FAKE_WORKER_JSON=1): every turn answers with one
    # fenced JSON reply of the capture-bullets shape. FAKE_WORKER_REPLY
    # replaces the default reply text.
    final = ""
    if os.environ.get("FAKE_WORKER_JSON") == "1":
        final = os.environ.get("FAKE_WORKER_REPLY") or JSON_REPLY
    send({"type": "ready", "session_id": "fake"})
    for raw in sys.stdin:
        raw = raw.strip()
        if not raw:
            continue
        try:
            msg = json.loads(raw)
        except ValueError:
            continue
        if not isinstance(msg, dict) or msg.get("type") != "turn":
            continue
        if log_path:
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(msg, ensure_ascii=False) + "\n")
        prompt = str(msg.get("prompt") or "")
        if script is not None:
            reply = script_reply(prompt, script, used)
        elif isinstance(order_actions, dict):
            reply = order_reply(prompt, order_actions, order_verlauf)
        else:
            reply = final
        send({"type": "result", "id": msg.get("id"), "ok": True,
              "failed": False, "partial": False, "final": reply,
              "usage": {"input_tokens": 0, "output_tokens": 0},
              "error": None})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
