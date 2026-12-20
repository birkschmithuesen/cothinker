"""Glossary checks (a, b) and the generated plugin section (level 1, no network)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import glossary as g  # noqa: E402

SAMPLE = """# Glossary

## Terms you will see (user)
| Term | Definition | Deprecated synonyms | Code | UI labels |
|---|---|---|---|---|
| stage | The meeting web view. | Bühne, buehne | `stage/stage.py::stage_parts` | Stage |

## Terms for developers
| Term | Definition | Deprecated synonyms | Code | Proposed canonical |
|---|---|---|---|---|
| block host | Routes events to blocks. | event bus | `shared/blocks.py::BlockHost` | kernel |
| ghost | Not real. | — | `shared/blocks.py::NoSuchThing` | — |
"""


def test_parse_reads_both_sections():
    entries = g.parse(SAMPLE)
    assert [(e.section, e.term) for e in entries] == [
        ("user", "stage"), ("developer", "block host"), ("developer", "ghost")]
    assert entries[0].deprecated == ("Bühne", "buehne")
    assert entries[1].extra == ("kernel",)


def test_code_refs_must_resolve_file_and_symbol():
    errors = g.code_ref_errors(g.parse(SAMPLE), ROOT)
    assert errors == ["ghost: shared/blocks.py has no symbol NoSuchThing"]


def test_generated_section_is_idempotent():
    from shared.manifest import load_all
    text = (ROOT / "docs/glossary.md").read_text(encoding="utf-8")
    assert g.regenerate(text, load_all(ROOT)) == text


def test_repository_glossary_is_clean():
    assert g.check(ROOT) == []


# --- symbol resolution on synthetic tracked files ---------------------------

import subprocess  # noqa: E402

import pytest  # noqa: E402

from shared.manifest import Manifest  # noqa: E402

PY_SOURCE = '''
class Outer:
    attr = 1
    def method(self):
        inner_only = 2
    class Nested:
        pass

def func():
    local_only = 3

side_effect_call()
'''

JS_SOURCE = "export function renderView() {}\nconst superRenderViewer = 1;\n"


@pytest.fixture()
def repo(tmp_path):
    (tmp_path / "mod.py").write_text(PY_SOURCE, encoding="utf-8")
    (tmp_path / "views.js").write_text(JS_SOURCE, encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
    return tmp_path


def _errors(repo, *refs):
    rows = "\n".join(f"| t{i} | d | — | `{r}` | — |" for i, r in enumerate(refs))
    text = ("## Terms for developers\n| Term | D | S | Code | P |\n"
            f"|---|---|---|---|---|\n{rows}\n")
    return g.code_ref_errors(g.parse(text), repo)


def test_non_python_symbol_resolves_as_whole_word(repo):
    assert _errors(repo, "views.js::renderView") == []


def test_non_python_missing_symbol_is_reported(repo):
    assert _errors(repo, "views.js::NoSuchThing") == [
        "t0: views.js has no symbol NoSuchThing"]


def test_non_python_substring_of_longer_word_does_not_match(repo):
    assert _errors(repo, "views.js::Render") == [
        "t0: views.js has no symbol Render"]
    assert _errors(repo, "views.js::RenderView") == [
        "t0: views.js has no symbol RenderView"]


def test_python_class_members_resolve(repo):
    assert _errors(repo, "mod.py::Outer", "mod.py::method", "mod.py::attr",
                   "mod.py::Nested", "mod.py::func") == []


def test_python_function_locals_and_bare_calls_do_not_resolve(repo):
    assert _errors(repo, "mod.py::inner_only", "mod.py::local_only",
                   "mod.py::side_effect_call") == [
        "t0: mod.py has no symbol inner_only",
        "t1: mod.py has no symbol local_only",
        "t2: mod.py has no symbol side_effect_call"]


# --- malformed structure ----------------------------------------------------

def test_row_with_wrong_cell_count_is_an_error():
    text = SAMPLE.replace("| kernel |", "| kernel | extra |")
    errors = g.structure_errors(text)
    assert len(errors) == 1
    assert "block host" in errors[0] and "5" in errors[0]


def test_missing_sections_are_errors():
    no_dev = SAMPLE.replace("## Terms for developers", "## Developer terms")
    no_user = SAMPLE.replace("## Terms you will see (user)", "## Words")
    assert g.structure_errors(no_dev) == [
        "docs/glossary.md: no 'Terms for developers' section"]
    assert g.structure_errors(no_user) == [
        "docs/glossary.md: no 'Terms you will see' section"]
    assert g.structure_errors(SAMPLE) == []


def test_check_reports_structure_errors(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs/glossary.md").write_text(
        SAMPLE.replace("## Terms for developers", "## Other"), encoding="utf-8")
    assert any("no 'Terms for developers' section" in e
               for e in g.check(tmp_path))


# --- generated table ordering -----------------------------------------------

def test_render_plugins_sorted_by_title_not_folder():
    a = Manifest("aaa", "a", "Zebra", "Z thing.", "user", {})
    b = Manifest("zzz", "z", "Apple", "A thing.", "user", {})
    lines = g.render_plugins([a, b]).splitlines()[2:]
    assert [l.split("|")[1].strip() for l in lines] == ["Apple", "Zebra"]
