#!/usr/bin/env python3
"""Drift audit: extract the checkable claims of the docs and verify them against the code.

    python3 tools/drift_audit.py extract > claims.jsonl
    python3 tools/drift_audit.py verify claims.jsonl > verdicts.jsonl     # or `verify -` for stdin
    python3 tools/drift_audit.py report verdicts.jsonl judged.md > report.md

Sources: AGENTS.md, README.md, docs/architecture.md, docs/architecture/*.md,
docs/*-format.md, every tracked */README.md outside vendored code, and every
ADR whose status line starts with "accepted".

Claim kinds: path, module, command, port, env, block, symbol (mechanical) and
prose (judged by hand, never produced by `extract`). Verdicts: TRUE, FALSE,
STALE (the path appears in the history of some ref of the audited clone; on a clone that holds only
the public history such rows read FALSE), UNVERIFIABLE.

Read-only: commands found in the docs are parsed with `shlex`, never run. The
only subprocesses are `git ls-files` and `git log`.
"""
from __future__ import annotations

import argparse
import ast
import fnmatch
import json
import posixpath
import re
import shlex
import subprocess
import sys
import tomllib
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, replace
from pathlib import Path

KINDS = ("path", "module", "command", "port", "env", "block", "symbol", "prose")
VERDICTS = ("TRUE", "FALSE", "STALE", "UNVERIFIABLE")

SUFFIX = (".py", ".md", ".toml", ".json", ".jsonl", ".yaml", ".yml", ".html", ".js", ".css",
          ".sh", ".txt", ".png", ".svg")
_SUFFIX_NAMES = {s[1:] for s in SUFFIX}
# `a.b` in backticks that names a file kind rather than a module (`demo.env`, `x.service`)
_FILE_WORDS = _SUFFIX_NAMES | {"env", "service", "conf", "log", "ini", "cfg", "lock", "csv", "wav",
                               "mp3", "mp4", "pdf", "ps1", "pyc", "sqlite3", "tmp", "bak", "pid"}
FENCE_LANGS = ("bash", "sh", "console", "shell")
CODE_SUFFIX = (".py", ".sh", ".yml", ".yaml", ".service", ".toml", ".js", ".env.example")
CODE_NAMES = ("compose.yaml", "Dockerfile")

RX = {
    "path": re.compile(r"(?<![\w./-])((?:[\w.-]+/)+[\w.*{}-]*|[\w-]+(?:%s))(?![\w/])" % "|".join(
        re.escape(s) for s in SUFFIX)),
    "module": re.compile(r"`([a-z_]\w*(?:\.[a-z_]\w*){1,3})`"),
    "port": re.compile(r"(?::|\bport\s+)(\d{4,5})\b", re.I),
    "env": re.compile(r"\b([A-Z][A-Z0-9]*_[A-Z0-9_]+)\b"),
    "symbol": re.compile(r"`([A-Za-z_]\w*)\(\)`|`([A-Z][a-z]+[A-Z]\w*)`"),
    "block": re.compile(r"\b(?:blocks|plugins)/([a-z_]+)|`([a-z]+(?:-[a-z]+)+)`"),
}
_WORD = re.compile(r"[A-Za-z_]\w*")
_UPPER = re.compile(r"[A-Z][A-Z0-9]*_[A-Z0-9_]+")
_NUMBER = re.compile(r"\d{4,5}")


@dataclass(frozen=True)
class Claim:
    id: str
    source: str
    line: int
    kind: str
    text: str
    value: str
    verdict: str = ""
    evidence: str = ""


# --------------------------------------------------------------------------- repo index

def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)


