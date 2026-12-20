"""Level-1 tests for tools/drift_audit.py on a throw-away git repo (no network)."""
from __future__ import annotations

import json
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


def _one(root: Path, kind: str, value: str) -> str:
    return next(c.verdict for c in da.verify(da.extract(root), root) if c.kind == kind and c.value == value)


def test_glob_paths_need_a_tracked_match(tmp_path):
    root = _repo(tmp_path, {"README.md": "See `pkg/*.py` and `nope/*.py`.\n", "pkg/a.py": "X = 1\n"})
    assert _one(root, "path", "pkg/*.py") == "TRUE"
    assert _one(root, "path", "nope/*.py") == "FALSE"


def test_module_claims_check_file_then_attribute(tmp_path):
    root = _repo(tmp_path, {
        "README.md": "Use `pkg.mod`, `pkg.mod.thing`, `pkg.mod.gone`, `other.mod` and `zzz.mod`.\n",
        "pkg/__init__.py": "",
        "pkg/mod.py": "def thing():\n    pass\n",
    })
    assert _one(root, "module", "pkg.mod") == "TRUE"
    assert _one(root, "module", "pkg.mod.thing") == "TRUE"
    assert _one(root, "module", "pkg.mod.gone") == "FALSE"
    assert _one(root, "module", "zzz.mod") == "UNVERIFIABLE"


def test_port_claims_match_numbers_in_code(tmp_path):
    root = _repo(tmp_path, {"README.md": "Listens on port 8123, not port 9999.\n", "srv.py": "PORT = 8123\n"})
    assert _one(root, "port", "8123") == "TRUE"
    assert _one(root, "port", "9999") == "UNVERIFIABLE"


def test_env_claims_match_names_in_code(tmp_path):
    root = _repo(tmp_path, {"README.md": "Set `DEMO_TOKEN` or `DEMO_GONE`.\n",
                            "run.py": "import os\nos.environ.get('DEMO_TOKEN')\n"})
    assert _one(root, "env", "DEMO_TOKEN") == "TRUE"
    assert _one(root, "env", "DEMO_GONE") == "FALSE"


def test_block_claims_match_dirs_and_template_ids(tmp_path):
    root = _repo(tmp_path, {
        "README.md": "See blocks/alpha, blocks/missing and `beta-ish`.\n",
        "blocks/alpha/x.py": "",
        "templates/t/template.toml": '[[blocks]]\nid = "beta-ish"\n',
    })
    assert _one(root, "block", "alpha") == "TRUE"
    assert _one(root, "block", "missing") == "FALSE"
    assert _one(root, "block", "beta-ish") == "TRUE"


def test_cli_extract_accepts_sources(tmp_path, capsys):
    root = _repo(tmp_path, {"README.md": "`a/b.py`\n", "other.md": "`c/d.py`\n"})
    assert da.main(["--root", str(root), "extract", "--sources", "other.md"]) == 0
    srcs = {json.loads(l)["source"] for l in capsys.readouterr().out.splitlines()}
    assert srcs == {"other.md"}


def test_verify_of_zero_claims_is_an_error(tmp_path, capsys):
    root = _repo(tmp_path, {"README.md": "x\n"})
    empty = tmp_path / "empty.jsonl"
    empty.write_text("", encoding="utf-8")
    assert da.main(["--root", str(root), "verify", str(empty)]) != 0
    assert "no claims" in capsys.readouterr().err


def test_report_counts_true_rows_by_lenient_rule():
    mk = lambda i, ev: da.Claim(f"c{i}", "README.md", i, "path", "t", "v", "TRUE", ev)
    claims = [mk(1, "tracked: a/b.py"),
              mk(2, "short form; tracked file of that name: a/b.py (+1)"),
              mk(3, "name appears in the code (runtime file or constant)"),
              mk(4, "short form in a table row; the only tracked match is a/b.py")]
    text = da.report(claims, "| x | y | z | TRUE |\n")
    assert "| basename match anywhere in the tree | 1 |" in text
    assert "| name found as text in tracked code | 1 |" in text
    assert "| table-row short form | 1 |" in text
    assert "| exact or relative path | 1 |" in text
