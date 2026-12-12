"""D5: the recorded-run comparison and its closed tolerance list, on synthetic rows."""
import copy
import json

import pytest

from tools.parity import reproduce
from tools.parity.__main__ import main

ALL = {"T1", "T2", "T3", "T4", "T5"}


def row(cp="0", **data):
    return {"schema": "x/1", "checkpoint": cp, "cue": "0", "source": "s", "kind": "probe", "t_ms": 0, "data": data}


PAIRS = {
    "T1": (row(url="http://127.0.0.1:5001/x"), row(url="http://127.0.0.1:5002/x")),
    "T2": (row(items=[1, 2, 3]), row(items=[3, 1, 2])),
    "T3": (row(frames=[{"json": {"type": "hello", "clock": 1}}]), row(frames=[{"json": {"type": "hello", "clock": 9}}])),
    "T4": (row(frames=[{"json": {"phase_t0": 10}}]), row(frames=[{"json": {"phase_t0": 99}}])),
    "T5": (row(frames=[{"json": {"device": "a1"}}]), row(frames=[{"json": {"device": "b2"}}])),
}


def same(a, b, tol):
    return reproduce.compare([a], [b], lambda r: r, tol).rows_equal == 1


def test_the_tolerance_list_is_closed():
    assert set(reproduce.TOLERANCES) == ALL
    assert [reproduce.TOLERANCES[t]["label"] for t in sorted(ALL)] == [
        "loopback-port", "list-order", "clock", "phase_t0", "device"]
    assert all(reproduce.TOLERANCES[t]["reason"] and reproduce.TOLERANCES[t]["measured"] for t in ALL)


@pytest.mark.parametrize("tol", sorted(PAIRS))
def test_each_tolerance_is_needed_and_enough(tol):
    a, b = PAIRS[tol]
    assert same(a, b, ALL)
    assert not same(a, b, ALL - {tol})


def test_real_differences_stay_differences():
    assert not same(row(groups=2), row(groups=3), ALL)


def test_mismatch_lines_name_keys_never_values():
    r = reproduce.compare([row(groups=2, hint="secret words")], [row(groups=3, hint="secret words")], lambda r: r, ALL)
    assert r.checkpoints_equal == 0
    assert r.lines == ["0 s probe missing keys=groups", "0 s probe extra keys=groups"]
    assert "secret" not in "".join(r.lines)


def test_rows_count_per_checkpoint_max_side():
    ref = [row("0", a=1), row("0", a=2), row("1", a=1)]
    run = [row("0", a=1), row("1", a=1)]
    r = reproduce.compare(ref, run, lambda r: r, ALL)
    assert (r.checkpoints_equal, r.checkpoints, r.rows_equal, r.rows) == (1, 2, 2, 3)


def test_normaliser_is_loaded_from_an_explicit_dir(tmp_path):
    (tmp_path / "norm_mod.py").write_text("def strip(r):\n    return {k: v for k, v in r.items() if k != 't_ms'}\n")
    fn = reproduce.load_normaliser(f"{tmp_path}:norm_mod.strip")
    assert fn({"t_ms": 1, "a": 2}) == {"a": 2}


def test_cli_output(tmp_path, capsys):
    ref, run = tmp_path / "ref.jsonl", tmp_path / "run.jsonl"
    rows_a = [PAIRS[t][0] for t in sorted(PAIRS)]
    rows_b = [PAIRS[t][1] for t in sorted(PAIRS)]
    ref.write_text("\n".join(json.dumps(r) for r in rows_a) + "\n")
    run.write_text("\n".join(json.dumps(r) for r in rows_b) + "\n")
    (tmp_path / "ident.py").write_text("def same(r):\n    return r\n")
    rc = main(["reproduce", "--reference", str(ref), "--run", str(run),
               "--normaliser", f"{tmp_path}:ident.same", "--tolerances", "T1,T2,T3,T4,T5"])
    assert rc == 0
    assert capsys.readouterr().out.splitlines() == [
        "reproduce: 1/1 checkpoints, 5/5 rows equal",
        "tolerances: T1 loopback-port, T2 list-order, T3 clock, T4 phase_t0, T5 device"]


def test_unknown_tolerance_is_refused(tmp_path, capsys):
    f = tmp_path / "x.jsonl"
    f.write_text(json.dumps(row()) + "\n")
    (tmp_path / "ident.py").write_text("def same(r):\n    return r\n")
    assert main(["reproduce", "--reference", str(f), "--run", str(f), "--normaliser",
                 f"{tmp_path}:ident.same", "--tolerances", "T1,T9"]) == 2
    assert "unknown tolerance: T9" in capsys.readouterr().out
