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
| block | Unit or segment. | — | `shared/blocks.py::Block` | plugin, segment |
| block host | Router. | — | `shared/blocks.py::BlockHost` | kernel |
""")


def test_styles_are_generated_from_the_glossary():
    styles = g.vale_styles(ENTRIES)
    assert "operator view: operator console" in styles["Deprecated.yml"]
    assert "block host: kernel" in styles["Proposed.yml"]
    assert "- blocks?" in styles["TwoMeanings.yml"]


def test_ui_hits_find_deprecated_words_in_string_values(tmp_path):
    hits = g.ui_hits(ENTRIES, [("surfaces/x/texts.js", 3, "Open the operator view")])
    assert hits == ["surfaces/x/texts.js:3: 'operator view' -> use 'operator console'"]


def test_ui_strings_reads_texts_js_values():
    strings = g.ui_strings(ROOT)
    assert ("surfaces/operator_console/texts.js", 10, "Meeting chat") in strings


def test_warn_mode_always_exits_zero(capsys):
    assert g.lint(ROOT, mode="warn") == 0
    assert "vocabulary lint (warn):" in capsys.readouterr().out


def test_committed_styles_are_up_to_date():
    text = (ROOT / "docs/glossary.md").read_text(encoding="utf-8")
    for name, body in g.vale_styles(g.parse(text)).items():
        assert (ROOT / ".vale/styles/CoThinker" / name).read_text(encoding="utf-8") == body
