# tests/test_parity_runner.py
import json
import queue
import threading
import time

import pytest

from tools.parity import runner, scenario
from tools.parity.target import RawCapture, StepFailed, SurfaceView, UnsupportedAction

DOC = {"facts": {"phone.panel": {"surface": "phone", "type": "enum", "values": ["board", "now"]}},
       "events": {"ev.seat.hello": {"surface": "phone", "dir": "c2s"}},
       "rows": [{"id": "M-phone-panel-board", "surface": "phone", "when": {"phone.panel": "board"}}]}
SCEN = scenario.parse({"schema": scenario.SCHEMA, "id": "s", "domain": "workshop", "tables": ["01"],
                       "surfaces": ["phone"], "steps": [
                           {"id": "a", "do": "checkpoint"}, {"id": "b", "do": "macro", "name": "nope"},
                           {"id": "c", "do": "cue", "cue": "9"}]})


class FakeExtractor:
    def __init__(self, facts=None):
        self._facts = facts

    def facts(self, cap, doc):
        return self._facts if self._facts is not None else {"phone.panel": "board"}

    def events(self, cap, doc):
        return [{"name": "ev.seat.hello", "dir": "c2s", "n": 1}]


class FakeTarget:
    name = "fake"

    def __init__(self, leak=False, facts=None):
        self.extractor = FakeExtractor(facts)
        self.leak, self._stop = leak, threading.Event()

    def available(self):
        return None

    def start(self, scen, out):
        if self.leak:
            threading.Thread(target=self._stop.wait, daemon=True).start()

    def views(self):
        return [SurfaceView("phone", "seat1", "dom")]

    def act(self, step):
        if step.do == "macro":
            raise UnsupportedAction(step.do)
        if step.do == "cue":
            raise StepFailed("cue_not_reached")

    def settle(self):
        return True

    def capture(self, step_id, png_dir):
        return [RawCapture(SurfaceView("phone", "seat1", "dom"), {}, (), None, True)]

    def stop(self):
        pass


def _rows(out):
    return [json.loads(l) for l in (out / "fake" / "snapshot.jsonl").read_text().splitlines()]


def test_steps_views_and_statuses(tmp_path):
    rc = runner.run(FakeTarget(), [SCEN], DOC, tmp_path / "out")
    rows = _rows(tmp_path / "out")
    steps = [(r["step"], r["status"], r["reason"]) for r in rows if r["kind"] == "step"]
    assert steps == [("a", "ok", ""), ("b", "unsupported", "macro"), ("c", "failed", "cue_not_reached")]
    views = [r for r in rows if r["kind"] == "view"]
    assert len(views) == 3 and views[0]["rows"] == ["M-phone-panel-board"]
    assert rc == 1


def test_out_dir_without_marker_is_refused(tmp_path):
    (tmp_path / "keep.txt").write_text("x")
    with pytest.raises(runner.OutDirRefused):
        runner.prepare_out(tmp_path)
    assert (tmp_path / "keep.txt").exists()


def test_out_dir_with_marker_is_cleared(tmp_path):
    runner.prepare_out(tmp_path / "o")
    (tmp_path / "o" / "old.txt").write_text("x")
    runner.prepare_out(tmp_path / "o")
    assert not (tmp_path / "o" / "old.txt").exists() and (tmp_path / "o" / runner.MARKER).exists()


def test_leaked_thread_fails_the_run(tmp_path):
    t = FakeTarget(leak=True)
    try:
        with pytest.raises(runner.ThreadLeak):
            runner.run(t, [SCEN], DOC, tmp_path / "out", grace_s=0.2)
    finally:
        t._stop.set()
        time.sleep(0.05)


class AnyioPoolTarget(FakeTarget):
    """Leaves an AnyIO worker thread behind, as a FastAPI TestClient does.

    Newer anyio releases keep a finished worker parked in a pool after the event loop
    ends; older ones let it exit. ``hold`` makes the job block, so the worker stays busy.
    """

    def __init__(self, hold=False, hold_in_queue_get=False):
        super().__init__()
        self.hold, self.release = hold or hold_in_queue_get, threading.Event()
        self.hold_in_queue_get, self.queues = hold_in_queue_get, []

    def start(self, scen, out):
        import asyncio

        import anyio
        import anyio.to_thread

        async def main():
            if self.hold:
                # Workers parked by earlier tests are reused first, and the runner ignores
                # threads that already existed. Start more concurrent jobs than there are
                # workers alive, so some of them run on fresh threads.
                async def job():
                    blocker = self.release.wait
                    if self.hold_in_queue_get:
                        # The job itself is a ``Queue.get``, the same frame shape as an idle worker.
                        q = queue.Queue()
                        self.queues.append(q)
                        blocker = q.get
                    await anyio.to_thread.run_sync(blocker, abandon_on_cancel=True)

                with anyio.move_on_after(0.3):
                    async with anyio.create_task_group() as tg:
                        parked = sum(t.name == "AnyIO worker thread" for t in threading.enumerate())
                        for _ in range(parked + 5):
                            tg.start_soon(job)
            else:
                await anyio.to_thread.run_sync(lambda: None)

        asyncio.run(main())


def test_idle_anyio_pool_worker_is_not_a_leak(tmp_path):
    pytest.importorskip("anyio")
    assert runner.run(AnyioPoolTarget(), [SCEN], DOC, tmp_path / "out", grace_s=0.5) == 1


def test_busy_anyio_worker_is_still_a_leak(tmp_path):
    pytest.importorskip("anyio")
    t = AnyioPoolTarget(hold=True)
    try:
        with pytest.raises(runner.ThreadLeak):
            runner.run(t, [SCEN], DOC, tmp_path / "out", grace_s=0.5)
    finally:
        t.release.set()
        time.sleep(0.05)


def test_anyio_worker_hung_in_its_own_queue_get_is_still_a_leak(tmp_path):
    pytest.importorskip("anyio")
    t = AnyioPoolTarget(hold_in_queue_get=True)
    try:
        with pytest.raises(runner.ThreadLeak):
            runner.run(t, [SCEN], DOC, tmp_path / "out", grace_s=0.5)
    finally:
        for q in t.queues:
            q.put(None)
        time.sleep(0.05)


def test_broken_extractor_stops_the_run(tmp_path):
    with pytest.raises(runner.ExtractorBroken) as e:
        runner.run(FakeTarget(facts={"phone.panel": "zzz"}), [SCEN], DOC, tmp_path / "out")
    assert "E-typed" in str(e.value)


def test_scenario_rows_carry_run_time(tmp_path):
    runner.run(FakeTarget(), [SCEN], DOC, tmp_path / "out")
    scen = [r for r in _rows(tmp_path / "out") if r["kind"] == "scenario"]
    assert len(scen) == 1 and scen[0]["steps"] == 3 and scen[0]["seconds"] >= 0
    assert runner.summary(tmp_path / "out" / "fake", "fake", 1).startswith("run fake: 1 scenario(s), 3 steps, ")


def test_cli_run_needs_a_selection(tmp_path):
    import subprocess
    import sys
    r = subprocess.run([sys.executable, "-m", "tools.parity", "run", "--target", "port", "--out", str(tmp_path / "o")],
                       capture_output=True, text=True)
    assert r.returncode == 2 and "give --scenario" in r.stdout
