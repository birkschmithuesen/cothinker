"""ADR 0035 / glossary check (a): every block folder has a plugin.toml with
name, title, one-sentence description and audience; name matches the folder."""
from pathlib import Path

import pytest

from shared.manifest import ManifestError, load_manifest, manifest_errors

ROOT = Path(__file__).resolve().parents[1]


def test_every_block_folder_has_a_valid_manifest():
    assert manifest_errors(ROOT) == []


def _write(tmp_path, body):
    d = tmp_path / "plugins" / "my_block"
    d.mkdir(parents=True)
    (d / "__init__.py").write_text("", encoding="utf-8")
    (d / "plugin.toml").write_text(body, encoding="utf-8")
    return d


def test_name_must_match_the_folder(tmp_path):
    d = _write(tmp_path, '[plugin]\nname = "other"\ntitle = "X"\n'
                         'description = "Does one thing."\naudience = "developer"\n')
    with pytest.raises(ManifestError, match="does not match folder"):
        load_manifest(d)


@pytest.mark.parametrize("desc", ["", "No full stop", "One. Two.", "x" * 199 + "."])
def test_description_is_one_short_sentence(tmp_path, desc):
    d = _write(tmp_path, f'[plugin]\nname = "my-block"\ntitle = "X"\n'
                         f'description = "{desc}"\naudience = "developer"\n')
    with pytest.raises(ManifestError, match="description"):
        load_manifest(d)


def _body(**overrides):
    fields = {"name": "my-block", "title": "X",
              "description": "Does one thing.", "audience": "developer"}
    fields.update(overrides)
    lines = [f'{k} = "{v}"' for k, v in fields.items() if v is not None]
    return "[plugin]\n" + "\n".join(lines) + "\n"


@pytest.mark.parametrize("key", ["name", "title", "audience"])
@pytest.mark.parametrize("value", ["", None, "   "],
                         ids=["empty", "absent", "blank"])
def test_empty_or_missing_field_is_rejected(tmp_path, key, value):
    d = _write(tmp_path, _body(**{key: value}))
    with pytest.raises(ManifestError, match=f"{key} is missing or empty"):
        load_manifest(d)


def test_audience_must_be_user_or_developer(tmp_path):
    d = _write(tmp_path, _body(audience="admin"))
    with pytest.raises(ManifestError, match="audience"):
        load_manifest(d)


def test_missing_block_section_is_rejected(tmp_path):
    d = _write(tmp_path, '[other]\nname = "my-block"\n')
    with pytest.raises(ManifestError, match=r"\[plugin\]"):
        load_manifest(d)


def test_invalid_toml_is_rejected(tmp_path):
    d = _write(tmp_path, "[block\nname = ")
    with pytest.raises(ManifestError, match="not valid TOML"):
        load_manifest(d)


def test_missing_manifest_is_reported(tmp_path):
    (tmp_path / "plugins" / "bare").mkdir(parents=True)
    (tmp_path / "plugins" / "bare" / "__init__.py").write_text("", encoding="utf-8")
    assert manifest_errors(tmp_path) == ["plugins/bare: no plugin.toml"]
