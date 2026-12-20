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
