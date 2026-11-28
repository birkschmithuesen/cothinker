# tests/test_acceptance_segmentation.py
import pytest
from demo.acceptance import segmentation as seg

REF = ["Wir starten die Testphase im Januar.", "Das Lager zieht im März um.", "Danke euch."]


def test_perfect_lines():
    r = seg.score_clip("\n".join(REF), REF)
    assert r["wer"] == 0 and r["f1"] == 1.0 and r["share_no_sentence_end"] == 0.0


def test_fragmented_lines_lose_precision_not_recall():
    hyp = ["Wir starten die", "Testphase im Januar.", "Das Lager zieht", "im März um.", "Danke euch."]
    r = seg.score_clip("\n".join(REF), hyp)
    assert r["recall"] == 1.0 and r["precision"] == pytest.approx(2 / 4)
    assert r["share_no_sentence_end"] == pytest.approx(2 / 5)


def test_merged_lines_lose_recall():
    hyp = [" ".join(REF)]
    r = seg.score_clip("\n".join(REF), hyp)
    assert r["recall"] == 0.0 and r["boundary_error"] == 1.0


def test_tolerance_absorbs_one_word_shift():
    hyp = ["Wir starten die Testphase im Januar. Das", "Lager zieht im März um.", "Danke euch."]
    assert seg.score_clip("\n".join(REF), hyp)["f1"] == 1.0


def test_tolerance_stops_at_one_word():
    hyp = ["Wir starten die Testphase im Januar. Das Lager", "zieht im März um.", "Danke euch."]
    r = seg.score_clip("\n".join(REF), hyp)
    assert r["recall"] == pytest.approx(1 / 2) and r["precision"] == pytest.approx(1 / 2)


def test_share_no_sentence_end_of_nothing_is_worst_case():
    assert seg.share_no_sentence_end([]) == 1.0
    assert seg.fragmentation([])["share_short"] == 1.0


def test_derive_bounds_rule_and_separation():
    runs = {"eou=1.0": [{"wer": 0.10, "boundary_error": 0.20, "share_no_sentence_end": 0.10, "share_short": 0.05},
                        {"wer": 0.12, "boundary_error": 0.26, "share_no_sentence_end": 0.12, "share_short": 0.05}],
            "eou=0.5": [{"wer": 0.11, "boundary_error": 0.55, "share_no_sentence_end": 0.60, "share_short": 0.30}]}
    b = seg.derive_bounds(runs, chosen="eou=1.0", pre_fix="eou=0.5")
    assert b["boundary_error"] == pytest.approx(0.26 + 0.06)       # max + spread
    assert b["share_short"] == pytest.approx(0.05 + 0.02)          # min margin 0.02
    runs["eou=0.5"] = runs["eou=1.0"]
    with pytest.raises(seg.NotSeparated):
        seg.derive_bounds(runs, chosen="eou=1.0", pre_fix="eou=0.5")
