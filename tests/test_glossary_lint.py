# CoThinker — tests/test_glossary_lint.py: vocabulary lint generated from the glossary
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
from pathlib import Path

from tools import glossary as g

ROOT = Path(__file__).resolve().parents[1]
ENTRIES = g.parse("""## Terms you will see (user)
| Term | Definition | Deprecated synonyms | Code | UI labels |
|---|---|---|---|---|
| operator console | The operator's page. | operator view | `surfaces/operator_console/texts.js` | Operator |

## Terms for developers
| Term | Definition | Deprecated synonyms | Code | Proposed canonical |
|---|---|---|---|---|
| plugin | A working unit. | block | `shared/kernel.py::Plugin` | — |
""")


def test_styles_are_generated_from_the_glossary():
    styles = g.vale_styles(ENTRIES)
    assert "operator view: operator console" in styles["Deprecated.yml"]
    assert "block: plugin" in styles["Deprecated.yml"]


def test_ui_hits_find_deprecated_words_in_string_values(tmp_path):
    hits = g.ui_hits(ENTRIES, [("surfaces/x/texts.js", 3, "Open the operator view")])
    assert hits == ["surfaces/x/texts.js:3: 'operator view' -> use 'operator console'"]


def test_german_word_is_allowed_only_in_a_german_source():
    entries = g.parse("""## Terms you will see (user)
| Term | Definition | Deprecated synonyms | Code | UI labels |
|---|---|---|---|---|
| stage | The meeting web view. | Bühne, buehne | `stage/stage.py::stage_parts` | Stage |
| operator console | The operator's page. | operator view | `surfaces/operator_console/texts.js` | Operator |
""")
    german = [("gateway/stage_texts.py", 85, "Bühne nach dem Neustart")]
    assert g.ui_hits(entries, german) == []
    english = [("surfaces/x/texts.js", 3, "Bühne")]
    assert g.ui_hits(entries, english) == ["surfaces/x/texts.js:3: 'Bühne' -> use 'stage'"]
    other = [("gateway/stage_texts.py", 85, "Open the operator view")]
    assert len(g.ui_hits(entries, other)) == 1


def test_ui_strings_reads_texts_js_values():
    strings = g.ui_strings(ROOT)
    assert ("surfaces/operator_console/texts.js", 10, "Meeting chat") in strings


GLOSSARY_TMP = """# Glossary
## Terms you will see (user)
| Term | Definition | Deprecated synonyms | Code | UI labels |
|---|---|---|---|---|
| operator console | The operator's page. | operator view | `surfaces/operator_console/texts.js` | Operator |

## Terms for developers
| Term | Definition | Deprecated synonyms | Code | Proposed canonical |
|---|---|---|---|---|
"""


def _tmp_root(tmp_path, ui_text):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs/glossary.md").write_text(GLOSSARY_TMP, encoding="utf-8")
    (tmp_path / "surfaces/x").mkdir(parents=True)
    (tmp_path / "surfaces/x/texts.js").write_text(
        "export const TEXT = {\n  a: \"" + ui_text + "\",\n};\n", encoding="utf-8")
    return tmp_path


def test_lint_mode_is_fail():
    assert g.LINT_MODE == "fail"


def test_fail_mode_counts_ui_hits(tmp_path, monkeypatch):
    root = _tmp_root(tmp_path, "Open the operator view")
    monkeypatch.setattr(g.shutil, "which", lambda name: None)
    assert g.lint(root, mode="fail") == 1


def test_fail_mode_without_findings_exits_zero_without_vale(tmp_path, monkeypatch, capsys):
    root = _tmp_root(tmp_path, "Open the operator console")
    monkeypatch.setattr(g.shutil, "which", lambda name: None)
    assert g.lint(root, mode="fail") == 0
    assert "vocabulary lint (fail): 0 findings" in capsys.readouterr().out


def test_require_vale_fails_without_vale(tmp_path, monkeypatch):
    root = _tmp_root(tmp_path, "Open the operator console")
    monkeypatch.setattr(g.shutil, "which", lambda name: None)
    assert g.lint(root, mode="fail", require_vale=True) == 2


def test_vale_error_is_surfaced_not_counted_as_clean(tmp_path, monkeypatch, capsys):
    root = _tmp_root(tmp_path, "Open the operator console")
    monkeypatch.setattr(g.shutil, "which", lambda name: "/usr/bin/vale")
    monkeypatch.setattr(g, "_prose_targets", lambda r: ["docs"])
    monkeypatch.setattr(
        g.subprocess, "run",
        lambda *a, **k: g.subprocess.CompletedProcess(
            a, 2, stdout="", stderr="E201: 'IgnoredScopes' is a core option"))
    assert g.lint(root, mode="fail") == 2
    assert "E201: 'IgnoredScopes' is a core option" in capsys.readouterr().err


def test_repository_is_clean_in_fail_mode(monkeypatch, capsys):
    monkeypatch.setattr(g.shutil, "which", lambda name: None)
    assert g.lint(ROOT) == 0
    assert "vocabulary lint (fail): 0 findings" in capsys.readouterr().out


def test_empty_styles_are_not_generated():
    styles = g.vale_styles(ENTRIES)
    assert set(styles) == {"Deprecated.yml"}


def test_warn_mode_always_exits_zero(capsys):
    assert g.lint(ROOT, mode="warn") == 0
    assert "vocabulary lint (warn):" in capsys.readouterr().out


def test_committed_styles_are_up_to_date():
    text = (ROOT / "docs/glossary.md").read_text(encoding="utf-8")
    styles = g.vale_styles(g.parse(text))
    for name, body in styles.items():
        assert (ROOT / ".vale/styles/CoThinker" / name).read_text(encoding="utf-8") == body
    committed = {f.name for f in (ROOT / ".vale/styles/CoThinker").glob("*.yml")}
    assert committed == set(styles)
