# CoThinker — golden case runner for the write-text prologue
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Runs the invented input cases under `tests/golden/write_text/` against a
namespace of prologue modules and returns plain JSON. The recorder that wrote
the `*.expected.json` files and `tests/test_write_text_prologue.py` call the
same code, so the two sides differ only in which implementation `ns` names.

This module imports nothing from `plugins/`, `shared/` or any prologue module:
everything it needs comes in through `ns` (a SimpleNamespace with the attributes
listed in `NS_FIELDS`).

A case file is `{"instance_files": {...}, "scenes": {...}, "inp": {...},
"scenarios": [...]}`. A scenario is either

* `{"name", "calls": [...], "setup": {"files": {...}}, "collect": {...}}`:
  a sequence of calls on module functions or on objects created by earlier
  calls (`"as": name`, reached as `name.method`), with argument specs resolved
  by `Env.resolve` (`{"$scene": key}`, `{"$client": {...}}`, ...), or
* `{"name", "kind": "scene_flow", ...}`: a `SceneHook` driven by a fake table,
  a fake agent port and a deterministic post queue.
"""
from __future__ import annotations

import contextlib
import dataclasses
import hashlib
import json
import os
import queue
import shutil
import threading
from pathlib import Path
from types import SimpleNamespace

NS_FIELDS = ("languages", "textfiles", "table_files", "chat", "seam", "ptime", "pinput", "ped", "ppm", "prun",
             "prof", "po", "pfast", "pc", "scene")
MASKED_KEYS = frozenset({"ms", "latency_s", "duration_s", "editor_ms", "premise_checker_ms"})
SYSTEM_KEYS = frozenset({"system"})
DIGEST_KEYS = frozenset({"input_text"})
WORK_TAG = "<WORK>"


# --------------------------------------------------------------------------- instance
def make_instance(work: Path, repo_root: Path, overlay: dict) -> Path:
    """A copy of `instances/example` with `overlay` ({relative path: text}) written on top."""
    dest = Path(work) / "instance"
    shutil.copytree(Path(repo_root) / "instances" / "example", dest)
    for rel, text in (overlay or {}).items():
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    return dest


@contextlib.contextmanager
def env_vars(values: dict):
    saved = {k: os.environ.get(k) for k in values}
    try:
        for k, v in values.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        yield
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


# --------------------------------------------------------------------------- serialisation
def system_tag(text) -> str:
    if not isinstance(text, str):
        return str(text)
    if text in ("de", "en", "other"):
        return text
    return "de" if text.startswith("Du bist") else ("en" if text.startswith("You are") else "other")


def jsonable(obj, work: str):
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        out = {"__type__": type(obj).__name__}
        for f in dataclasses.fields(obj):
            out[f.name] = _field(f.name, getattr(obj, f.name), work)
        return out
    if isinstance(obj, Path):
        return jsonable(str(obj), work)
    if isinstance(obj, BaseException):
        return {"__exc__": type(obj).__name__, "msg": jsonable(str(obj), work)}
    if isinstance(obj, dict):
        return {str(k): _field(str(k), v, work) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [jsonable(v, work) for v in obj]
    if isinstance(obj, (set, frozenset)):
        return sorted((jsonable(v, work) for v in obj), key=repr)
    if isinstance(obj, str):
        return obj.replace(work, WORK_TAG)
    if isinstance(obj, float):
        return round(obj, 3)
    if obj is None or isinstance(obj, (bool, int)):
        return obj
    return {"__type__": type(obj).__name__}


def _field(name: str, value, work: str):
    if name in MASKED_KEYS and isinstance(value, (int, float)) and not isinstance(value, bool):
        return "<t>"
    if name in SYSTEM_KEYS:
        return system_tag(value)
    if name in DIGEST_KEYS and isinstance(value, str) and len(value) > 200:
        return _digest(value)
    return jsonable(value, work)


# --------------------------------------------------------------------------- fakes
class FakeClient:
    """`chat()` shaped like the editor's HTTP client; first matching rule wins."""

    def __init__(self, spec: dict, chat_module) -> None:
        self.rules = list(spec.get("rules", []))
        self.default = spec.get("default", "")
        self.calls: list = []
        self._lock = threading.Lock()
        self._chat = chat_module

    def chat(self, model, system, user, schema, *, schema_name="answer", max_tokens=1024, request_timeout_s=None):
        with self._lock:
            self.calls.append({"model": model, "system": system_tag(system), "schema_name": schema_name,
                               "max_tokens": max_tokens, "timeout": request_timeout_s, "user": user})
        reply = self.default
        for rule in self.rules:
            if rule["when"] in user:
                reply = rule["reply"]
                break
        if isinstance(reply, dict) and "raise" in reply:
            raise {"ConnectionError": ConnectionError, "TimeoutError": TimeoutError}[reply["raise"]](reply["raise"])
        return self._chat.ChatReply(text=reply, usage={}, latency_s=0.5, model=str(model))


