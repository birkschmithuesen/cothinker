# tests/test_parity_report.py
import json

import pytest

from tools.parity import report

DOC = {"facts": {"phone.panel": {"surface": "phone", "type": "enum", "values": ["board", "now"]}},
       "events": {}, "rows": [{"id": "M-phone-panel-board"}]}


def row(original, port, cls="fact-differs", accepted=None):
    return {"key": "s/a/phone/seat1/%s/phone.panel" % cls, "class": cls, "scenario": "s", "step": "a",
            "surface": "phone", "variant": "seat1", "what": "phone.panel", "original": original, "port": port,
            "accepted": accepted}


def test_vocabulary_values_are_safe():
    report.assert_public_safe([row("board", "now"), row(["M-phone-panel-board"], [], cls="row-differs"),
                               row(3, 5, cls="event-extra"), row(True, False, cls="settle-failed"),
                               row(None, 0.0123, cls="pixel-info"), row("sha8:0123abcd", "absent")], DOC)


@pytest.mark.parametrize("bad", ["The lantern speaks", "Hello world", "/some/path.png", "a" * 60])
def test_free_text_is_refused(bad):
    with pytest.raises(report.UnsafeReport):
        report.assert_public_safe([row("board", bad)], DOC)


def test_write_report(tmp_path):
    summary = report.write(tmp_path, [row("board", "now"), row("board", "now", accepted="#383"),
                                      row(None, 0.01, cls="pixel-info")], set(), DOC)
    assert summary == "diff: 3 rows, 1 accepted, 1 unaccepted, 1 info"
    data = json.loads((tmp_path / "report.json").read_text())
    assert data["schema"] == "parity-report/1" and len(data["rows"]) == 3
    md = (tmp_path / "report.md").read_text()
    assert "## s" in md and "| a | phone | seat1 | fact-differs | `phone.panel` | `board` | `now` |" in md
