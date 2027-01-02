# CoThinker — demo kit installs enabled blocks' call-profile skills (ADR 0037)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""`demo.sh start` copies every enabled block's `profile/skills/*` into the
call lane's profile, so nobody copies the screens skill by hand.

    python3 -m pytest -q tests/test_demo_block_skills.py
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "demo" / "install_block_skills.py"


def _template(tmp_path, name, blocks):
    d = tmp_path / "templates" / name
    d.mkdir(parents=True)
    body = ("[template]\nname = \"%s\"\napi_version = 1\n"
            "rules = [\"grounding\", \"add-dont-restructure\"]\n" % name)
    for b in blocks:
        body += "[[plugins]]\nid = \"%s\"\n" % b
    body += "[[phases]]\nid = \"p\"\nblocks = %r\n" % (list(blocks),)
    body = body.replace("'", '"')
    (d / "template.toml").write_text(body)
    return d / "template.toml"


def _install(template, profile):
    return subprocess.run(
        [sys.executable, str(INSTALLER), "--repo", str(ROOT),
         "--template-file", str(template), "--profile", str(profile)],
        capture_output=True, text=True, timeout=60)


def test_screens_skill_is_installed_for_a_template_that_enables_screens(tmp_path):
    t = _template(tmp_path, "with-screens", ["live-transcript", "screens"])
    profile = tmp_path / "profile"
    r = _install(t, profile)
    assert r.returncode == 0, r.stderr
    skill = profile / "skills" / "screens" / "SKILL.md"
    assert skill.read_text() == (
        ROOT / "plugins/screens/profile/skills/screens/SKILL.md").read_text()


def test_screens_skill_is_absent_for_a_template_without_screens(tmp_path):
    t = _template(tmp_path, "no-screens", ["live-transcript"])
    profile = tmp_path / "profile"
    r = _install(t, profile)
    assert r.returncode == 0, r.stderr
    assert not (profile / "skills" / "screens").exists()


def test_a_skill_of_a_block_no_longer_enabled_is_removed_again(tmp_path):
    profile = tmp_path / "profile"
    assert _install(_template(tmp_path, "a", ["screens"]), profile).returncode == 0
    assert (profile / "skills" / "screens").is_dir()
    (profile / "skills" / "hand-made").mkdir()
    assert _install(_template(tmp_path, "b", ["live-transcript"]), profile).returncode == 0
    assert not (profile / "skills" / "screens").exists()
    assert (profile / "skills" / "hand-made").is_dir()


def test_demo_sh_start_runs_the_installer_for_the_call_profile():
    text = (ROOT / "demo" / "demo.sh").read_text()
    assert "install_block_skills.py" in text
    assert "HERMES_PROFILE_DIR_CALL" in text