class FakeRoleCaller:
    """The orchestrator's `RoleCaller`: scripted by role and by what the task text contains."""

    def __init__(self, spec: dict, ns, env: "Env") -> None:
        self.spec, self.ns, self.env = spec, ns, env
        self.calls: list = []
        self._lock = threading.Lock()

    def _result(self, ok: bool, text: str = "", reason: str = ""):
        return self.ns.po.RoleCallResult(ok=ok, text=text, ms=1.0, reason=reason)

    def __call__(self, role, task, work_dir, timeout_s):
        with self._lock:
            self.calls.append({"role": role, "task": task, "timeout_s": timeout_s})
        fail = self.spec.get("fail", {})
        advance = self.spec.get("advance", {}).get(role, 0.0)
        if advance:
            self.env.advance(advance)
        work_dir = Path(work_dir)
        if role in fail:
            return self._result(False, reason=fail[role])
        if role == "stoffentwickler":
            if self.spec.get("premises_md") is not None:
                (work_dir / "praemissen.md").write_text(self.spec["premises_md"], encoding="utf-8")
            return self._result(True, "done")
        if role == "lektor":
            if task.startswith("Beantworte jede Frage"):
                for rule in self.spec.get("editor_rules", []):
                    if rule["when"] in task:
                        return self._result(True, rule["reply"])
                return self._result(True, self.spec.get("editor_default", "[]"))
            return self._result(True, self.spec.get("premise_reply", ""))
        if role == "writer":
            if task.startswith("Überarbeite"):
                if fail.get("revise"):
                    return self._result(False, reason=fail["revise"])
                key = self.spec.get("revise_scene")
                if key is not None:
                    (work_dir / "szene-revise.md").write_text(self.env.data["scenes"][key], encoding="utf-8")
                return self._result(True, "done")
            for index, name in enumerate(("entwurf-1.md", "entwurf-2.md")):
                if name in task:
                    key = (self.spec.get("drafts") or [None, None])[index]
                    if fail.get(name):
                        return self._result(False, reason=fail[name])
                    if key is not None:
                        (work_dir / name).write_text(self.env.data["scenes"][key], encoding="utf-8")
                    return self._result(True, "done")
        return self._result(True, "done")


def _digest(text) -> str:
    raw = str(text).encode("utf-8")
    return f"sha256:{hashlib.sha256(raw).hexdigest()[:12]} ({len(raw)} bytes)"


class FakePlanCall:
    """`prologue_fast.plan_call` replacement: first rule whose `when` is in the user text wins."""

    def __init__(self, spec: dict, ns, env: "Env") -> None:
        self.spec, self.ns, self.env = spec, ns, env
        self.calls: list = []
        self._lock = threading.Lock()

    def __call__(self, model, system, user, *, effort, max_tokens, timeout_s, schema=None):
        with self._lock:
            self.calls.append({"model": model, "system": _digest(system), "user": user, "effort": effort,
                               "max_tokens": max_tokens, "timeout_s": timeout_s, "schema": schema is not None})
        for rule in self.spec.get("rules", []):
            if rule["when"] in user:
                if rule.get("advance"):
                    self.env.advance(rule["advance"])
                reply = rule["reply"]
                if isinstance(reply, str) and reply.startswith("$scene:"):
                    reply = self.env.data["scenes"][reply[len("$scene:"):]]
                if not rule.get("ok", True):
                    return self.ns.pfast.CallResult(ok=False, secs=rule.get("secs", 1.0), error=rule.get("error", "boom"))
                return self.ns.pfast.CallResult(ok=True, text=reply, secs=rule.get("secs", 1.0),
                                                usage=rule.get("usage", {}))
        return self.ns.pfast.CallResult(ok=False, secs=0.0, error="no_rule")


class FakeLatency:
    def __init__(self, sink: list) -> None:
        self.sink = sink

    def record(self, event, **fields) -> None:
        self.sink.append({"latency": event, **fields})