class Index:
    """Everything the verifiers need to know about the tracked tree, built once."""

    def __init__(self, root: Path):
        self.root = root
        out = subprocess.run(["git", "-C", str(root), "ls-files", "-z"], check=True,
                             capture_output=True).stdout.decode("utf-8", "replace")
        self.tracked = sorted(p for p in out.split("\0") if p and (root / p).is_file())
        self.tracked_set = set(self.tracked)
        self.dirs = {"/".join(p.split("/")[:i]) for p in self.tracked for i in range(1, p.count("/") + 1)}
        self.tops = {p.split("/", 1)[0] for p in self.tracked if "/" in p}
        self.basenames: dict[str, list[str]] = defaultdict(list)
        for p in self.tracked:
            self.basenames[p.rsplit("/", 1)[-1]].append(p)
        self.block_ids = self._block_ids()
        self._hist_tops: set[str] | None = None
        self._hist: dict[str, str] = {}
        self._py_names: dict[str, set[str]] | None = None
        self._js_words: set[str] | None = None
        self._env_tokens: set[str] | None = None
        self._port_numbers: set[str] | None = None
        self._code_blob: str | None = None

    # -- helpers
    def read(self, rel: str) -> str:
        try:
            return (self.root / rel).read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""

    def _block_ids(self) -> set[str]:
        ids: set[str] = set()
        for t in self.tracked:
            if t.startswith("templates/") and t.endswith("/template.toml"):
                try:
                    data = tomllib.loads(self.read(t))
                except tomllib.TOMLDecodeError:
                    continue
                for b in data.get("plugins", []) + data.get("blocks", []):
                    if "id" in b:
                        ids.add(b["id"])
                        ids.add(b.get("block", b["id"]))
        return ids

    @property
    def hist_tops(self) -> set[str]:
        """Top-level directories that appeared in any commit of any ref."""
        if self._hist_tops is None:
            tops: set[str] = set()
            r = _git(self.root, "log", "--all", "--name-only", "--format=")
            if r.returncode == 0:
                for line in r.stdout.splitlines():
                    if "/" in line:
                        tops.add(line.split("/", 1)[0])
            self._hist_tops = tops
        return self._hist_tops

    def history(self, spec: str) -> str:
        """Short hash of the newest commit (any ref) that touched `spec`, or ''."""
        if spec not in self._hist:
            r = _git(self.root, "log", "--all", "--format=%h", "-1", "--", spec)
            self._hist[spec] = r.stdout.strip() if r.returncode == 0 else ""
        return self._hist[spec]

    def _text_files(self, suffixes: tuple[str, ...], names: tuple[str, ...] = ()) -> list[str]:
        return [p for p in self.tracked
                if p.endswith(suffixes) or p.rsplit("/", 1)[-1] in names or p.rsplit("/", 1)[-1].startswith(".env")]

    @property
    def py_names(self) -> dict[str, set[str]]:
        """Name -> {files} for every def/class and every module- or class-level assignment."""
        if self._py_names is None:
            names: dict[str, set[str]] = defaultdict(set)
            for p in self.tracked:
                if not p.endswith(".py"):
                    continue
                try:
                    tree = ast.parse(self.read(p))
                except (SyntaxError, ValueError):
                    continue
                for node in ast.walk(tree):
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                        names[node.name].add(p)
                    if isinstance(node, (ast.Module, ast.ClassDef)):
                        for stmt in node.body:
                            targets = (stmt.targets if isinstance(stmt, ast.Assign)
                                       else [stmt.target] if isinstance(stmt, ast.AnnAssign) else [])
                            for t in targets:
                                for n in ast.walk(t):
                                    if isinstance(n, ast.Name):
                                        names[n.id].add(p)
            self._py_names = names
        return self._py_names

    @property
    def js_words(self) -> set[str]:
        if self._js_words is None:
            words: set[str] = set()
            for p in self.tracked:
                if p.endswith((".js", ".mjs", ".html")):
                    words.update(_WORD.findall(self.read(p)))
            self._js_words = words
        return self._js_words

    @property
    def env_tokens(self) -> set[str]:
        if self._env_tokens is None:
            toks: set[str] = set()
            for p in self._text_files(CODE_SUFFIX, CODE_NAMES):
                toks.update(_UPPER.findall(self.read(p)))
            self._env_tokens = toks
        return self._env_tokens

    @property
    def port_numbers(self) -> set[str]:
        if self._port_numbers is None:
            nums: set[str] = set()
            for p in self.tracked:
                if p.endswith((".py", ".yaml", ".yml", ".service", ".sh", ".js")) or p.startswith(("deploy/", "demo/")):
                    nums.update(_NUMBER.findall(self.read(p)))
            self._port_numbers = nums
        return self._port_numbers

    @property
    def code_blob(self) -> str:
        if self._code_blob is None:
            self._code_blob = "\n".join(self.read(p) for p in self._text_files((".py", ".js", ".sh", ".yml", ".yaml")))
        return self._code_blob

    def is_path(self, p: str) -> bool:
        return p in self.tracked_set or p in self.dirs


