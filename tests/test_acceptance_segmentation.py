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


# -------------------------------------------- --check / --config CLI (issue #191)

BASELINE_YAML = """
thresholds:
  segmentation.wer: {value: 0.2378, measured_by: "seg-baseline-2026-11-28: x"}
  segmentation.boundary_error: {value: 0.5924, measured_by: "seg-baseline-2026-11-28: x"}
  segmentation.share_short: {value: 0.1091, measured_by: "seg-baseline-2026-11-28: x"}
"""


def _write_baseline(tmp_path):
    p = tmp_path / "baseline.yaml"
    p.write_text(BASELINE_YAML, encoding="utf-8")
    return p


def _write_jsonl(tmp_path, rows):
    import json
    p = tmp_path / "runs.jsonl"
    p.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return p


def test_load_rows_filters_by_config(tmp_path):
    p = _write_jsonl(tmp_path, [
        {"config": "eou=0.5", "wer": 0.1, "boundary_error": 0.6, "share_short": 0.06},
        {"config": "eou=1.0", "wer": 0.2, "boundary_error": 0.5, "share_short": 0.08},
    ])
    rows = seg.load_rows(p, "eou=0.5")
    assert len(rows) == 1 and rows[0]["wer"] == 0.1


def test_baseline_bound_reads_segmentation_threshold(tmp_path):
    p = _write_baseline(tmp_path)
    import yaml
    data = yaml.safe_load(p.read_text(encoding="utf-8"))
    assert seg.baseline_bound(data, "wer") == pytest.approx(0.2378)
    assert seg.baseline_bound(data, "no_such_metric") is None


def test_check_rows_fails_when_a_metric_exceeds_its_bound():
    bounds = {"wer": 0.2378, "boundary_error": 0.5924, "share_short": 0.1091}
    rows = [{"config": "eou=0.5", "wer": 0.1989, "boundary_error": 0.6111, "share_short": 0.064}]
    checks = seg.check_rows(rows, "eou=0.5", bounds)
    by_id = {c.id: c for c in checks}
    assert by_id["segmentation.eou=0.5.wer"].status == "PASS"
    assert by_id["segmentation.eou=0.5.boundary_error"].status == "FAIL"
    assert by_id["segmentation.eou=0.5.share_short"].status == "PASS"


def test_check_rows_passes_when_every_metric_stays_within_bound():
    bounds = {"wer": 0.2378, "boundary_error": 0.5924, "share_short": 0.1091}
    rows = [{"config": "eou=1.0", "wer": 0.217, "boundary_error": 0.5695, "share_short": 0.0879}]
    checks = seg.check_rows(rows, "eou=1.0", bounds)
    assert all(c.status == "PASS" for c in checks)


def test_main_red_on_eou_0_5(tmp_path, capsys):
    baseline = _write_baseline(tmp_path)
    jsonl = _write_jsonl(tmp_path, [
        {"config": "eou=0.5", "wer": 0.1989, "boundary_error": 0.6111, "share_short": 0.064},
    ])
    rc = seg.main(["--check", str(jsonl), "--config", "eou=0.5", "--baseline", str(baseline)])
    out = capsys.readouterr().out
    assert rc == 1
    assert "FAIL segmentation.eou=0.5.boundary_error:" in out
    assert "PASS segmentation.eou=0.5.wer:" in out


def test_main_green_on_chosen_eou(tmp_path, capsys):
    baseline = _write_baseline(tmp_path)
    jsonl = _write_jsonl(tmp_path, [
        {"config": "eou=1.0", "wer": 0.217, "boundary_error": 0.5695, "share_short": 0.0879},
    ])
    rc = seg.main(["--check", str(jsonl), "--config", "eou=1.0", "--baseline", str(baseline)])
    out = capsys.readouterr().out
    assert rc == 0
    assert "PASS segmentation.eou=1.0.boundary_error:" in out


def test_main_fails_clean_on_unknown_config(tmp_path, capsys):
    baseline = _write_baseline(tmp_path)
    jsonl = _write_jsonl(tmp_path, [{"config": "eou=1.0", "wer": 0.1}])
    rc = seg.main(["--check", str(jsonl), "--config", "eou=9.9", "--baseline", str(baseline)])
    assert rc == 1
    assert "no rows" in capsys.readouterr().out
