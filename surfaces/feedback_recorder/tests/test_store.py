import json
import threading

from surfaces.feedback_recorder.store import FeedbackStore


def test_one_file_and_one_index_line_per_upload(tmp_path):
    row = FeedbackStore(tmp_path).save("01", "2", "audio/webm;codecs=opus", b"abc", 1_700_000_000_123)
    assert row["file"] == "feedback/tisch-01/platz-2-20231114-221320-123.webm"
    assert (tmp_path / row["file"]).read_bytes() == b"abc"
    lines = (tmp_path / "feedback" / "index.jsonl").read_text().splitlines()
    assert [json.loads(x)["seat"] for x in lines] == [2]


def test_parallel_uploads_never_share_a_name(tmp_path):
    store = FeedbackStore(tmp_path)
    rows = []
    ts = [threading.Thread(target=lambda: rows.append(store.save("01", "1", "audio/mp4", b"x", 5))) for _ in range(8)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert len({r["file"] for r in rows}) == 8
    assert len((tmp_path / "feedback" / "index.jsonl").read_text().splitlines()) == 8


def test_unknown_type_falls_back_to_webm(tmp_path):
    assert FeedbackStore(tmp_path).save("01", "1", "", b"x", 5)["file"].endswith(".webm")
