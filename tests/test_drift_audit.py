"""Level-1 tests for tools/drift_audit.py on a throw-away git repo (no network)."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import drift_audit as da  # noqa: E402


def _repo(tmp_path: Path, files: dict[str, str]) -> Path:
    for rel, text in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "add", "-A"], check=True)
    return tmp_path


def test_path_claims_resolve_from_root_and_from_the_source_dir(tmp_path):
    root = _repo(tmp_path, {
        "README.md": "See `pkg/mod.py` and `pkg/gone.py`.\n",
        "pkg/README.md": "Local: `mod.py`.\n",
        "pkg/mod.py": "X = 1\n",
    })
    claims = da.verify(da.extract(root), root)
    by_value = {(c.source, c.value): c.verdict for c in claims if c.kind == "path"}
    assert by_value[("README.md", "pkg/mod.py")] == "TRUE"
    assert by_value[("README.md", "pkg/gone.py")] in ("FALSE", "STALE")
    assert by_value[("pkg/README.md", "mod.py")] == "TRUE"


def test_stale_means_the_path_existed_in_history(tmp_path):
    root = _repo(tmp_path, {"README.md": "Old: `old/thing.py`.\n", "old/thing.py": "\n"})
    env = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
    subprocess.run(["git", "-C", str(root), "commit", "-qm", "a"], check=True, env=env)
    subprocess.run(["git", "-C", str(root), "rm", "-q", "old/thing.py"], check=True)
    subprocess.run(["git", "-C", str(root), "commit", "-qm", "b"], check=True, env=env)
    [c] = [c for c in da.verify(da.extract(root), root) if c.value == "old/thing.py"]
    assert c.verdict == "STALE"


def test_symbol_claims_use_ast(tmp_path):
    root = _repo(tmp_path, {
        "README.md": "Call `make_block()` from `pkg/mod.py`; `NoSuch()` does not exist.\n",
        "pkg/mod.py": "def make_block():\n    return 1\n",
    })
    verdicts = {c.value: c.verdict for c in da.verify(da.extract(root), root) if c.kind == "symbol"}
    assert verdicts["make_block"] == "TRUE"
    assert verdicts["NoSuch"] == "FALSE"


def test_commands_are_parsed_never_run(tmp_path):
    root = _repo(tmp_path, {"README.md": "```bash\npython3 tools/missing.py --x\nrm -rf /\n```\n"})
    cmds = [c for c in da.verify(da.extract(root), root) if c.kind == "command"]
    assert {c.value for c in cmds} == {"python3 tools/missing.py --x", "rm -rf /"}
    assert next(c for c in cmds if "missing" in c.value).verdict == "FALSE"
    assert next(c for c in cmds if c.value.startswith("rm")).verdict == "UNVERIFIABLE"


def test_only_accepted_adrs_are_sources(tmp_path):
    root = _repo(tmp_path, {
        "docs/adr/0001-a.md": "- **Status:** accepted\n`x/y.py`\n",
        "docs/adr/0002-b.md": "- **Status:** proposed\n`x/z.py`\n",
    })
    sources = {c.source for c in da.extract(root)}
    assert "docs/adr/0001-a.md" in sources
    assert "docs/adr/0002-b.md" not in sources
