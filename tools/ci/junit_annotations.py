#!/usr/bin/env python3
"""Print failed/errored junit.xml test cases as GitHub ``::error`` annotations.

Usage: junit_annotations.py [--prefix <dir>/] <junit.xml>

--prefix is prepended to the ``file=`` property only (for pytest runs started in
a subdirectory, whose junit paths are relative to it); the title stays the node id.

CI job logs are not always downloadable; annotations are readable through the
check-runs API. Stdlib only. Never fails the step: a missing or unparseable
file only yields a ``::warning::`` line and exit code 0.
"""
import sys
import xml.etree.ElementTree as ET

MAX_ANNOTATIONS = 30
MAX_MESSAGE = 300


def _esc_data(s: str) -> str:
    return s.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def _esc_prop(s: str) -> str:
    return _esc_data(s).replace(":", "%3A").replace(",", "%2C")


def _split_classname(classname: str):
    """Return (file path, remaining class parts) from a dotted classname.

    Class segments start upper-case; everything before is the module path.
    """
    parts = [p for p in classname.split(".") if p]
    idx = len(parts)
    while idx > 1 and parts[idx - 1][:1].isupper():
        idx -= 1
    module, classes = parts[:idx], parts[idx:]
    return ("/".join(module) + ".py" if module else ""), classes


def _annotation(case: ET.Element, problem: ET.Element, prefix: str = "") -> str:
    name = case.get("name", "")
    path = case.get("file") or ""
    classes = []
    if not path:
        path, classes = _split_classname(case.get("classname", ""))
    nodeid = "::".join([p for p in [path, *classes, name] if p])
    msg = problem.get("message") or (problem.text or "").strip().split("\n", 1)[0]
    msg = msg[:MAX_MESSAGE]
    props = []
    if path:
        props.append(f"file={_esc_prop(prefix + path)}")
        props.append(f"line={_esc_prop(case.get('line') or '1')}")
    props.append(f"title={_esc_prop(nodeid)}")
    return f"::error {','.join(props)}::{_esc_data(msg)}"


def annotations(path: str, prefix: str = "") -> list:
    root = ET.parse(path).getroot()
    found = []
    for case in root.iter("testcase"):
        problem = case.find("failure")
        if problem is None:
            problem = case.find("error")
        if problem is not None:
            found.append((case, problem))
    lines = [_annotation(c, p, prefix) for c, p in found[:MAX_ANNOTATIONS]]
    if len(found) > MAX_ANNOTATIONS:
        lines.append(f"::warning::{len(found) - MAX_ANNOTATIONS} more failures not shown")
    return lines


def main(argv) -> int:
    args = list(argv[1:])
    prefix = ""
    if len(args) == 3 and args[0] == "--prefix":
        prefix, args = args[1], args[2:]
    if len(args) != 1:
        print("::warning::junit_annotations: usage: junit_annotations.py [--prefix <dir>/] <junit.xml>")
        return 0
    try:
        lines = annotations(args[0], prefix)
    except (OSError, ET.ParseError) as exc:
        print(f"::warning::junit_annotations: cannot read {_esc_data(args[0])}: {_esc_data(str(exc))}")
        return 0
    for line in lines:
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
