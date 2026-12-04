"""Tests for tools/ci/junit_annotations.py (junit.xml -> ::error annotations)."""
import importlib.util
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "tools" / "ci" / "junit_annotations.py"


def _load():
    spec = importlib.util.spec_from_file_location("junit_annotations", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _xml(cases: str) -> str:
    return f'<?xml version="1.0"?><testsuites><testsuite name="pytest">{cases}</testsuite></testsuites>'


def _run(tmp_path, cases: str):
    p = tmp_path / "junit.xml"
    p.write_text(_xml(cases), encoding="utf-8")
    return _load().annotations(str(p))


def test_failure_becomes_error_annotation(tmp_path):
    out = _run(
        tmp_path,
        '<testcase classname="tests.test_a" name="test_x" file="tests/test_a.py" line="12">'
        '<failure message="assert 1 == 2">trace</failure></testcase>',
    )
    assert out == [
        "::error file=tests/test_a.py,line=12,title=tests/test_a.py%3A%3Atest_x::assert 1 == 2"
    ]


def test_error_is_reported_and_file_derived_from_classname(tmp_path):
    out = _run(
        tmp_path,
        '<testcase classname="tests.sub.test_b.TestK" name="test_y">'
        '<error message="boom"/></testcase>',
    )
    assert len(out) == 1
    assert out[0].startswith("::error file=tests/sub/test_b.py,line=1,title=")
    assert out[0].endswith("::boom")


def test_passed_and_skipped_ignored(tmp_path):
    out = _run(
        tmp_path,
        '<testcase classname="t.a" name="ok"/>'
        '<testcase classname="t.a" name="sk"><skipped message="s"/></testcase>',
    )
    assert out == []


def test_cap_at_30_with_warning(tmp_path):
    cases = "".join(
        f'<testcase classname="t.a" name="t{i}"><failure message="m"/></testcase>'
        for i in range(35)
    )
    out = _run(tmp_path, cases)
    assert len(out) == 31
    assert sum(l.startswith("::error") for l in out) == 30
    assert out[-1] == "::warning::5 more failures not shown"


def _many(n):
    return "".join(
        f'<testcase classname="t.a" name="t{i}"><failure message="m"/></testcase>'
        for i in range(n)
    )


def test_exactly_30_failures_no_warning(tmp_path):
    out = _run(tmp_path, _many(30))
    assert len(out) == 30
    assert all(l.startswith("::error") for l in out)


def test_31_failures_warn_about_one_hidden(tmp_path):
    out = _run(tmp_path, _many(31))
    assert sum(l.startswith("::error") for l in out) == 30
    assert out[-1] == "::warning::1 more failures not shown"


def test_prefix_applies_to_file_not_title(tmp_path):
    p = tmp_path / "junit.xml"
    p.write_text(_xml(
        '<testcase classname="fundusapps.common.tests.test_turnid" name="test_x">'
        '<failure message="m"/></testcase>'), encoding="utf-8")
    out = _load().annotations(str(p), "stt/")
    assert out == [
        "::error file=stt/fundusapps/common/tests/test_turnid.py,line=1,"
        "title=fundusapps/common/tests/test_turnid.py%3A%3Atest_x::m"
    ]


def test_prefix_cli_argument(tmp_path):
    p = tmp_path / "junit.xml"
    p.write_text(_xml(
        '<testcase classname="a.test_b" name="t"><failure message="m"/></testcase>'),
        encoding="utf-8")
    r = subprocess.run([sys.executable, str(SCRIPT), "--prefix", "stt/", str(p)],
                       capture_output=True, text=True)
    assert r.stdout.startswith("::error file=stt/a/test_b.py,")


def test_message_truncated_to_300(tmp_path):
    out = _run(
        tmp_path,
        f'<testcase classname="t.a" name="t"><failure message="{"x" * 500}"/></testcase>',
    )
    assert out[0].split("::", 2)[2] == "x" * 300


def test_escaping(tmp_path):
    out = _run(
        tmp_path,
        '<testcase classname="t.a" name="n,1" file="a:b,c.py">'
        '<failure message="100% bad&#10;line2&#13;"/></testcase>',
    )
    line = out[0]
    assert "file=a%3Ab%2Cc.py" in line
    assert "n%2C1" in line
    assert line.endswith("::100%25 bad%0Aline2%0D")


def test_missing_file_warns_and_exits_zero(tmp_path):
    r = subprocess.run(
        [sys.executable, str(SCRIPT), str(tmp_path / "nope.xml")],
        capture_output=True, text=True,
    )
    assert r.returncode == 0
    assert r.stdout.startswith("::warning::")


def test_unparseable_file_warns_and_exits_zero(tmp_path):
    p = tmp_path / "junit.xml"
    p.write_text("<not xml", encoding="utf-8")
    r = subprocess.run(
        [sys.executable, str(SCRIPT), str(p)], capture_output=True, text=True
    )
    assert r.returncode == 0
    assert r.stdout.startswith("::warning::")
