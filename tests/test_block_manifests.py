"""ADR 0035 / glossary check (a): every block folder has a block.toml with
name, title, one-sentence description and audience; name matches the folder."""
from pathlib import Path

import pytest

from shared.manifest import ManifestError, load_manifest, manifest_errors

ROOT = Path(__file__).resolve().parents[1]


def test_every_block_folder_has_a_valid_manifest():
    assert manifest_errors(ROOT) == []


def _write(tmp_path, body):
    d = tmp_path / "blocks" / "my_block"
    d.mkdir(parents=True)
    (d / "__init__.py").write_text("", encoding="utf-8")
    (d / "block.toml").write_text(body, encoding="utf-8")
    return d


def test_name_must_match_the_folder(tmp_path):
    d = _write(tmp_path, '[block]\nname = "other"\ntitle = "X"\n'
                         'description = "Does one thing."\naudience = "developer"\n')
    with pytest.raises(ManifestError, match="does not match folder"):
        load_manifest(d)


@pytest.mark.parametrize("desc", ["", "No full stop", "One. Two.", "x" * 199 + "."])
def test_description_is_one_short_sentence(tmp_path, desc):
    d = _write(tmp_path, f'[block]\nname = "my-block"\ntitle = "X"\n'
                         f'description = "{desc}"\naudience = "developer"\n')
    with pytest.raises(ManifestError, match="description"):
        load_manifest(d)


def test_missing_manifest_is_reported(tmp_path):
    (tmp_path / "blocks" / "bare").mkdir(parents=True)
    (tmp_path / "blocks" / "bare" / "__init__.py").write_text("", encoding="utf-8")
    assert manifest_errors(tmp_path) == ["blocks/bare: no block.toml"]
