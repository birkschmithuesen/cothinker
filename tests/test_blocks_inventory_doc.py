# CoThinker — docs/architecture/blocks-inventory.md: prose stays true
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python3 -m pytest -q tests/test_blocks_inventory_doc.py

`inventory_check.py` only checks the fenced file mapping. This guards the
hand-written parts of the document: one row per block, and the quoted
expected output of the check command.
"""
from __future__ import annotations

import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DOC = REPO / "docs" / "architecture" / "blocks-inventory.md"
SCRIPT = REPO / "docs" / "architecture" / "inventory_check.py"


def _blocks_table_names():
    text = DOC.read_text(encoding="utf-8")
    section = text.split("\n## Blocks\n", 1)[1].split("\n## ", 1)[0]
    names = []
    for line in section.splitlines():
        if line.startswith("|") and not line.startswith("| Block") \
                and not line.startswith("|---"):
            names.append(line.split("|")[1].strip())
    return names


def test_blocks_table_has_one_row_per_block():
    names = _blocks_table_names()
    assert names, "Blocks table not found"
    dupes = [n for n, c in Counter(names).items() if c > 1]
    assert not dupes, f"block listed more than once: {dupes}"


def test_quoted_check_output_is_the_real_output():
    real = subprocess.run([sys.executable, str(SCRIPT)], cwd=REPO,
                          capture_output=True, text=True).stdout.strip()
    text = DOC.read_text(encoding="utf-8")
    m = re.search(r"Expected output[^\n]*\n\n```\n(.*?)\n```", text, re.S)
    assert m, "expected-output example not found"
    # The counts change whenever a module is added; the doc quotes `<N>`
    # for them, so compare the real output with its two counts masked.
    masked = re.sub(r"(\d+) source files, \1 mapped",
                    "<N> source files, <N> mapped", real)
    assert masked != real, "source and mapped counts differ"
    assert m.group(1).strip() == masked
