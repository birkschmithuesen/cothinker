"""The sandbox rules of the screens surface (issue #314), level 1.

Agent HTML is untrusted. Two walls (surfaces/screens/sandbox.py): the
iframe's `sandbox` attribute and the content route's CSP header. Both are
pinned here, and the NAMED mutation test shows the pin works: adding
`allow-same-origin` to the iframe sandbox turns
`test_iframe_sandbox_has_no_allow_same_origin` red.

    python3 -m pytest -q surfaces/screens/tests/test_screens_sandbox.py
"""
from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path

from surfaces.screens.sandbox import CONTENT_HEADERS, CSP, IFRAME_SANDBOX

SURFACE_DIR = Path(__file__).resolve().parents[1]
FORBIDDEN_TOKEN = "allow-same-origin"


class _Frames(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.frames: list[dict] = []

    def handle_starttag(self, tag, attrs):
        if tag in ("iframe", "frame", "embed", "object"):
            self.frames.append({"tag": tag, **{k: v or "" for k, v in attrs}})


def sandbox_violations(html: str) -> list[str]:
    """Everything wrong with the page's frames: there must be exactly one
    iframe, its sandbox exactly `allow-scripts`, no `allow-same-origin`, no
    inline `srcdoc`, no other embedding element."""
    parser = _Frames()
    parser.feed(html)
    problems = []
    iframes = [f for f in parser.frames if f["tag"] == "iframe"]
    if len(iframes) != 1:
        problems.append(f"expected one iframe, found {len(iframes)}")
    if len(parser.frames) != len(iframes):
        problems.append("embedding element other than iframe")
    for frame in iframes:
        tokens = frame.get("sandbox", "").split()
        if "sandbox" not in frame:
            problems.append("iframe without sandbox attribute")
        if FORBIDDEN_TOKEN in tokens:
            problems.append(f"iframe sandbox has {FORBIDDEN_TOKEN}")
        if tokens != IFRAME_SANDBOX.split():
            problems.append(f"iframe sandbox is {tokens}, not {IFRAME_SANDBOX.split()}")
        if "srcdoc" in frame:
            problems.append("iframe srcdoc (content would skip the CSP route)")
    return problems


def _index() -> str:
    return (SURFACE_DIR / "index.html").read_text(encoding="utf-8")


def test_iframe_sandbox_has_no_allow_same_origin():
    """THE named mutation target: add `allow-same-origin` to the iframe in
    index.html and this test fails."""
    problems = sandbox_violations(_index())
    assert problems == [], problems


def test_the_pinned_sandbox_value_is_exactly_allow_scripts():
    assert IFRAME_SANDBOX == "allow-scripts"


def test_named_mutation_adding_allow_same_origin_turns_the_check_red():
    mutated = _index().replace('sandbox="allow-scripts"',
                               'sandbox="allow-scripts allow-same-origin"')
    assert mutated != _index()
    problems = sandbox_violations(mutated)
    assert any(FORBIDDEN_TOKEN in p for p in problems), problems


def test_other_mutations_are_caught_too():
    base = _index()
    for mutated in (base.replace(' sandbox="allow-scripts"', ""),
                    base.replace('sandbox="allow-scripts"', 'sandbox=""'),
                    base.replace('sandbox="allow-scripts"',
                                 'sandbox="allow-scripts allow-forms"'),
                    base.replace("<main", '<iframe srcdoc="x" sandbox="allow-scripts"></iframe><main')):
        assert mutated != base
        assert sandbox_violations(mutated)


def test_the_page_script_never_touches_the_sandbox_or_writes_html():
    js = (SURFACE_DIR / "app.js").read_text(encoding="utf-8")
    for needle in (FORBIDDEN_TOKEN, "sandbox", "srcdoc", "innerHTML", "outerHTML",
                   "document.write", "insertAdjacentHTML", "eval(", "new Function"):
        assert needle not in re.sub(r"//.*", "", js), needle


def test_the_content_headers_carry_a_csp_without_network_access():
    assert CONTENT_HEADERS["Content-Security-Policy"] == CSP
    directives = {d.split()[0]: d.split()[1:] for d in CSP.split("; ")}
    assert directives["default-src"] == ["'none'"]
    assert directives["connect-src"] == ["'none'"]
    assert directives["frame-src"] == ["'none'"]
    assert directives["form-action"] == ["'none'"]
    assert directives["base-uri"] == ["'none'"]
    assert directives["sandbox"] == ["allow-scripts"]
    # No source in the policy may name a host or a scheme that reaches out.
    assert not re.search(r"https?:|\*|ws:|wss:", CSP)
    assert FORBIDDEN_TOKEN not in CSP
    assert CONTENT_HEADERS["X-Content-Type-Options"] == "nosniff"
