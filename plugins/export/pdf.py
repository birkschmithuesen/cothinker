# CoThinker — plugins/export/pdf.py: the script as PDF, via headless Chromium
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Renders the plain-text script into a PDF with a headless Chromium
`--print-to-pdf` call, the previous application's `web_pdf.py` mechanism
(subprocess, a module-level lock serialising concurrent prints).

# deviation (issue #85): the previous application printed an existing
# HTML script view (`web.textbuch_html`) with Chromium; the public repo
# has no such view yet (a later, not-yet-built surface task), so this
# wraps the plain Markdown/text script content in a minimal HTML page and
# prints that directly instead -- no CSS polish, a readable page is
# enough.
"""
from __future__ import annotations

import html
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path
from typing import Optional

_CANDIDATES = ("chromium", "chromium-browser", "google-chrome", "chrome", "chrome-headless-shell")
_LOCK = threading.Lock()


class PdfError(Exception):
    pass


def find_chromium() -> Optional[str]:
    for name in _CANDIDATES:
        found = shutil.which(name)
        if found:
            return found
    return None


def _wrap_html(title: str, text: str) -> str:
    return (f"<!doctype html><html><head><meta charset='utf-8'>"
            f"<title>{html.escape(title)}</title></head>"
            f"<body><pre style='white-space:pre-wrap;font-family:sans-serif'>"
            f"{html.escape(text)}</pre></body></html>")


def render_pdf(title: str, text: str, *, timeout_s: float = 30) -> bytes:
    """Raises `PdfError` when no headless Chromium binary is found, or the
    subprocess fails or times out; never raises anything else."""
    binary = find_chromium()
    if binary is None:
        raise PdfError("no headless Chromium binary found (chrome/chromium/chrome-headless-shell)")
    with _LOCK:
        with tempfile.TemporaryDirectory() as tmp:
            html_path, pdf_path = Path(tmp) / "doc.html", Path(tmp) / "doc.pdf"
            html_path.write_text(_wrap_html(title, text), encoding="utf-8")
            try:
                subprocess.run(
                    [binary, "--headless", "--disable-gpu", "--no-sandbox",
                     f"--print-to-pdf={pdf_path}", str(html_path)],
                    check=True, timeout=timeout_s, capture_output=True)
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
                raise PdfError(f"chromium print failed: {e}") from e
            if not pdf_path.exists():
                raise PdfError("chromium reported success but wrote no PDF")
            return pdf_path.read_bytes()
