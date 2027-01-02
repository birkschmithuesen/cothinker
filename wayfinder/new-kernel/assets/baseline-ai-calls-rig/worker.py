import argparse, json, os, sys, time

REPLY = "```json\n" + json.dumps({"verlauf": [], "entscheidungen": [], "aufgaben": [], "offene_fragen": [], "buehne": []}) + "\n```"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--session-id", default="")
    ap.add_argument("--lane", default="unknown")
    ap.add_argument("--hermes-home", default="")
    args, rest = ap.parse_known_args()
    log = os.environ.get("BASELINE_WORKER_LOG", "")
    def send(o):
        sys.stdout.write(json.dumps(o, ensure_ascii=False) + "\n"); sys.stdout.flush()
    send({"type": "ready", "session_id": args.session_id})
    for line in sys.stdin:
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        if not isinstance(msg, dict) or msg.get("type") != "turn":
            continue
        p = str(msg.get("prompt", ""))
        if log:
            with open(log, "a", encoding="utf-8") as fh:
                fh.write(json.dumps({"t": time.time(), "lane": args.lane,
                    "home": os.path.basename(args.hermes_home.rstrip("/")),
                    "no_history": "--no-history" in rest, "keys": sorted(msg),
                    "prompt_chars": len(p), "prompt": p}, ensure_ascii=False) + "\n")
        send({"type": "result", "id": msg.get("id"), "ok": True, "failed": False,
              "partial": False, "final": REPLY, "error": None,
              "usage": {"input_tokens": 0, "output_tokens": 0}})

main()
