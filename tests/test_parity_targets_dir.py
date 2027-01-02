# tests/test_parity_targets_dir.py
"""N3: the original target is reachable only through an explicit target directory."""
from tools.parity import targets_dir


def test_no_path_no_target_even_with_a_target_file_in_cwd(tmp_path, monkeypatch):
    (tmp_path / "parity_plugin.py").write_text("TARGETS = {'original': object}\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv(targets_dir.ENV, raising=False)
    monkeypatch.delenv("PARITY_PLUGIN_PATH", raising=False)
    assert targets_dir.targets_dir(None) is None
    cls, why = targets_dir.resolve("original", None)
    assert cls is None and why == "target not found"


def test_env_path_loads_targets(tmp_path, monkeypatch):
    (tmp_path / "parity_plugin.py").write_text("class T:\n    name = 'original'\nTARGETS = {'original': T}\n",
                                               encoding="utf-8")
    monkeypatch.setenv(targets_dir.ENV, str(tmp_path))
    cls, why = targets_dir.resolve("original", None)
    assert why is None and cls.name == "original"


def test_given_path_wins_over_env(tmp_path, monkeypatch):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir()
    b.mkdir()
    (a / "parity_plugin.py").write_text("TARGETS = {'original': 'A'}\n", encoding="utf-8")
    (b / "parity_plugin.py").write_text("TARGETS = {'original': 'B'}\n", encoding="utf-8")
    monkeypatch.setenv(targets_dir.ENV, str(b))
    assert targets_dir.resolve("original", str(a)) == ("A", None)


def test_missing_target_file_is_a_reason_not_an_error(tmp_path):
    assert targets_dir.resolve("original", str(tmp_path)) == (None, "target not found")


def test_builtin_names_never_need_a_target_directory(monkeypatch):
    monkeypatch.delenv(targets_dir.ENV, raising=False)
    assert set(targets_dir.BUILTIN) == {"port", "port-production", "port-quote-wall"}


def test_importing_the_harness_loads_no_target_file():
    import os
    import subprocess
    import sys
    from pathlib import Path
    repo = Path(__file__).resolve().parents[1]
    code = ("import sys, tools.parity.targets_dir, tools.parity.target; "
            "print(sorted(m for m in sys.modules if m.startswith('parity_plugin')))")
    env = {k: v for k, v in os.environ.items() if k not in (targets_dir.ENV, "PARITY_PLUGIN_PATH")}
    out = subprocess.run([sys.executable, "-c", code], cwd=repo, env=env, capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "[]"


def test_old_env_var_still_works_and_warns(tmp_path, monkeypatch, capsys):
    (tmp_path / "parity_plugin.py").write_text("TARGETS = {'original': 'A'}\n", encoding="utf-8")
    monkeypatch.delenv(targets_dir.ENV, raising=False)
    monkeypatch.setenv("PARITY_PLUGIN_PATH", str(tmp_path))
    assert targets_dir.resolve("original", None) == ("A", None)
    assert "PARITY_TARGETS_PATH" in capsys.readouterr().err


def test_new_env_var_wins_over_old(tmp_path, monkeypatch, capsys):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir()
    b.mkdir()
    (a / "parity_plugin.py").write_text("TARGETS = {'original': 'NEW'}\n", encoding="utf-8")
    (b / "parity_plugin.py").write_text("TARGETS = {'original': 'OLD'}\n", encoding="utf-8")
    monkeypatch.setenv(targets_dir.ENV, str(a))
    monkeypatch.setenv("PARITY_PLUGIN_PATH", str(b))
    assert targets_dir.resolve("original", None) == ("NEW", None)
    assert "deprecated" not in capsys.readouterr().err


_UNAVAILABLE = ("class T:\n    name = 'original'\n    def available(self):\n        return 'test stop'\n"
                "TARGETS = {'original': T}\n")


def _run(tmp_path, flag):
    from tools.parity.__main__ import main
    (tmp_path / "parity_plugin.py").write_text(_UNAVAILABLE, encoding="utf-8")
    return main(["run", "--target", "original", "--scenario", "x", "--out", str(tmp_path / "o"),
                 flag, str(tmp_path)])


def test_run_accepts_old_plugin_flag_with_a_warning(tmp_path, capsys):
    assert _run(tmp_path, "--plugin") == 2
    out = capsys.readouterr()
    assert "target unavailable: original (test stop)" in out.out
    assert "--targets" in out.err


def test_run_accepts_targets_flag(tmp_path, capsys):
    assert _run(tmp_path, "--targets") == 2
    out = capsys.readouterr()
    assert "target unavailable: original (test stop)" in out.out
    assert "deprecated" not in out.err
