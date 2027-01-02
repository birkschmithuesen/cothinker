# tools/parity/runner.py
"""Run scenarios against one target and write its vocabulary snapshot (design section 3)."""
from __future__ import annotations

import json
import shutil
import sys
import threading
import time
from pathlib import Path

from tools.parity import extract, rows
from tools.parity.target import StepFailed, UnsupportedAction

MARKER = ".parity-out"
SNAPSHOT_SCHEMA = "parity-snapshot/1"


class OutDirRefused(Exception):
    pass


class ThreadLeak(Exception):
    pass


class ExtractorBroken(Exception):
    pass


_ANYIO_WORKER = "AnyIO worker thread"


def _is_parked_anyio_worker(thread: threading.Thread) -> bool:
    """True only for an AnyIO pool worker that is provably idle.

    Newer anyio releases keep finished worker threads in a pool for reuse (they retire after
    an idle timeout) instead of ending them with the event loop. Such a worker sits in
    ``WorkerThread.run``, blocked directly in ``queue.get`` on its job queue. A worker that is
    running a job (busy, or hung inside the job) is in other frames and still counts as a leak.
    """
    if thread.name != _ANYIO_WORKER or thread.ident is None:
        return False
    frame = sys._current_frames().get(thread.ident)
    callee = None
    while frame is not None:
        code = frame.f_code
        if code.co_name == "run" and "anyio" in code.co_filename:
            # The innermost anyio ``run`` frame must be waiting in ``Queue.get`` right below it,
            # and that queue must be the worker's own job queue. A job that is itself a
            # ``Queue.get`` has the same frame shape but waits on some other queue.
            if callee is None or callee.f_code.co_name != "get" or not callee.f_code.co_filename.endswith("queue.py"):
                return False
            own_queue = getattr(frame.f_locals.get("self"), "queue", None)
            return own_queue is not None and callee.f_locals.get("self") is own_queue
        callee = frame
        frame = frame.f_back
    return False


def prepare_out(out: Path) -> None:
    out = Path(out)
    if out.exists() and any(out.iterdir()):
        if not (out / MARKER).exists():
            raise OutDirRefused(f"{out} is not empty and has no {MARKER} marker; refusing to clear it")
        shutil.rmtree(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / MARKER).write_text("parity harness output\n", encoding="utf-8")


def _png_size(path: Path | None):
    if path is None or not Path(path).exists():
        return None
    from PIL import Image
    with Image.open(path) as im:
        return list(im.size)


def run_scenario(target, scen, doc: dict, out_t: Path, write) -> bool:
    ok = True
    base = {"schema": SNAPSHOT_SCHEMA, "target": target.name, "scenario": scen.id}
    target.start(scen, out_t)
    try:
        for i, step in enumerate(scen.steps):
            status, reason = "ok", ""
            try:
                target.act(step)
            except UnsupportedAction as e:
                status, reason = "unsupported", str(e) or step.do
            except StepFailed as e:
                status, reason, ok = "failed", str(e) or "failed", False
            write({**base, "kind": "step", "step": step.id, "step_index": i, "do": step.do,
                   "status": status, "reason": reason})
            settled = target.settle()
            png_dir = out_t / "png" / scen.id / f"{i:02d}-{step.id}"
            for cap in target.capture(step.id, png_dir):
                surface = cap.view.surface
                facts = target.extractor.facts(cap, doc)
                events = target.extractor.events(cap, doc)
                broken = extract.check_extracted(surface, facts, events, doc)
                if broken:
                    raise ExtractorBroken(f"{target.name} {scen.id}/{step.id}/{surface}: {sorted(broken)}")
                png = str(Path(cap.png).relative_to(out_t)) if cap.png else None
                write({**base, "kind": "view", "step": step.id, "step_index": i, "surface": surface,
                       "variant": cap.view.variant, "source": cap.view.source, "facts": facts,
                       "events": events, "rows": rows.reached(doc, surface, facts), "png": png,
                       "png_size": _png_size(cap.png), "settle_ok": bool(settled and cap.settle_ok)})
    finally:
        target.stop()
    return ok


def run(target, scenarios, doc: dict, out: Path, *, grace_s: float = 3.0) -> int:
    out_t = Path(out) / target.name
    out_t.mkdir(parents=True, exist_ok=True)
    all_ok = True
    with open(out_t / "snapshot.jsonl", "w", encoding="utf-8") as fh:
        def write(row: dict) -> None:
            fh.write(json.dumps(row, sort_keys=True) + "\n")
            fh.flush()
        for scen in scenarios:
            # Thread objects, not idents: a finished thread's ident can be handed to a new one. Parked AnyIO
            # workers are left out, so a job that later hangs on a reused worker is still seen.
            before = {t for t in threading.enumerate() if not _is_parked_anyio_worker(t)}
            t0 = time.monotonic()
            all_ok &= run_scenario(target, scen, doc, out_t, write)
            write({"schema": SNAPSHOT_SCHEMA, "kind": "scenario", "target": target.name, "scenario": scen.id,
                   "steps": len(scen.steps), "seconds": round(time.monotonic() - t0, 1)})
            deadline = time.monotonic() + grace_s
            while True:
                leaked = [t.name for t in threading.enumerate() if t not in before and t.is_alive()
                          and not _is_parked_anyio_worker(t)]
                if not leaked or time.monotonic() > deadline:
                    break
                time.sleep(0.05)
            if leaked:
                raise ThreadLeak(f"{target.name} left threads running after {scen.id}: {leaked}")
    return 0 if all_ok else 1


def summary(out_t: Path, target_name: str, rc: int) -> str:
    rows = [json.loads(line) for line in (Path(out_t) / "snapshot.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()]
    scen = [r for r in rows if r["kind"] == "scenario"]
    return (f"run {target_name}: {len(scen)} scenario(s), {sum(r['steps'] for r in scen)} steps, "
            f"{sum(r['seconds'] for r in scen):.1f} s, exit {rc}")