# --------------------------------------------------------------------------- sources

def sources(idx: Index) -> list[str]:
    out = []
    for p in idx.tracked:
        if posixpath.basename(p).startswith("drift-audit-"):
            continue  # the audit's own report quotes claims; it must not audit itself
        if p in ("AGENTS.md", "README.md", "docs/architecture.md"):
            out.append(p)
        elif re.fullmatch(r"docs/architecture/[^/]+\.md", p) or re.fullmatch(r"docs/[^/]+-format\.md", p):
            out.append(p)
        elif p.endswith("/README.md") and "/vendor/" not in p and not p.startswith(("docs/adr/", "docs/superpowers/")):
            out.append(p)
        elif re.fullmatch(r"docs/adr/\d{4}-.*\.md", p):
            m = re.search(r"\*\*Status:\*\*\s*([^\n]+)", idx.read(p)[:600])
            if m and m.group(1).strip().lower().startswith("accepted"):
                out.append(p)
    return sorted(set(out))


# --------------------------------------------------------------------------- extraction

def _clean_path(val: str) -> str:
    return val.strip("`").rstrip(".,:;)")


def _first_full_path_dir(text: str) -> str:
    """Directory of the first path in a line that contains a slash (for table short forms)."""
    for hit in RX["path"].finditer(text):
        val = _clean_path(hit.group(1)).removeprefix("./")
        if "/" in val:
            return val.rstrip("/") if val.endswith("/") else posixpath.dirname(val)
    return ""


def extract(root: Path, sources_: list[str] | None = None) -> list[Claim]:
    idx = Index(Path(root))
    claims: list[Claim] = []
    for src in sources_ if sources_ is not None else sources(idx):
        base = posixpath.dirname(src)
        fence = None
        for lineno, line in enumerate(idx.read(src).splitlines(), 1):

            def add(kind: str, value: str, _line=line, _no=lineno, _src=src) -> None:
                claims.append(Claim(f"c{len(claims) + 1:05d}", _src, _no, kind, _line.strip(), value))

            m = re.match(r"^\s*```(\w*)", line)
            if m:
                fence = None if fence is not None else (m.group(1) or "plain")
                continue
            if fence in FENCE_LANGS:
                s = line.strip()
                if s and not s.startswith("#"):
                    add("command", s.removeprefix("$ ").strip())
                continue
            for hit in re.finditer(r"`(python3? [^`]+)`", line):
                add("command", hit.group(1).strip())
            for kind, rx in RX.items():
                for hit in rx.finditer(line):
                    val = next(g for g in hit.groups() if g)
                    if kind == "path":
                        val = _clean_path(val)
                        if not val:
                            continue
                        first = val.removeprefix("./").split("/", 1)[0]
                        local = bool(base) and (Path(idx.root, base, first)).exists()
                        known = (first in idx.tops or first in idx.hist_tops or local
                                 or val.startswith(".") or val.endswith(SUFFIX) or val.endswith("/"))
                        if "/" in val and not known:
                            continue  # prose like "and/or"
                    elif kind == "module":
                        if val.rsplit(".", 1)[-1] in _FILE_WORDS:
                            continue  # a file name, not a module
                    elif kind == "block":
                        if val.startswith("_") or ("-" in val and val not in idx.block_ids):
                            continue  # `blocks/__init__.py` is no block; other kebab words are prose
                    add(kind, val)
    return claims


# --------------------------------------------------------------------------- verification

def _history_verdict(idx: Index, spec: str, label: str) -> tuple[str, str]:
    if idx.history(spec):
        return "STALE", f"{label} is not tracked; it appears in the history of the audited clone"
    return "FALSE", f"{label} is not tracked and never existed in history"


