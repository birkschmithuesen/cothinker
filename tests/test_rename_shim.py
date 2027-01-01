# CoThinker — tests/test_rename_shim.py: instance repositories with the old names still load (ADR 0038)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
import sys

import pytest

from shared.blocks import CoThinkerRenameWarning
from shared.instance import load
from shared.manifest import ManifestError, load_manifest
from shared.templates import TemplateError, load_template


def test_a_folder_with_only_block_toml_loads_with_a_warning_and_both_files_raise(tmp_path):
    folder = tmp_path / "old_one"
    folder.mkdir()
    (folder / "block.toml").write_text(
        '[block]\nname = "old-one"\ntitle = "Old one"\n'
        'description = "Does one thing."\naudience = "developer"\n',
        encoding="utf-8")
    with pytest.warns(CoThinkerRenameWarning):
        assert load_manifest(folder).name == "old-one"
    (folder / "plugin.toml").write_text(
        '[plugin]\nname = "old-one"\ntitle = "Old one"\n'
        'description = "Does one thing."\naudience = "developer"\n',
        encoding="utf-8")
    with pytest.raises(ManifestError, match="both"):
        load_manifest(folder)


_TEMPLATE = '''[template]
name = "t"
api_version = 1
rules = ["grounding", "add-dont-restructure"]

[[blocks]]
id = "timer"

[[phases]]
id = "p"
blocks = ["timer"]
'''


def test_a_template_with_blocks_key_loads_and_warns(tmp_path):
    p = tmp_path / "template.toml"
    p.write_text(_TEMPLATE, encoding="utf-8")
    with pytest.warns(CoThinkerRenameWarning):
        assert [r.id for r in load_template(p).blocks] == ["timer"]


def test_a_template_with_both_keys_raises(tmp_path):
    p = tmp_path / "template.toml"
    p.write_text(_TEMPLATE + '\n[[plugins]]\nid = "timer"\n', encoding="utf-8")
    with pytest.raises(TemplateError, match="both"):
        load_template(p)


def test_an_instance_blocks_table_is_returned_by_plugin_config_with_a_warning(tmp_path):
    (tmp_path / "instance.toml").write_text(
        '[instance]\nname = "t"\ntimezone = "Europe/Berlin"\nlanguages = ["de"]\n'
        'app_format = "a"\nposter_format = "p"\n'
        '[blocks.timer]\ndefault_minutes = 45\n',
        encoding="utf-8")
    with pytest.warns(CoThinkerRenameWarning):
        assert load(tmp_path).plugin_config("timer") == {"default_minutes": 45}


def test_import_of_blocks_module_is_the_plugins_module_and_warns(monkeypatch):
    import plugins.condense
    monkeypatch.delitem(sys.modules, "blocks.condense", raising=False)
    with pytest.warns(CoThinkerRenameWarning, match=r"blocks\.condense is now plugins\.condense"):
        import blocks.condense
    assert blocks.condense is plugins.condense
