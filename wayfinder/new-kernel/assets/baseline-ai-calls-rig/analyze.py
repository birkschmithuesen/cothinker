import json, sys, collections, pathlib, re
d = pathlib.Path(sys.argv[1])
def rd(n):
    p = d / n
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()] if p.exists() else []
finals = rd("finals.jsonl"); http = rd("http.jsonl"); wk = rd("worker.jsonl")
log = (d / "consumer.log").read_text()
segs = len(re.findall(r"^\[[\d:]+\]\s+block \(", log, re.M))
print(f"run={d.name} finals={len(finals)} segments={segs} final_chars={sum(f['chars'] for f in finals)}")
g = collections.defaultdict(lambda: [0, 0, 0, 0])
for r in http:
    k = (r["kind"], r.get("schema_name") or r.get("model"), r["caller"])
    g[k][0] += 1; g[k][1] += r.get("req_chars", 0); g[k][2] += r.get("sys_chars", 0) or 0; g[k][3] += r.get("user_chars", 0) or 0
for k, v in sorted(g.items(), key=lambda x: -x[1][0]):
    print(f"  HTTP {k}: calls={v[0]} req_chars={v[1]} (~{v[1]//4} tok) sys={v[2]} user={v[3]} avg_req_tok={v[1]//4//max(v[0],1)}")
w = collections.defaultdict(lambda: [0, 0, 0])
for r in wk:
    k = (r["lane"], r["home"]); w[k][0] += 1; w[k][1] += r["prompt_chars"]; w[k][2] = max(w[k][2], r["prompt_chars"])
for k, v in w.items():
    print(f"  WORKER {k}: turns={v[0]} prompt_chars={v[1]} (~{v[1]//4} tok) avg_tok={v[1]//4//max(v[0],1)} max_tok={v[2]//4}")
ref = [r for r in http if r["kind"] in ("refused_socket", "other_http")]
print("  refused/other:", collections.Counter((r["kind"], r.get("host")) for r in ref))
for f in d.rglob("decisions-*.jsonl"):
    rows = [json.loads(l) for l in f.read_text().splitlines() if l.strip()]
    print("  decisions file", f.name, len(rows), "rows; keys", sorted(rows[0])[:20] if rows else None)
    te = [r.get("tokens_est") for r in rows if isinstance(r.get("tokens_est"), (int, float))]
    if te: print("   tokens_est sum", sum(te), "avg", sum(te)/len(te), "n", len(te))