def _verify_path(c: Claim, idx: Index) -> tuple[str, str]:
    p = _clean_path(c.value).removeprefix("./")
    if "<" in p or "{" in p:
        return "UNVERIFIABLE", "placeholder pattern"
    if "*" in p:
        hits = [t for t in idx.tracked if fnmatch.fnmatch(t, p)]
        if hits:
            return "TRUE", f"glob matches {len(hits)} tracked files, e.g. {hits[0]}"
        return "FALSE", "glob matches no tracked file"
    p = p.rstrip("/")
    bases = [""]
    src_dir = posixpath.dirname(c.source)
    if src_dir:
        bases.append(src_dir)
    in_table = c.text.lstrip().startswith("|")
    if in_table:
        row = _first_full_path_dir(c.text)
        if row:
            bases.append(row)
    for b in bases:
        cand = posixpath.normpath(posixpath.join(b, p)) if b else p
        if not cand.startswith("..") and idx.is_path(cand):
            return "TRUE", f"tracked: {cand}"
    if in_table and "/" in p:
        # a table row that gives a path relative to a directory named in an earlier column or row
        hits = [t for t in idx.tracked if t.endswith("/" + p)]
        if len(hits) == 1:
            return "TRUE", f"short form in a table row; the only tracked match is {hits[0]}"
    if "/" not in p:
        same = idx.basenames.get(p)
        if same:
            return "TRUE", f"short form; tracked file of that name: {same[0]}" + (f" (+{len(same) - 1})" if len(same) > 1 else "")
        if p in idx.code_blob:
            return "TRUE", "name appears in the code (runtime file or constant)"
        if idx.history(f":(glob)**/{p}"):
            return "STALE", "no tracked file of that name; it appears in the history of the audited clone"
        return "FALSE", "no tracked file of that name and not mentioned in the code"
    # `pkg/mod.attr` names an attribute of a tracked module, not a file
    stem, _, attr = p.rpartition(".")
    if stem and attr and attr not in _SUFFIX_NAMES and f"{stem}.py" in idx.tracked_set:
        if f"{stem}.py" in idx.py_names.get(attr, set()):
            return "TRUE", f"attribute {attr} defined in {stem}.py"
        return "FALSE", f"{stem}.py exists but defines no {attr}"
    return _history_verdict(idx, p, p)


def _module_file(idx: Index, parts: list[str]) -> str:
    stem = "/".join(parts)
    for cand in (f"{stem}.py", f"{stem}/__init__.py"):
        if cand in idx.tracked_set:
            return cand
    return ""


def _verify_module(c: Claim, idx: Index) -> tuple[str, str]:
    parts = c.value.split(".")
    for n in range(len(parts), 0, -1):
        f = _module_file(idx, parts[:n])
        if not f:
            continue
        if n == len(parts):
            return "TRUE", f"module file {f}"
        attr = parts[n]
        if f in idx.py_names.get(attr, set()):
            return "TRUE", f"{f} defines {attr}"
        return "FALSE", f"{f} exists but defines no {attr}"
    if parts[0] not in idx.tops and f"{parts[0]}.py" not in idx.tracked_set:
        return "UNVERIFIABLE", f"first part '{parts[0]}' is no package of this repository (attribute or external module)"
    return _history_verdict(idx, "/".join(parts) + ".py", f"module path {'/'.join(parts)}[.py]")


def _verify_symbol(c: Claim, idx: Index) -> tuple[str, str]:
    files = idx.py_names.get(c.value)
    if files:
        first = sorted(files)[0]
        return "TRUE", f"defined in {first}" + (f" (+{len(files) - 1})" if len(files) > 1 else "")
    if c.value in idx.js_words:
        return "TRUE", "identifier appears in tracked JavaScript/HTML"
    return "FALSE", "no def/class/assignment of that name in any tracked .py file"


def _verify_env(c: Claim, idx: Index) -> tuple[str, str]:
    if c.value in idx.env_tokens:
        return "TRUE", "name appears in tracked code/config"
    return "FALSE", "name appears in no tracked .py/.sh/.yml/.yaml/.service/.toml/.js/.env file"


def _verify_port(c: Claim, idx: Index) -> tuple[str, str]:
    if c.value in idx.port_numbers:
        return "TRUE", "number appears in tracked code/deploy files"
    return "UNVERIFIABLE", "number appears in no tracked code/deploy file"


def _verify_block(c: Claim, idx: Index) -> tuple[str, str]:
    for parent in ("blocks", "plugins"):
        if f"{parent}/{c.value}" in idx.dirs:
            return "TRUE", f"{parent}/{c.value}/ exists"
    if c.value in idx.block_ids:
        return "TRUE", "id listed in a template.toml"
    return "FALSE", f"no blocks/{c.value}/ and no template lists that id"


