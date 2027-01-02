# CoThinker — tests/test_rename_aliases.py: old names keep working and warn (ADR 0038)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
import tomllib
from pathlib import Path

import pytest

import shared.blocks
import shared.kernel
from shared.blocks import CoThinkerRenameWarning, _NEW


@pytest.mark.parametrize("old,new", sorted(_NEW.items()))
def test_old_kernel_names_are_the_same_objects_and_warn(old, new):
    with pytest.warns(CoThinkerRenameWarning,
                      match=rf"shared\.blocks\.{old} is now shared\.kernel\.{new}"):
        obj = getattr(shared.blocks, old)
    assert obj is getattr(shared.kernel, new)


def test_from_import_of_an_old_name_warns():
    with pytest.warns(CoThinkerRenameWarning):
        from shared.blocks import BlockHost
    assert BlockHost is shared.kernel.Kernel


def test_rename_warning_is_a_deprecation_warning():
    assert issubclass(CoThinkerRenameWarning, DeprecationWarning)


def test_unknown_old_name_raises_attribute_error():
    with pytest.raises(AttributeError):
        shared.blocks.NoSuchThing


def test_block_registry_reexports_with_a_warning():
    from shared import block_registry, plugin_registry
    with pytest.warns(CoThinkerRenameWarning):
        old = block_registry.load_block
    assert old is plugin_registry.load_plugin


def test_make_plugin_is_preferred_and_needs_no_warning(monkeypatch):
    import sys
    import types
    import warnings
    from shared import plugin_registry as reg

    class P:
        id = "fake-new"

    name = f"{reg.PACKAGE}.fake_new"
    monkeypatch.setitem(sys.modules, name, types.SimpleNamespace(make_plugin=P, make_block=P))
    with warnings.catch_warnings():
        warnings.simplefilter("error", CoThinkerRenameWarning)
        assert reg.load_plugin("fake-new").id == "fake-new"


def test_make_block_still_works_with_a_warning(monkeypatch):
    import sys
    import types
    from shared import plugin_registry as reg

    class P:
        id = "fake-old"

    name = f"{reg.PACKAGE}.fake_old"
    monkeypatch.setitem(sys.modules, name, types.SimpleNamespace(make_block=P))
    with pytest.warns(CoThinkerRenameWarning, match="make_block"):
        assert reg.load_plugin("fake-old").id == "fake-old"


def test_repository_templates_use_the_plugins_key():
    root = Path(__file__).resolve().parents[1]
    for path in sorted((root / "templates").glob("*/template.toml")):
        assert "blocks" not in tomllib.loads(path.read_text(encoding="utf-8")), path


_INSTANCE = (
    '[instance]\nname = "t"\ntimezone = "Europe/Berlin"\nlanguages = ["de"]\n'
    'app_format = "a"\nposter_format = "p"\n')


def test_block_config_alias_warns(tmp_path):
    from shared.instance import load
    (tmp_path / "instance.toml").write_text(
        _INSTANCE + '[plugins.timer]\ndefault_minutes = 45\n', encoding="utf-8")
    cfg = load(tmp_path)
    with pytest.warns(CoThinkerRenameWarning, match="block_config"):
        assert cfg.block_config("timer") == {"default_minutes": 45}


def test_instance_with_both_tables_is_invalid(tmp_path):
    from shared.instance import validate
    (tmp_path / "instance.toml").write_text(
        _INSTANCE + '[plugins.timer]\na = 1\n[blocks.timer]\na = 2\n', encoding="utf-8")
    assert "[plugins] and [blocks] both present; use [plugins]" in validate(tmp_path)


def test_merged_block_config_alias_warns():
    import shared.templates
    with pytest.warns(CoThinkerRenameWarning, match="merged_block_config"):
        old = shared.templates.merged_block_config
    assert old is shared.templates.merged_plugin_config


def test_repository_instances_use_the_plugins_table():
    root = Path(__file__).resolve().parents[1]
    for path in sorted((root / "instances").glob("*/instance.toml")):
        assert "blocks" not in tomllib.loads(path.read_text(encoding="utf-8")), path


def test_no_block_toml_left_in_plugins():
    root = Path(__file__).resolve().parents[1]
    assert not list(root.glob("plugins/*/block.toml"))


def test_segmenter_old_names_warn_and_are_the_new_classes():
    import gateway.segmenter as seg
    from shared.blocks import CoThinkerRenameWarning
    with pytest.warns(CoThinkerRenameWarning):
        old_block = seg.Block
    with pytest.warns(CoThinkerRenameWarning):
        old_builder = seg.BlockBuilder
    assert old_block is seg.Segment
    assert old_builder is seg.SegmentBuilder
    with pytest.raises(AttributeError):
        seg.Nope


def test_a_wrong_id_names_the_factory_that_was_used(monkeypatch):
    import sys
    import types
    from shared import plugin_registry as reg
    from shared.kernel import PluginError

    class P:
        id = "other"

    name = f"{reg.PACKAGE}.wrong_one"
    monkeypatch.setitem(sys.modules, name, types.SimpleNamespace(make_plugin=P))
    with pytest.raises(PluginError, match=r"wrong_one\.make_plugin\(\) returned plugin 'other'"):
        reg.load_plugin("wrong-one")
    monkeypatch.setitem(sys.modules, name, types.SimpleNamespace(make_block=P))
    with pytest.warns(CoThinkerRenameWarning):
        with pytest.raises(PluginError, match=r"wrong_one\.make_block\(\) returned plugin 'other'"):
            reg.load_plugin("wrong-one")
