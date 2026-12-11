import tomllib
from pathlib import Path

from surfaces.feedback_recorder.build_states import OUT, render_state

HERE = Path(__file__).resolve().parents[1]


def test_committed_state_page_is_current_and_opens_from_file():
    text = OUT.read_text(encoding="utf-8")
    assert text == render_state()
    assert "Table 01 · Seat 1" in text
    for rel in ("../../tokens.css", "../feedback.css", "../feedback.js"):
        assert (OUT.parent / rel).is_file(), rel


def test_states_toml_lists_the_one_state():
    data = tomllib.loads((HERE / "states.toml").read_text(encoding="utf-8"))
    assert data["states"] == ["feedback"]
    assert (HERE.parents[1] / data["state"][0]["url"]).is_file()
