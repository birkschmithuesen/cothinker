# CoThinker — Meet Dev template: component test (ADR 0022 level 1)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The template loads in the ADR 0009 format, every block it lists has a
package, and the session host can select it by name. The guard that no
listed block may act unasked is `tests/test_meet_dev_template.py`.

    python3 -m pytest -q templates/meet-dev/tests
"""
from __future__ import annotations

from gateway import block_host_wiring as bhw
from shared.block_registry import load_block
from shared.templates import load_template

TEMPLATE = bhw.template_path_for("meet-dev")


def test_the_template_loads_and_is_named_meet_dev():
    assert load_template(TEMPLATE).name == "meet-dev"


def test_every_listed_block_has_a_package():
    for block in load_template(TEMPLATE).blocks:
        assert load_block(block.id) is not None, block.id