def _verify_command(c: Claim, idx: Index) -> tuple[str, str]:
    try:
        argv = shlex.split(c.value)
    except ValueError:
        return "UNVERIFIABLE", "not parseable"
    if len(argv) >= 2 and argv[0] in ("python", "python3") and not argv[1].startswith("-"):
        target = argv[1]
        if re.search(r"[$<*{`]", target):
            return "UNVERIFIABLE", "script path is a placeholder"
        src_dir = posixpath.dirname(c.source)
        cands = [posixpath.normpath(target)]
        if src_dir:
            cands.append(posixpath.normpath(posixpath.join(src_dir, target)))
        for cand in cands:
            if cand in idx.tracked_set:
                return "TRUE", f"script tracked: {cand}"
        return "FALSE", f"script not tracked: {target}"
    return "UNVERIFIABLE", "not a python script command; parsed only, never run"


_VERIFIERS = {
    "path": _verify_path, "module": _verify_module, "symbol": _verify_symbol, "env": _verify_env,
    "port": _verify_port, "block": _verify_block, "command": _verify_command,
}


def verify(claims: list[Claim], root: Path) -> list[Claim]:
    idx = Index(Path(root))
    out = []
    for c in claims:
        fn = _VERIFIERS.get(c.kind)
        verdict, evidence = fn(c, idx) if fn else ("UNVERIFIABLE", "prose claims are judged by hand")
        out.append(replace(c, verdict=verdict, evidence=evidence))
    return out


def summary_line(claims: list[Claim]) -> str:
    n = Counter(c.verdict for c in claims)
    return (f"claims: {len(claims)}  true: {n['TRUE']}  false: {n['FALSE']}  "
            f"stale: {n['STALE']}  unverifiable: {n['UNVERIFIABLE']}")


# --------------------------------------------------------------------------- report

_ROW = re.compile(r"^\|(.*)\|\s*$")


def judged_rows(judged_md: str) -> list[tuple[str, str]]:
    """(line, verdict) for every table row whose last cell is a verdict word."""
    rows = []
    for line in judged_md.splitlines():
        m = _ROW.match(line)
        if not m:
            continue
        cells = [x.strip() for x in m.group(1).split("|")]
        verdict = cells[-1].strip("*` ").upper()
        if verdict in VERDICTS:
            rows.append((line, verdict))
    return rows


def _cell(s: str, limit: int = 160) -> str:
    s = s.replace("|", "\\|").replace("\n", " ")
    return s if len(s) <= limit else s[: limit - 1] + "…"


TRUE_RULES = (
    ("short form; tracked file of that name", "basename match anywhere in the tree"),
    ("name appears in the code", "name found as text in tracked code"),
    ("short form in a table row", "table-row short form"),
)


