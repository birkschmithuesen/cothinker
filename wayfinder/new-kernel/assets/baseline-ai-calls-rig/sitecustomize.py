import hashlib, io, json, math, os, socket, sys, time, traceback, urllib.request

_LOG = os.environ.get("BASELINE_LOG", "")
_LOOP = {"127.0.0.1", "::1", "localhost"}
_orig_connect = socket.socket.connect
_orig_connect_ex = socket.socket.connect_ex


def _guard(sock, address):
    if sock.family == getattr(socket, "AF_UNIX", None):
        return
    host = address[0] if isinstance(address, tuple) else str(address)
    if host not in _LOOP:
        _write({"kind": "refused_socket", "host": host})
        raise ConnectionRefusedError(f"baseline guard: {host} refused")


def _connect(sock, address):
    _guard(sock, address)
    return _orig_connect(sock, address)


def _connect_ex(sock, address):
    _guard(sock, address)
    return _orig_connect_ex(sock, address)


socket.socket.connect, socket.socket.connect_ex = _connect, _connect_ex


def _write(rec):
    if not _LOG:
        return
    rec.update(t=time.time(), pid=os.getpid())
    with open(_LOG, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


def _caller():
    for fr in reversed(traceback.extract_stack()[:-3]):
        f = fr.filename
        if "sitecustomize" in f or "urllib" in f:
            continue
        if "/blocks/" in f or "/gateway/" in f or "/shared/" in f:
            if any(x in f for x in ("infomaniak_chat", "infomaniak_embed", "openrouter_jev")):
                continue
            return f"{f.split('/cothinker-baseline/')[-1]}:{fr.lineno}:{fr.name}"
    return "?"


def _stack():
    return [f"{fr.filename.split('/cothinker-baseline/')[-1]}:{fr.lineno}:{fr.name}"
            for fr in traceback.extract_stack()[:-3]
            if "/cothinker-baseline/" in fr.filename and "/.venv/" not in fr.filename][-6:]


def _minimal(schema):
    if not isinstance(schema, dict):
        return None
    t = schema.get("type")
    if "enum" in schema:
        return schema["enum"][0]
    if t == "object":
        props = schema.get("properties", {})
        return {k: _minimal(props.get(k, {})) for k in schema.get("required", list(props))}
    if t == "array":
        return []
    if t == "string":
        return "x"
    if t in ("number", "integer"):
        return 0
    if t == "boolean":
        return False
    if isinstance(t, list):
        return _minimal({**schema, "type": [x for x in t if x != "null"][0]})
    return None


def _vec(text, dims=256):
    v = [0.0] * dims
    for w in text.lower().split():
        h = int(hashlib.md5(w.encode()).hexdigest(), 16)
        v[h % dims] += 1.0
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


class _Resp(io.BytesIO):
    status = 200

    def getcode(self):
        return 200

    @property
    def headers(self):
        return {"content-type": "application/json"}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


_orig_urlopen = urllib.request.urlopen


def _urlopen(req, *a, **kw):
    url = req.full_url if isinstance(req, urllib.request.Request) else str(req)
    host = urllib.parse.urlsplit(url).hostname or ""
    if host in _LOOP:
        return _orig_urlopen(req, *a, **kw)
    data = req.data if isinstance(req, urllib.request.Request) else kw.get("data")
    try:
        body = json.loads(data.decode("utf-8")) if data else {}
    except Exception:
        body = {}
    rec = {"kind": "?", "host": host, "path": urllib.parse.urlsplit(url).path,
           "model": body.get("model"), "req_chars": len(data or b""),
           "caller": _caller(), "stack": _stack()}
    if url.endswith("/chat/completions"):
        msgs = body.get("messages", [])
        rec.update(kind="chat", max_tokens=body.get("max_tokens"),
                   schema_name=((body.get("response_format") or {}).get("json_schema") or {}).get("name"),
                   sys_chars=sum(len(m.get("content", "")) for m in msgs if m.get("role") == "system"),
                   user_chars=sum(len(m.get("content", "")) for m in msgs if m.get("role") != "system"))
        schema = (((body.get("response_format") or {}).get("json_schema")) or {}).get("schema")
        content = json.dumps(_minimal(schema) if schema else {}, ensure_ascii=False)
        out = {"choices": [{"message": {"role": "assistant", "content": content}, "finish_reason": "stop"}],
               "usage": {"prompt_tokens": 0, "completion_tokens": 0}, "model": body.get("model")}
    elif url.endswith("/embeddings"):
        inp = body.get("input", [])
        inp = inp if isinstance(inp, list) else [inp]
        rec.update(kind="embed", user_chars=sum(len(x) for x in inp), n_inputs=len(inp))
        out = {"data": [{"index": i, "embedding": _vec(x)} for i, x in enumerate(inp)],
               "usage": {"prompt_tokens": 0}}
    elif "decisions" in url or host.endswith("openrouter.ai"):
        qs = body.get("questions", {})
        st = json.dumps(body.get("state", ""), ensure_ascii=False)
        rec.update(kind="decide", n_questions=len(qs), user_chars=len(st))
        ans = {}
        for qid, q in qs.items():
            h = int(hashlib.md5((st + qid).encode()).hexdigest(), 16) % 1000 / 1000.0
            a = {"type": "noul", "noul": (0.0 if os.environ.get("BASELINE_DECIDE_QUIET") else h), "confidence": 0.8}
            ch = q.get("choices") if isinstance(q, dict) else None
            if ch:
                keys = list(ch) if isinstance(ch, (list, dict)) else []
                if keys:
                    k = keys[0] if isinstance(keys[0], str) else str(keys[0].get("key", keys[0]))
                    a = {"type": "choice", "choice": k, "confidence": 0.8}
            ans[qid] = a
        out = {"answers": ans, "usage": {"input_tokens": 0, "output_tokens": 0}}
        if os.environ.get("BASELINE_DUMP_DECIDE"):
            rec["questions_sample"] = json.dumps(qs, ensure_ascii=False)[:1500]
    elif "/messages" in url:
        msgs = body.get("messages", [])
        rec.update(kind="anthropic", max_tokens=body.get("max_tokens"),
                   sys_chars=len(json.dumps(body.get("system", ""), ensure_ascii=False)),
                   user_chars=len(json.dumps(msgs, ensure_ascii=False)))
        out = {"content": [{"type": "text", "text": "{}"}], "usage": {"input_tokens": 0, "output_tokens": 0}}
    else:
        rec.update(kind="other_http")
        _write(rec)
        raise urllib.error.URLError("baseline guard: unknown outbound url")
    _write(rec)
    return _Resp(json.dumps(out).encode("utf-8"))


import urllib.parse, urllib.error  # noqa: E402
urllib.request.urlopen = _urlopen
