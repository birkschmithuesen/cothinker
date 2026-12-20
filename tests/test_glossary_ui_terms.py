# tests/test_glossary_ui_terms.py
"""#365: every term shown in the stage and operator console UI appears in
docs/glossary.md (as a user term or in a user row's "UI labels")."""
import json
import re
import shutil
from html.parser import HTMLParser
from pathlib import Path

from tools import glossary as g

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/live_session/step-2.json"


def glossary_words() -> set[str]:
    words = set()
    for e in g.parse((ROOT / "docs/glossary.md").read_text(encoding="utf-8")):
        if e.section == "user":
            words.add(e.term.casefold())
            words.update(x.casefold() for x in e.extra)
    return words


def operator_console_terms(root: Path) -> set[str]:
    text = (root / "surfaces/operator_console/texts.js").read_text(encoding="utf-8")
    terms = set()
    for key in ("panels", "label"):
        block = re.search(key + r":\s*\{(.*?)\}", text, re.S).group(1)
        terms.update(re.findall(r'"([^"]+)"', block))
    terms.update(re.findall(r'chatFrame:\s*"([^"]+)"', text))
    terms.update(t.strip() for t in re.search(r'brand:\s*"([^"]+)"', text).group(1).split("·"))
    return terms


class _Headings(HTMLParser):
    def __init__(self):
        super().__init__()
        self.terms, self._in = set(), None

    def handle_starttag(self, tag, attrs):
        if tag in ("h2", "h3", "summary", "button", "label"):
            self._in = tag
        for key in ("aria-label", "title"):
            label = dict(attrs).get(key)
            if label:
                self.terms.add(label.strip())

    def handle_endtag(self, tag):
        if tag == self._in:
            self._in = None

    def handle_data(self, data):
        if self._in and data.strip():
            self.terms.add(data.strip())


def stage_terms(root: Path, fixture: Path, tmp_path: Path, monkeypatch) -> set[str]:
    # Seam: stage_file() reads <PROJECT>/buehne.json (or its session folders).
    monkeypatch.syspath_prepend(str(root / "stage"))
    monkeypatch.syspath_prepend(str(root / "gateway"))
    import stage as st
    # The fixture's main markdown is meeting content, not UI chrome: blank it.
    data = json.loads(fixture.read_text(encoding="utf-8"))
    data["main"]["markdown"] = ""
    (tmp_path / "buehne.json").write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(st, "PROJECT", tmp_path)
    monkeypatch.setattr(st, "_last_good", {}, raising=False)
    st.clear_cache()
    parts = st.stage_parts()
    parser = _Headings()
    parser.feed("".join(v for v in parts.values() if isinstance(v, str)))
    parser.feed(st.PARTICIPATE_HTML)
    parser.feed(st.graph_page().decode("utf-8"))
    return parser.terms


def test_operator_console_terms_are_in_the_glossary():
    missing = sorted(t for t in operator_console_terms(ROOT) if t.casefold() not in glossary_words())
    assert not missing, missing


def test_stage_terms_are_in_the_glossary(tmp_path, monkeypatch):
    terms = stage_terms(ROOT, FIXTURE, tmp_path, monkeypatch)
    assert terms, "the stage rendered no headings: fix the seam in stage_terms()"
    missing = sorted(t for t in terms if t.casefold() not in glossary_words())
    assert not missing, missing