def report(claims: list[Claim], judged_md: str) -> str:
    mech = summary_line(claims)
    jr = judged_rows(judged_md)
    jn = Counter(v for _, v in jr)
    allv = Counter(c.verdict for c in claims) + jn
    total = len(claims) + len(jr)
    lines = [
        "# Drift audit 2026-12", "",
        "Every checkable claim of the docs, checked against the code. "
        "Mechanical claims (path, module, command, port, env, block, symbol) are verified by "
        "`tools/drift_audit.py`; prose claims are judged by hand in the table further down. "
        "A mechanical FALSE or STALE row is a candidate: the triage after the judged table "
        "separates real drift from run-time paths, instance paths and external references. "
        "STALE on a path means it appears in the history of the clone the audit ran in; "
        "on a clone that holds only the public history the same row reads FALSE.", "",
        mech,
        f"judged prose rows: {len(jr)}  true: {jn['TRUE']}  false: {jn['FALSE']}  "
        f"stale: {jn['STALE']}  unverifiable: {jn['UNVERIFIABLE']}",
        f"all: {total}  true: {allv['TRUE']}  false: {allv['FALSE']}  stale: {allv['STALE']}  "
        f"unverifiable: {allv['UNVERIFIABLE']}  fixed: 0", "",
        "The first line is the script's own summary. The second counts the hand-judged rows, "
        "the third adds both. `fixed` counts claims corrected by follow-up pull requests merged "
        "so far.", "",
        "## Mechanical claims by kind and verdict", "",
        "| kind | true | false | stale | unverifiable |", "|---|---:|---:|---:|---:|",
    ]
    by_kind: dict[str, Counter] = defaultdict(Counter)
    for c in claims:
        by_kind[c.kind][c.verdict] += 1
    for k in KINDS:
        if k in by_kind:
            n = by_kind[k]
            lines.append(f"| {k} | {n['TRUE']} | {n['FALSE']} | {n['STALE']} | {n['UNVERIFIABLE']} |")
    lines += ["", "## Mechanical TRUE path rows by matching rule", "",
              "A TRUE path row rests on one of four rules. The last three are lenient: they accept "
              "a name without proving that the doc points at that very file.", "",
              "| rule | rows |", "|---|---:|"]
    rule_n: Counter = Counter()
    for c in claims:
        if c.verdict == "TRUE" and c.kind == "path":
            rule_n[next((name for prefix, name in TRUE_RULES if c.evidence.startswith(prefix)),
                        "exact or relative path")] += 1
    for name in ("exact or relative path", "basename match anywhere in the tree",
                 "name found as text in tracked code", "table-row short form"):
        lines.append(f"| {name} | {rule_n[name]} |")
    for verdict in ("FALSE", "STALE", "TRUE", "UNVERIFIABLE"):
        sel = [c for c in claims if c.verdict == verdict]
        lines += ["", f"## Mechanical claims: {verdict} ({len(sel)})", ""]
        grouped: dict[str, list[Claim]] = defaultdict(list)
        for c in sel:
            grouped[c.source].append(c)
        if verdict in ("FALSE", "STALE"):
            for src in sorted(grouped):
                lines += [f"### {src}", "", "| claim | source file:line | kind | evidence |", "|---|---|---|---|"]
                for c in grouped[src]:
                    lines.append(f"| `{_cell(c.value, 100)}` | {c.source}:{c.line} | {c.kind} | {_cell(c.evidence)} |")
                lines.append("")
        else:
            lines += ["Listed per source and kind; the full rows are in the script's JSON output.", "",
                      "| source | " + " | ".join(k for k in KINDS if k != "prose") + " | sum |",
                      "|---|" + "---:|" * len([k for k in KINDS if k != "prose"]) + "---:|"]
            for src in sorted(grouped):
                n = Counter(c.kind for c in grouped[src])
                lines.append(f"| {src} | " + " | ".join(str(n[k]) for k in KINDS if k != "prose")
                             + f" | {len(grouped[src])} |")
    lines += ["", "## Judged prose claims", ""]
    if "## Clusters" in judged_md:
        head, tail = judged_md.split("## Clusters", 1)
        lines += [head.rstrip(), "", "## Clusters" + tail.rstrip()]
    else:
        lines += [judged_md.rstrip(), "", "## Clusters", "", "(none recorded)"]
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------- CLI

def _repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def _read_claims(path: str) -> list[Claim]:
    f = sys.stdin if path == "-" else open(path, encoding="utf-8")
    with f:
        return [Claim(**json.loads(line)) for line in f if line.strip()]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", type=Path, default=_repo_root())
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("extract")
    e.add_argument("--sources", nargs="+", metavar="DOC",
                   help="repo-relative documents to extract from (default: every audited source)")
    v = sub.add_parser("verify")
    v.add_argument("claims", help="JSON lines from `extract`, or - for stdin")
    r = sub.add_parser("report")
    r.add_argument("verdicts")
    r.add_argument("judged")
    a = ap.parse_args(argv)
    if a.cmd == "extract":
        for c in extract(a.root, a.sources):
            print(json.dumps(asdict(c), ensure_ascii=False))
    elif a.cmd == "verify":
        claims = _read_claims(a.claims)
        if not claims:
            print("error: no claims to verify (empty input; did `extract` fail?)", file=sys.stderr)
            return 1
        out = verify(claims, a.root)
        for c in out:
            print(json.dumps(asdict(c), ensure_ascii=False))
        print(summary_line(out), file=sys.stderr)
    else:
        judged = Path(a.judged).read_text(encoding="utf-8")
        sys.stdout.write(report(_read_claims(a.verdicts), judged))
    return 0


if __name__ == "__main__":
    sys.exit(main())
