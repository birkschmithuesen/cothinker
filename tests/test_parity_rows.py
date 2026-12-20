# tests/test_parity_rows.py
from tools.parity import rows, vocab

DOC = {"facts": {"phone.panel": {"surface": "phone", "type": "enum", "values": ["board", "now"]},
                 "phone.goodbye": {"surface": "phone", "type": "bool"},
                 "wall.groups": {"surface": "wall", "type": "count"},
                 "wall.title": {"surface": "wall", "type": "text"}},
       "rows": [{"id": "M-phone-panel-board", "surface": "phone", "when": {"phone.panel": "board"}},
                {"id": "M-phone-goodbye", "surface": "phone", "when": {"phone.goodbye": True}},
                {"id": "M-phone-old", "surface": "phone", "when": {"phone.panel": "now"}, "retired": "wrong"},
                {"id": "M-wall-groups", "surface": "wall", "when": {"wall.groups": ">=2", "wall.title": "present"}}]}


def test_enum_bool_count_text():
    f = DOC["facts"]
    assert rows.holds(f["phone.panel"], "board", "board") and not rows.holds(f["phone.panel"], "board", "now")
    assert rows.holds(f["phone.goodbye"], True, True) and not rows.holds(f["phone.goodbye"], True, False)
    assert rows.holds(f["wall.groups"], ">=2", 3) and not rows.holds(f["wall.groups"], ">=2", 1)
    assert rows.holds(f["wall.groups"], "==0", 0) and not rows.holds(f["wall.groups"], "==0", 2)
    assert rows.holds(f["wall.title"], "present", "sha8:0123abcd") and rows.holds(f["wall.title"], "absent", "absent")


def test_unexpressible_never_holds():
    f = DOC["facts"]
    assert not rows.holds(f["phone.panel"], "board", vocab.UNEXPRESSIBLE)
    assert not rows.holds(f["wall.groups"], "==0", vocab.UNEXPRESSIBLE)


def test_reached_skips_retired_and_other_surfaces():
    assert rows.reached(DOC, "phone", {"phone.panel": "now", "phone.goodbye": True}) == ["M-phone-goodbye"]
    assert rows.reached(DOC, "wall", {"wall.groups": 2, "wall.title": "sha8:00000000"}) == ["M-wall-groups"]


def test_sha8_is_whitespace_insensitive_and_short():
    assert vocab.sha8(" a  b\n") == vocab.sha8("a b")
    assert vocab.IDENT.match(vocab.sha8("x"))
