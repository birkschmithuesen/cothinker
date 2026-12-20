# tests/test_parity_plugins.py
"""N3: the original target is reachable only through an explicit plugin path."""
from tools.parity import plugins


def test_no_path_no_plugin_even_with_a_plugin_in_cwd(tmp_path, monkeypatch):
    (tmp_path / "parity_plugin.py").write_text("TARGETS = {'original': object}\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv(plugins.ENV, raising=False)
    assert plugins.plugin_dir(None) is None
    cls, why = plugins.resolve("original", None)
    assert cls is None and why == "plugin not found"


def test_env_path_loads_targets(tmp_path, monkeypatch):
    (tmp_path / "parity_plugin.py").write_text("class T:\n    name = 'original'\nTARGETS = {'original': T}\n",
                                               encoding="utf-8")
    monkeypatch.setenv(plugins.ENV, str(tmp_path))
    cls, why = plugins.resolve("original", None)
    assert why is None and cls.name == "original"


def test_given_path_wins_over_env(tmp_path, monkeypatch):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir()
    b.mkdir()
    (a / "parity_plugin.py").write_text("TARGETS = {'original': 'A'}\n", encoding="utf-8")
    (b / "parity_plugin.py").write_text("TARGETS = {'original': 'B'}\n", encoding="utf-8")
    monkeypatch.setenv(plugins.ENV, str(b))
    assert plugins.resolve("original", str(a)) == ("A", None)


def test_missing_plugin_file_is_a_reason_not_an_error(tmp_path):
    assert plugins.resolve("original", str(tmp_path)) == (None, "plugin not found")


def test_builtin_names_never_need_a_plugin(monkeypatch):
    monkeypatch.delenv(plugins.ENV, raising=False)
    assert set(plugins.BUILTIN) == {"port", "port-production", "port-quote-wall"}


def test_importing_the_harness_loads_no_plugin():
    import os
    import subprocess
    import sys
    from pathlib import Path
    repo = Path(__file__).resolve().parents[1]
    code = ("import sys, tools.parity.plugins, tools.parity.target; "
            "print(sorted(m for m in sys.modules if m.startswith('parity_plugin')))")
    env = {k: v for k, v in os.environ.items() if k != plugins.ENV}
    out = subprocess.run([sys.executable, "-c", code], cwd=repo, env=env, capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "[]"