class FakeTable:
    def __init__(self, ns, run_dir: Path, nn: str, language: str) -> None:
        self.nn, self.language, self.step = nn, language, None
        self.files = ns.table_files.TableFiles(run_dir, nn)
        self.events: list = []
        self.listeners: list = []
        self.last_button_recv = None
        self.latency = FakeLatency(self.events)

    def emit(self, kind, payload, cause=None, cause_type=None, t_input=None) -> None:
        self.events.append({"emit": kind, "payload": payload, "cause": cause, "cause_type": cause_type,
                            "t_input": t_input})

    def enter_step(self, step, cause=None) -> None:
        self.step = step
        self.events.append({"enter_step": step, "cause": cause})


class SceneListener:
    def __init__(self, sink: list) -> None:
        self.sink = sink

    def on_scene_ready(self, table, version) -> None:
        self.sink.append({"scene_ready": version})


class FakePort:
    def __init__(self, spec: dict, table_dir: Path) -> None:
        self.script = [dict(t) for t in spec.get("turns", [])]
        self.table_dir = Path(table_dir)
        self.turns: list = []
        self.sessions: list = []
        self.stopped = 0
        self._lock = threading.Lock()

    def open_session(self, context_id, briefing):
        self.sessions.append(context_id)
        return {"id": context_id}

    def send_turn(self, session, text, attachments=None, model=None):
        with self._lock:
            self.turns.append({"text": text, "model": model})
            chosen = next((t for t in self.script if not t.get("used") and t["match"] in text), None)
            if chosen is not None:
                chosen["used"] = True
        result = "done"
        if chosen is not None:
            for name, body in (chosen.get("writes") or {}).items():
                (self.table_dir / name).write_text(body, encoding="utf-8")
            result = chosen.get("result", "done")
        yield SimpleNamespace(kind=result)

    def stop(self, session) -> None:
        self.stopped += 1


# --------------------------------------------------------------------------- environment
class Env:
    def __init__(self, ns, work: Path, data: dict, root: Path) -> None:
        self.ns, self.work, self.data, self.root = ns, Path(work), data, Path(root)
        self.objs: dict = {}
        self.t = 0.0
        self.trace_rows: list = []
        self.clients: list = []
        self.callers: list = []
        self._lock = threading.Lock()

    # clock
    def now(self) -> float:
        return self.t

    def advance(self, dt: float) -> None:
        self.t += dt

    def trace(self, **row) -> None:
        with self._lock:
            self.trace_rows.append(row)

    @property
    def table_dir(self) -> Path:
        return self.work / "tisch-01"

    def scene_text(self, key: str) -> str:
        return self.data["scenes"][key]

    # argument specs
    def resolve(self, spec):
        if isinstance(spec, list):
            return [self.resolve(x) for x in spec]
        if not isinstance(spec, dict):
            return spec
        ns = self.ns
        if "$scene" in spec:
            return self.scene_text(spec["$scene"])
        if "$parse" in spec:
            return ns.pc.parse(self.scene_text(spec["$parse"]))
        if "$check" in spec:
            return ns.pc.check(self.scene_text(spec["$check"]), self.data["inp"], list(self.data.get("names", [])))
        if "$set" in spec:
            return set(self.resolve(spec["$set"]))
        if "$intmap" in spec:
            return {int(k): self.resolve(v) for k, v in spec["$intmap"].items()}
        if "$tuple" in spec:
            return tuple(self.resolve(spec["$tuple"]))
        if "$ref" in spec:
            return self.objs[spec["$ref"]]
        if "$path" in spec:
            return self.work / spec["$path"]
        if "$work" in spec:
            return str(self.work)
        if "$now" in spec:
            return self.now
        if "$wall" in spec:
            value = spec["$wall"]
            return lambda: value
        if "$trace" in spec:
            return self.trace
        if "$client" in spec:
            client = FakeClient(spec["$client"], ns.chat)
            self.clients.append(client)
            return client
        if "$caller" in spec:
            caller = FakeRoleCaller(spec["$caller"], ns, self)
            self.callers.append(caller)
            return caller
        if "$fastcall" in spec:
            caller = FakePlanCall(spec["$fastcall"], ns, self)
            self.callers.append(caller)
            return caller
        if "$premcall" in spec:
            return self._premise_call(spec["$premcall"])
        if "$ctx" in spec:
            c = spec["$ctx"]
            return ns.seam.RunContext(c.get("table", "01"), c.get("language", "en"), self.table_dir,
                                      self.work / "skill" / "SKILL.md")
        if "$params" in spec:
            return ns.seam.PrologueParams(**spec["$params"])
        if "$" in spec:
            kwargs = {k: self.resolve(v) for k, v in spec.items() if k != "$"}
            return self._class(spec["$"])(**kwargs)
        return {k: self.resolve(v) for k, v in spec.items()}

    def _class(self, name: str):
        for mod in (self.ns.seam, self.ns.ped, self.ns.ppm, self.ns.po, self.ns.pfast, self.ns.pc):
            if hasattr(mod, name):
                return getattr(mod, name)
        raise KeyError(name)

    def _premise_call(self, spec: dict):
        calls: list = []
        self.premise_calls = calls

        def call(system, user, model, base_url, timeout_s, max_tokens):
            calls.append({"system": system, "user": user, "model": model, "base_url": base_url,
                          "timeout_s": timeout_s, "max_tokens": max_tokens})
            if spec.get("raise"):
                raise {"ConnectionError": ConnectionError, "TimeoutError": TimeoutError}[spec["raise"]](spec["raise"])
            return spec["text"], spec.get("usage", {})
        return call

    def lookup(self, path: str):
        head, _, rest = path.partition(".")
        base = self.objs[head] if head in self.objs else getattr(self.ns, head)
        for part in rest.split(".") if rest else ():
            base = getattr(base, part)
        return base


