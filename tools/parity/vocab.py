# tools/parity/vocab.py
"""Shared vocabulary helpers: the unexpressible marker and text hashing (text never leaves an extractor)."""
from __future__ import annotations

import hashlib
import re

UNEXPRESSIBLE = "<unexpressible>"
IDENT = re.compile(r"^(sha8:[0-9a-f]{8}|[a-z][a-z0-9_.:-]{0,40})$")


def sha8(text: str) -> str:
    norm = " ".join(str(text).split())
    return "sha8:" + hashlib.sha256(norm.encode("utf-8")).hexdigest()[:8]
