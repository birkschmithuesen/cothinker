import argparse, json, os, shlex, signal, subprocess, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--repo", required=True)
ap.add_argument("--meeting", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--template", default="reflect")
ap.add_argument("--speed", type=float, default=1.0)
ap.add_argument("--tail", type=float, default=60.0)
ap.add_argument("--extra", default="")
a = ap.parse_args()

lines = [json.loads(l) for l in Path(a.meeting).read_text().splitlines() if l.strip()]
finals = [{"type": "final", "text": l["text"], "recognizer_id": "0", "t_start": l["t_start"],
           "t_end": l["t_end"], "speaker": l["speaker"]} for l in lines]
out = Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=False)
stop = threading.Event()
sent = []

class H(BaseHTTPRequestHandler):
    def do_GET(self):
        if not self.path.startswith("/events"):
            self.send_error(404); return
        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.end_headers()
        t0 = time.monotonic()
        try:
            for ev in finals:
                if ev in sent: continue
                if stop.wait(max(0.0, t0 + ev["t_end"] / a.speed - time.monotonic())): return
                self.wfile.write(f"data: {json.dumps(ev)}\n\n".encode()); self.wfile.flush()
                sent.append(ev)
                with open(out / "finals.jsonl", "a") as fh:
                    fh.write(json.dumps({"t": time.time(), "i": len(sent), "chars": len(ev["text"])}) + "\n")
            while not stop.wait(0.5):
                self.wfile.write(b": keep-alive\n\n"); self.wfile.flush()
        except OSError:
            pass
    def log_message(self, *x): pass

srv = ThreadingHTTPServer(("127.0.0.1", 0), H); srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()
inst = out / "instance"; proj = out / "vault" / "entities" / "example" / "projekte" / "demo"
inst.mkdir(parents=True); proj.mkdir(parents=True)
(inst / "instance.toml").write_text('[instance]\nname = "example"\ntimezone = "UTC"\nlanguages = ["de"]\napp_format = "1080x1920"\nposter_format = "1080x1350"\n')
subprocess.run(["git", "init", "-q"], cwd=proj)
shim = Path(__file__).resolve().parent
env = {k: v for k, v in os.environ.items() if not k.startswith("COTHINKER_")}
env.update(PYTHONPATH=str(shim), BASELINE_LOG=str(out / "http.jsonl"), BASELINE_WORKER_LOG=str(out / "worker.jsonl"),
           INFOMANIAK_API_KEY="dummy-not-a-key", OPENROUTER_API_KEY="dummy-not-a-key", COTHINKER_DECIDER="jev",
           COTHINKER_INSTANCE_DIR=str(inst), COTHINKER_ENTITIES=str(out / "vault" / "entities"), COTHINKER_PROJECT_DIR=str(proj),
           HOME=str(out / "home"), XDG_RUNTIME_DIR=str(out / "run"),
           GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="t@example.invalid", GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="t@example.invalid")
(out / "home").mkdir(); (out / "run").mkdir()
w = f"{shlex.quote(sys.executable)} {shlex.quote(str(shim / 'worker.py'))}"
cmd = [sys.executable, str(Path(a.repo) / "gateway" / "consumer.py"), "--policy", "--lanes", "--max-batch", "2000",
       "--stt", f"http://127.0.0.1:{srv.server_address[1]}", "--project", "demo", "--title", "Baseline",
       "--participants", "", "--mode", "sitzung", "--template", a.template, "--check-every", "0",
       "--worker-command", f"{w} --lane main", "--lane-call-worker-command", f"{w} --lane call",
       "--spool-dir", str(out / "spool")] + shlex.split(a.extra)
(out / "cmd.txt").write_text(" ".join(shlex.quote(c) for c in cmd))
t0 = time.time()
with open(out / "consumer.log", "w") as lf:
    p = subprocess.Popen(cmd, env=env, stdout=lf, stderr=subprocess.STDOUT, cwd=out)
    end = finals[-1]["t_end"] / a.speed + a.tail
    while time.time() - t0 < end and p.poll() is None:
        time.sleep(0.5)
    if p.poll() is None:
        p.send_signal(signal.SIGTERM)
        try: p.wait(timeout=90)
        except subprocess.TimeoutExpired: p.kill(); p.wait()
stop.set(); srv.shutdown()
json.dump({"t0": t0, "t1": time.time(), "finals_sent": len(sent), "rc": p.returncode}, open(out / "run.json", "w"))
print("done", out, len(sent), p.returncode)
