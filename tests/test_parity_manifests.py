# tests/test_parity_manifests.py
"""ADR 0035 rules 1-2: the matrix rows are the declared states of the surface manifests."""
import tomllib

from tools.parity import matrix

# matrix view -> port surface directory (the `port` key of the matrix head before the move)
PORT = {"phone": "inscribe_workshop", "tdesk": "inscribe_workshop", "odesk": "inscribe_workshop",
        "wall": "external_display", "floor": "external_display", "room": "external_display",
        "results": "guest_view", "feedback": "feedback_recorder",
        "group": "inscribe_production", "monitor": "inscribe_production", "ticker": "inscribe_production",
        "station": "quote_wall", "qwall": "quote_wall", "curation": "quote_wall"}


def test_head_lists_one_manifest_per_port_surface():
    names = [p.parent.name for p in matrix.manifest_paths()]
    assert names == ["inscribe_workshop", "external_display", "guest_view", "feedback_recorder",
                     "inscribe_production", "quote_wall"]


def test_every_view_lives_in_its_port_surface_manifest():
    seen = []
    for path in matrix.manifest_paths():
        man = tomllib.loads(path.read_text(encoding="utf-8"))
        assert man["schema"] == matrix.MANIFEST_SCHEMA and man["name"] == path.parent.name
        for view in man["views"]:
            assert PORT[view] == path.parent.name
            seen.append(view)
    assert seen == list(matrix.SURFACES)


def test_no_separate_matrix_files_remain():
    assert not (matrix.DOCS / "matrix").exists()


def test_loaded_matrix_is_unchanged_in_size():
    doc = matrix.load()
    assert (len(doc["rows"]), len(doc["facts"]), len(doc["events"]), len(doc["surfaces"])) == (223, 121, 39, 14)
