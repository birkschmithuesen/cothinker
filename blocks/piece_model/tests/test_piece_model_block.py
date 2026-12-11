# CoThinker — tests for the piece-model block's registration (issue #86)
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""`piece-model` loads by id and a started production group serves its tools.

python3 -m pytest -q blocks/piece_model/tests/test_piece_model_block.py
"""
from __future__ import annotations

from pathlib import Path

from shared import instance as shared_instance
from shared.block_registry import load_block
from shared.templates import load_template
from surfaces.inscribe_production.session_host import SessionHost

REPO = Path(__file__).resolve().parents[3]


def test_piece_model_loads_by_id():
    assert load_block("piece-model").id == "piece-model"


def test_every_production_block_package_has_make_block():
    template = load_template(REPO / "templates" / "inscribe" / "template.toml", format="production")
    for ref in template.blocks:
        assert load_block(str(ref.config.get("block", ref.id))).api_version


def test_start_group_loads_piece_model_and_serves_its_tools(tmp_path):
    logs: list[str] = []
    host = SessionHost(data_root=tmp_path, instance=shared_instance.load(REPO / "instances" / "example"),
                       tool_url="http://127.0.0.1:9", log=logs.append)
    group = host.start_group("group-a", "link-token", language="en")
    try:
        assert group.runtime.missing_blocks == ()
        names = {spec.name for spec in group.runtime.tools()}
        assert {"read_piece", "piece_status", "scene_card", "add_scene", "set_frame",
                "propose_decision"} <= names
        reply = group.runtime.call_tool("add_scene", {"title": "Opening"})
        assert reply["ok"] is True
        assert group.runtime.call_tool("read_piece", {})["data"]["scenes"]
    finally:
        host.stop_group("group-a")