# --------------------------------------------------------------------------- generic scenarios
def _run_calls(env: Env, scenario: dict) -> dict:
    work = str(env.root)
    for rel, text in ((scenario.get("setup") or {}).get("files") or {}).items():
        target = env.work / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    results: list = []
    for call in scenario["calls"]:
        if "set_now" in call:
            env.t = float(call["set_now"])
        label = call.get("label") or call["fn"]
        try:
            fn = env.lookup(call["fn"])
            args = [env.resolve(a) for a in call.get("args", [])]
            kwargs = {k: env.resolve(v) for k, v in call.get("kwargs", {}).items()}
            value = fn(*args, **kwargs)
            if call.get("as"):
                env.objs[call["as"]] = value
            if call.get("drain"):          # a generator result
                value = list(value)
            record = {"label": label, "result": jsonable(value, work)}
        except Exception as e:  # noqa: BLE001 -- an exception is part of the recorded behaviour
            record = {"label": label, "raised": jsonable(e, work)}
        results.append(record)
    out: dict = {"calls": results}
    collect = scenario.get("collect") or {}
    if collect.get("files"):
        out["files"] = {}
        for rel in collect["files"]:
            p = env.work / rel
            out["files"][rel] = jsonable(p.read_text(encoding="utf-8"), work) if p.is_file() else None
    _collect_side(env, out, work)
    return out


def _collect_side(env: Env, out: dict, work: str) -> None:
    def ordered(rows):
        rendered = [jsonable(r, work) for r in rows]
        return sorted(rendered, key=lambda r: json.dumps(r, sort_keys=True))

    client_calls = [c for cl in env.clients for c in cl.calls]
    if client_calls:
        out["client_calls"] = ordered(client_calls)
    caller_calls = [c for cl in env.callers for c in cl.calls]
    if caller_calls:
        out["caller_calls"] = ordered(caller_calls)
    if getattr(env, "premise_calls", None):
        out["premise_calls"] = jsonable(env.premise_calls, work)
    if env.trace_rows:
        out["trace"] = ordered(env.trace_rows)


