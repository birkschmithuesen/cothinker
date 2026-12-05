"""The call lane's `screen:<name>` fenced-block marker (issue #314), the
sibling of the `BILD:` line (`gateway/stage_image.py`)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "gateway"))

import screen_marker  # noqa: E402

HTML = "<!doctype html><h1>Hi</h1>"


def fence(info, body=HTML):
    return f"```{info}\n{body}\n```"


def test_extracts_one_block_and_strips_it_from_the_text():
    text = f"Here it is.\n{fence('screen:wall-left')}\nDone."
    rest, blocks = screen_marker.extract_blocks(text)
    assert blocks == [("wall-left", HTML)]
    assert "```" not in rest and "Here it is." in rest and "Done." in rest


def test_all_is_a_target():
    _, blocks = screen_marker.extract_blocks(fence("screen:all"))
    assert blocks == [("all", HTML)]


def test_two_screens_two_blocks_in_order():
    text = fence("screen:wall-left", "<p>a</p>") + "\n" + fence("screen:floor", "<p>b</p>")
    _, blocks = screen_marker.extract_blocks(text)
    assert blocks == [("wall-left", "<p>a</p>"), ("floor", "<p>b</p>")]


def test_last_block_for_a_name_wins():
    text = fence("screen:floor", "<p>a</p>") + "\n" + fence("screen:floor", "<p>b</p>")
    _, blocks = screen_marker.extract_blocks(text)
    assert blocks == [("floor", "<p>b</p>")]


def test_plain_html_fence_is_not_a_screen():
    text = fence("html")
    rest, blocks = screen_marker.extract_blocks(text)
    assert blocks == [] and rest == text


def test_bad_names_are_not_extracted():
    for info in ("screen:../etc", "screen:Wall Left", "screen:", "screen:a/b"):
        _, blocks = screen_marker.extract_blocks(fence(info))
        assert blocks == [], info


def test_longer_fence_may_contain_backticks():
    body = "<pre>```</pre>"
    text = f"````screen:floor\n{body}\n````"
    _, blocks = screen_marker.extract_blocks(text)
    assert blocks == [("floor", body)]
