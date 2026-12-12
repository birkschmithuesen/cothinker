# tests/test_state_coverage.py
"""ADR 0035 rule 3: every declared state has a level-1 test that reaches it, and no test
refers to a state that is not declared. A test says which state it reaches with
`@pytest.mark.reaches("<state id>")`."""
from pathlib import Path

from tools import state_coverage

REPO = Path(__file__).resolve().parents[1]
MANIFEST = """
schema = "cothinker-surface/1"
name = "demo"
state_coverage = true

[views.board]
title = "board"
states = [
  { id = "demo-board-empty", state = "empty", when = { "board.n" = "==0" }, trigger = "nothing yet" },
  { id = "demo-board-full", state = "full", when = { "board.n" = ">=1" }, trigger = "one item" },
]
"""


def repo_with(tmp_path, tests: str) -> Path:
    (tmp_path / "surfaces" / "demo" / "tests").mkdir(parents=True)
    (tmp_path / "surfaces" / "demo" / "surface.toml").write_text(MANIFEST, encoding="utf-8")
    (tmp_path / "surfaces" / "demo" / "tests" / "test_demo.py").write_text(tests, encoding="utf-8")
    return tmp_path


COVERING = '''
import pytest

@pytest.mark.reaches("demo-board-empty")
def test_empty():
    pass

@pytest.mark.reaches("demo-board-full")
def test_full():
    pass
'''


def test_covered_declaration_is_clean(tmp_path):
    assert state_coverage.check(repo_with(tmp_path, COVERING)) == []


def test_a_state_without_a_test_is_reported(tmp_path):
    repo = repo_with(tmp_path, COVERING.replace('"demo-board-full"', '"demo-board-empty"'))
    assert state_coverage.check(repo) == ["UNREACHED demo-board-full"]


def test_a_test_naming_an_undeclared_state_is_reported(tmp_path):
    ghost = COVERING + """
@pytest.mark.reaches("demo-board-ghost")
def test_ghost():
    pass
"""
    repo = repo_with(tmp_path, ghost)
    assert state_coverage.check(repo) == ["UNDECLARED demo-board-ghost (surfaces/demo/tests/test_demo.py::test_ghost)"]


def test_a_state_id_is_declared_once(tmp_path):
    repo = repo_with(tmp_path, COVERING)
    manifest = repo / "surfaces" / "demo" / "surface.toml"
    manifest.write_text(MANIFEST.replace("demo-board-full", "demo-board-empty"), encoding="utf-8")
    assert "DUPLICATE demo-board-empty" in state_coverage.check(repo)


def test_a_surface_without_the_flag_is_not_checked(tmp_path):
    repo = repo_with(tmp_path, "")
    manifest = repo / "surfaces" / "demo" / "surface.toml"
    manifest.write_text(MANIFEST.replace("state_coverage = true\n", ""), encoding="utf-8")
    assert state_coverage.check(repo) == []


def test_quote_wall_declares_states_and_every_one_is_reached():
    declared = state_coverage.declared(REPO / "surfaces" / "quote_wall" / "surface.toml")
    assert len(declared) >= 12
    assert state_coverage.check(REPO, surfaces=["quote_wall"]) == []


def test_every_port_citation_of_the_quote_wall_manifest_points_at_a_line_of_this_repository():
    import tomllib
    man = tomllib.loads((REPO / "surfaces" / "quote_wall" / "surface.toml").read_text(encoding="utf-8"))
    cited = []
    for view in man["views"].values():
        cited += [e for row in view["states"] for e in row["evidence"]]
        cited += [e for fact in view["facts"].values() for e in fact["evidence"]]
    bad = []
    for ev in cited:
        kind, path, line = ev.split(":")
        last = int(line.split("-")[-1])
        f = REPO / path
        if kind != "port" or not f.is_file() or last > len(f.read_text(encoding="utf-8").splitlines()):
            bad.append(ev)
    assert bad == []