# --------------------------------------------------------------------------- scene flow
def _run_scene_flow(env: Env, scenario: dict) -> dict:
    ns, work = env.ns, str(env.root)
    nn, language = "01", scenario.get("language", "en")
    for rel, text in (scenario.get("files") or {}).items():
        target = env.work / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    table = FakeTable(ns, env.work, nn, language)
    table.listeners.append(SceneListener(table.events))
    logs: list = []
    posts: queue.Queue = queue.Queue()
    armed: list = []
    port = None if scenario.get("no_port") else FakePort(scenario.get("port", {}), table.files.dir)
    params = ns.seam.PrologueParams(**scenario.get("params", {}))
    editor = ns.ped.EditorRunner(client=env.resolve(scenario["editor_client"])) \
        if scenario.get("editor_client") else None
    premise_checker = ns.ppm.PremiseChecker(call=env.resolve(scenario["premise_call"])) \
        if scenario.get("premise_call") else None
    fast = scenario.get("fast")
    orch = scenario.get("orchestrator")

    def run_factory(p, now, ctx):
        if fast:
            run = ns.pfast.FastRun(p, now, ctx)
            call = env.resolve(fast["call"])
            client = env.resolve(fast["editor_client"])
            run.pipeline = lambda c, p2, trace=None: ns.pfast.run_fast_pipeline(
                c, p2, call=call, editor_client=client, now=env.now, wall=lambda: 1000.0)
            return run
        if orch:
            run = ns.po.CodeOrchestratedRun(p, now, ctx)
            caller = env.resolve(orch["caller"])
            run.pipeline = lambda c, p2, trace=None: ns.po.run_pipeline(
                c, p2, caller=caller, now=env.now, wall=lambda: 1000.0)
            return run
        return ns.scene.make_run(p, now, ctx)

    class _Timer:
        def cancel(self):
            pass

    def call_later(delay, fn):
        armed.append(delay)
        return _Timer()

    wall = {"t": 0.0}
    hook = ns.scene.SceneHook(port, params, now=env.now, wall=lambda: wall["t"], call_later=call_later,
                              post=posts.put, log=logs.append, run_factory=run_factory, editor=editor,
                              premise_checker=premise_checker)
    steps_out: list = []
    with env_vars({k: v for k, v in (scenario.get("env") or {}).items()}):
        for step in scenario["steps"]:
            # A pump waits for a worker thread's result. Setting the fake clock first would race with that
            # worker reading it (a slow or fast thread sees a different time); so the clock moves once the
            # result has arrived, right before the main thread runs it.
            if "now" in step and step["do"] != "pump":
                env.t = float(step["now"])
            if "wall" in step:
                wall["t"] = float(step["wall"])
            do = step["do"]
            if do == "step_done":
                hook.on_step_done(table, step.get("step", "setting"))
            elif do == "button":
                hook.on_button(table, step["name"], step.get("payload", {}), step.get("cause"))
            elif do == "tick":
                hook.tick(table)
            elif do == "abandon":
                hook.on_step_abandoned(table, step.get("step", "prologue"))
            elif do == "connect":
                hook.on_connect(table)
            elif do == "pump":
                for _ in range(step.get("n", 1)):
                    try:
                        posted = posts.get(timeout=step.get("timeout", 20))
                    except queue.Empty:
                        steps_out.append({"step": "pump timed out"})
                        posted = None
                    if "now" in step:
                        env.t = float(step["now"])
                    if posted is not None:
                        posted()
            elif do == "write":
                for name, body in step["files"].items():
                    (table.files.dir / name).write_text(body, encoding="utf-8")
            elif do == "close":
                hook.close()
            else:
                raise ValueError(do)
            steps_out.append({"step": do, "state": hook.state, "version": hook.version})
    out: dict = {
        "steps": steps_out,
        "state": hook.state, "version": hook.version, "runs": hook.runs, "started_at": hook.started_at,
        "prologue": jsonable(hook.prologue, work),
        "events": jsonable(table.events, work),
        "logs": jsonable(logs, work),
        "armed": armed,
        "table_step": table.step,
        "table_files": sorted(p.name for p in table.files.dir.iterdir() if not p.name.startswith(".")),
    }
    if port is not None:
        out["turns"] = jsonable(port.turns, work)
        out["sessions"] = jsonable(port.sessions, work)
        out["stopped"] = port.stopped
    _collect_side(env, out, work)
    for rel in (scenario.get("collect") or {}).get("files", []):
        p = env.work / rel
        out.setdefault("files", {})[rel] = jsonable(p.read_text(encoding="utf-8"), work) if p.is_file() else None
    return out


# --------------------------------------------------------------------------- entry point
def load_case(directory: Path, name: str) -> dict:
    """`<name>.input.json` merged over `common.input.json` (instance files, scenes, the prologue input)."""
    directory = Path(directory)
    data = json.loads((directory / "common.input.json").read_text(encoding="utf-8"))
    data.update(json.loads((directory / f"{name}.input.json").read_text(encoding="utf-8")))
    return data



def run_case(data: dict, ns, work: Path) -> dict:
    """Runs every scenario of one case file; `{scenario name: result}`."""
    ns.textfiles.reset()
    results: dict = {}
    for scenario in data["scenarios"]:
        sub = Path(work) / scenario["name"]
        sub.mkdir(parents=True)
        env = Env(ns, sub, data, Path(work))
        if scenario.get("kind") == "scene_flow":
            results[scenario["name"]] = _run_scene_flow(env, scenario)
        else:
            results[scenario["name"]] = _run_calls(env, scenario)
    return results
