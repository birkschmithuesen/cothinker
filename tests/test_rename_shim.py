# CoThinker — tests/test_rename_shim.py: instance repositories with the old names still load (ADR 0038)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
import os
import subprocess
import sys
import warnings
from pathlib import Path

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


_ROOT = Path(__file__).resolve().parents[1]


def _run_clean(code: str, *args: str, cwd=_ROOT, warn_flags=()):
    """Run `code` in a fresh interpreter with no -W flag and no PYTHONWARNINGS."""
    env = {k: v for k, v in os.environ.items() if k != "PYTHONWARNINGS"}
    return subprocess.run([sys.executable, *warn_flags, "-c", code, *args], cwd=cwd, env=env,
                          capture_output=True, text=True, timeout=120)


def test_the_alias_import_leaves_the_real_module_spec_alone():
    code = (
        "import blocks.topics, plugins.topics, importlib.util, importlib.resources as r\n"
        "s = plugins.topics.__spec__\n"
        "assert blocks.topics is plugins.topics\n"
        "assert s.name == 'plugins.topics', s.name\n"
        "assert s.parent == 'plugins.topics', s.parent\n"
        "assert s.submodule_search_locations is not None\n"
        "assert importlib.util.find_spec('plugins.topics') is not None\n"
        "assert r.files(plugins.topics).joinpath('title.py').is_file()\n")
    res = _run_clean(code, warn_flags=("-W", "ignore"))
    assert res.returncode == 0, res.stderr


def test_the_rename_warning_is_visible_with_default_filters_for_an_old_import():
    res = _run_clean("import blocks.condense")
    assert "blocks.condense is now plugins.condense" in res.stderr


def test_the_rename_warning_is_visible_with_default_filters_for_an_old_instance_table(tmp_path):
    (tmp_path / "instance.toml").write_text(
        '[instance]\nname = "t"\ntimezone = "Europe/Berlin"\nlanguages = ["de"]\n'
        'app_format = "a"\nposter_format = "p"\n[blocks.timer]\ndefault_minutes = 45\n',
        encoding="utf-8")
    # Run the call from a non-__main__ module: the stock filters show a
    # DeprecationWarning only when it is attributed to __main__.
    res = _run_clean("import sys, types\nm = types.ModuleType('app')\n"
                     "exec('from shared.instance import load\\n"
                     "load(%r).plugin_config(\\'timer\\')' % sys.argv[1], m.__dict__)", str(tmp_path))
    assert "[blocks.timer] is now [plugins.timer]" in res.stderr


def test_an_explicit_warning_option_is_not_overridden():
    res = _run_clean("import blocks.condense", warn_flags=("-W", "ignore"))
    assert "is now" not in res.stderr


def test_the_rename_warning_stays_an_error_in_this_test_run():
    with pytest.raises(CoThinkerRenameWarning):
        warnings.warn("x", CoThinkerRenameWarning)
